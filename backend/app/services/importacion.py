"""CU-19 (agregado) — Importar movimientos desde una planilla (CSV o Excel).

Flujo sin estado en dos pasos:
1. `previsualizar`: lee, detecta columnas, valida fila por fila y marca duplicados.
   No guarda nada.
2. `importar`: vuelve a leer el mismo archivo, toma las filas elegidas y las registra
   en UNA transacción (todo o nada), con el mismo motor que la carga manual (CU-02/03 +
   CU-04). Cada importación es un lote (`referencia_externa = "lote:<uuid>"`) que se
   puede deshacer completo.
"""

import logging
import re
import unicodedata
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core import mensajes
from app.core.errors import AppError
from app.core.tiempo import TZ, a_local, inicio_del_dia
from app.models import (
    MONEDAS,
    Categoria,
    Cuenta,
    Movimiento,
    OrigenCategoria,
    OrigenMovimiento,
    TipoMovimiento,
)
from app.services import categorizacion, cuotas, saldos
from app.services import movimientos as svc_mov
from app.services.auditoria import auditar
from app.services.lectura_archivos import Celda, leer_tabla

log = logging.getLogger(__name__)

PREFIJO_LOTE = "lote:"
CERO = Decimal("0")
MAX_DESCRIPCION = svc_mov.MAX_DESCRIPCION

# ------------------------------------------------------------------ columnas
SINONIMOS: dict[str, tuple[str, ...]] = {
    "fecha": ("fecha", "fecha de operacion", "fecha operacion", "fecha movimiento", "date", "dia"),
    "descripcion": (
        "descripcion",
        "concepto",
        "detalle",
        "description",
        "referencia",
        "movimiento",
    ),
    "monto": ("monto", "importe", "amount", "valor", "total", "monto con signo"),
    "debito": ("debito", "debitos", "debe", "egreso", "egresos", "salida", "cargo"),
    "credito": ("credito", "creditos", "haber", "abono", "entrada", "acreditacion"),
    "tipo": ("tipo", "tipo de movimiento", "tipo movimiento"),
    "moneda": ("moneda", "divisa", "currency"),
    "categoria": ("categoria", "rubro", "category", "tipo de gasto"),
    "cuenta": ("cuenta", "account", "origen"),
}
NOMBRES_CAMPOS = {
    "fecha": "Fecha",
    "descripcion": "Descripción",
    "monto": "Monto",
    "debito": "Débito",
    "credito": "Crédito",
    "tipo": "Tipo",
    "moneda": "Moneda",
    "categoria": "Categoría",
    "cuenta": "Cuenta",
}

TIPOS = {
    "ingreso": TipoMovimiento.INGRESO,
    "ingresos": TipoMovimiento.INGRESO,
    "credito": TipoMovimiento.INGRESO,
    "haber": TipoMovimiento.INGRESO,
    "entrada": TipoMovimiento.INGRESO,
    "gasto": TipoMovimiento.GASTO,
    "gastos": TipoMovimiento.GASTO,
    "egreso": TipoMovimiento.GASTO,
    "debito": TipoMovimiento.GASTO,
    "debe": TipoMovimiento.GASTO,
    "salida": TipoMovimiento.GASTO,
    "ajuste": TipoMovimiento.AJUSTE,
}
MONEDAS_ALIAS = {
    "ars": "ARS", "$": "ARS", "peso": "ARS", "pesos": "ARS",
    "usd": "USD", "us$": "USD", "u$s": "USD", "u$d": "USD", "dolar": "USD", "dolares": "USD",
    "eur": "EUR", "€": "EUR", "euro": "EUR", "euros": "EUR",
}  # fmt: skip


def normalizar(texto: object) -> str:
    """minúsculas, sin tildes y con espacios simples (para comparar encabezados y nombres)."""
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-z0-9$€ ]+", " ", t.lower())
    return re.sub(r"\s+", " ", t).strip()


def detectar_columnas(encabezado: list[Celda]) -> dict[str, int]:
    indices: dict[str, int] = {}
    for i, celda in enumerate(encabezado):
        nombre = normalizar(celda or "")
        for campo, sinonimos in SINONIMOS.items():
            if campo not in indices and nombre in sinonimos:
                indices[campo] = i
                break
    if "fecha" not in indices or not (
        "monto" in indices or "debito" in indices or "credito" in indices
    ):
        raise AppError(422, "COLUMNAS_FALTANTES", mensajes.IMPORTAR_COLUMNAS_FALTANTES)
    return indices


# ------------------------------------------------------------------ valores
_FORMATOS_FECHA = ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d")
_EPOCA_EXCEL = date(1899, 12, 30)


def parse_fecha(v: Celda) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, int | float) and 20_000 <= v <= 80_000:  # número de serie de Excel
        return _EPOCA_EXCEL + timedelta(days=int(v))
    if isinstance(v, str):
        texto = v.strip().split(" ")[0].split("T")[0]
        for fmt in _FORMATOS_FECHA:
            try:
                return datetime.strptime(texto, fmt).date()
            except ValueError:
                continue
    return None


def parse_importe(v: Celda) -> Decimal | None:
    """Admite números de Excel y textos como "-1.234,56", "$ 1,234.56", "(500)" o "500-"."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, bool):
        raise ValueError("booleano")
    if isinstance(v, int | float):
        # Excel guarda doubles (0.1 + 0.2 = 0.30000000000000004): se redondea a centavos.
        return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    texto = str(v).strip().replace(" ", "").replace(" ", "")
    negativo = False
    if texto.startswith("(") and texto.endswith(")"):
        negativo, texto = True, texto[1:-1]
    if texto.endswith("-"):
        negativo, texto = True, texto[:-1]
    texto = re.sub(r"^(ars|usd|eur|us\$|u\$s|\$|€)", "", texto, flags=re.IGNORECASE)
    if texto.startswith("-"):
        negativo, texto = not negativo, texto[1:]
    elif texto.startswith("+"):
        texto = texto[1:]
    if not re.fullmatch(r"[\d.,]+", texto):
        raise ValueError("no numérico")
    if "," in texto and "." in texto:
        decimal_sep = "," if texto.rfind(",") > texto.rfind(".") else "."
    elif "," in texto:
        decimal_sep = "," if re.search(r",\d{1,2}$", texto) and texto.count(",") == 1 else ""
    elif "." in texto:
        decimal_sep = "" if re.fullmatch(r"\d{1,3}(\.\d{3})+", texto) else "."
    else:
        decimal_sep = ""
    miles = {",", "."} - {decimal_sep}
    for m in miles:
        texto = texto.replace(m, "")
    if decimal_sep == ",":
        texto = texto.replace(",", ".")
    try:
        valor = Decimal(texto)
    except InvalidOperation as e:
        raise ValueError("no numérico") from e
    if valor.as_tuple().exponent < -2:  # type: ignore[operator]
        raise ValueError("más de dos decimales")
    return -valor if negativo else valor


# ------------------------------------------------------------------ resultado
@dataclass
class Fila:
    numero: int
    fecha: date | None = None
    tipo: str | None = None
    monto: Decimal | None = None  # positivo para INGRESO/GASTO; con signo para AJUSTE
    moneda: str | None = None
    descripcion: str | None = None
    cuenta: Cuenta | None = None
    categoria: Categoria | None = None
    errores: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    duplicado: bool = False
    categoria_metodo: str | None = None  # MANUAL (del archivo) o el método automático

    @property
    def valida(self) -> bool:
        return not self.errores

    @property
    def estado(self) -> str:
        if self.errores:
            return "ERROR"
        return "DUPLICADO" if self.duplicado else "VALIDA"


@dataclass
class Vista:
    columnas: dict[str, str]  # campo -> encabezado encontrado en el archivo
    filas: list[Fila]

    @property
    def validas(self) -> int:
        return sum(1 for f in self.filas if f.estado == "VALIDA")

    @property
    def con_error(self) -> int:
        return sum(1 for f in self.filas if f.estado == "ERROR")

    @property
    def duplicadas(self) -> int:
        return sum(1 for f in self.filas if f.estado == "DUPLICADO")


# ------------------------------------------------------------------ análisis
def _texto(v: Celda) -> str:
    return "" if v is None else str(v).strip()


def _analizar(
    session: Session,
    usuario_id: uuid.UUID,
    nombre: str,
    contenido: bytes,
    cuenta_defecto_id: uuid.UUID | None,
    ahora: datetime,
) -> Vista:
    tabla = leer_tabla(nombre, contenido)
    (_, encabezado), datos = tabla[0], tabla[1:]
    col = detectar_columnas(encabezado)

    cuentas = {
        normalizar(c.alias): c
        for c in session.scalars(
            select(Cuenta).where(Cuenta.usuario_id == usuario_id, Cuenta.activa.is_(True))
        )
    }
    por_id = {c.id: c for c in cuentas.values()}
    cuenta_defecto = por_id.get(cuenta_defecto_id) if cuenta_defecto_id else None
    if cuenta_defecto_id and cuenta_defecto is None:
        raise AppError(422, "CUENTA_NO_DISPONIBLE", mensajes.INGRESO_CUENTA_NO_DISPONIBLE)
    if "cuenta" not in col and cuenta_defecto is None:
        raise AppError(422, "FALTA_CUENTA", mensajes.IMPORTAR_FALTA_CUENTA)

    categorias = {
        normalizar(c.nombre): c
        for c in session.scalars(
            select(Categoria).where(
                or_(Categoria.usuario_id.is_(None), Categoria.usuario_id == usuario_id)
            )
        )
    }
    ctx = categorizacion.armar_contexto(session, usuario_id)
    hoy = a_local(ahora).date()

    def celda(valores: list[Celda], campo: str) -> Celda:
        i = col.get(campo)
        return valores[i] if i is not None and i < len(valores) else None

    filas: list[Fila] = []
    for numero, valores in datos:
        f = Fila(numero=numero)
        filas.append(f)

        # Fecha
        bruto_fecha = celda(valores, "fecha")
        f.fecha = parse_fecha(bruto_fecha)
        if f.fecha is None:
            f.errores.append(f"Fecha inválida: «{_texto(bruto_fecha)[:20]}».")
        elif f.fecha > hoy:
            f.errores.append("La fecha no puede ser futura.")

        # Monto y tipo
        tipo_txt = normalizar(celda(valores, "tipo") or "")
        tipo_columna = TIPOS.get(tipo_txt) if tipo_txt else None
        if tipo_txt and tipo_columna is None:
            f.errores.append(f"Tipo desconocido: «{_texto(celda(valores, 'tipo'))[:20]}».")
        try:
            if "monto" in col:
                importe = parse_importe(celda(valores, "monto"))
                if importe is None or importe == 0:
                    raise ValueError("vacío")
                if tipo_columna == TipoMovimiento.AJUSTE:
                    f.tipo, f.monto = TipoMovimiento.AJUSTE, importe
                elif tipo_columna is not None:
                    f.tipo, f.monto = tipo_columna, abs(importe)
                else:
                    f.tipo = TipoMovimiento.GASTO if importe < 0 else TipoMovimiento.INGRESO
                    f.monto = abs(importe)
            else:
                debito = parse_importe(celda(valores, "debito"))
                credito = parse_importe(celda(valores, "credito"))
                if bool(debito) == bool(credito):  # ambos o ninguno
                    raise ValueError("débito y crédito")
                f.tipo = TipoMovimiento.GASTO if debito else TipoMovimiento.INGRESO
                f.monto = abs(debito or credito)  # type: ignore[arg-type]
            if f.monto is not None and abs(f.monto) > svc_mov.MONTO_MAXIMO:
                raise ValueError("demasiado grande")
        except ValueError:
            f.errores.append(mensajes.MONTO_INVALIDO)
            f.tipo = tipo_columna.value if tipo_columna else None
            f.monto = None

        # Cuenta
        alias = _texto(celda(valores, "cuenta"))
        if alias:
            f.cuenta = cuentas.get(normalizar(alias))
            if f.cuenta is None:
                f.errores.append(f"La cuenta «{alias[:40]}» no existe o está archivada.")
        else:
            f.cuenta = cuenta_defecto
            if f.cuenta is None:
                f.errores.append(mensajes.IMPORTAR_FALTA_CUENTA)

        # Moneda
        moneda_txt = _texto(celda(valores, "moneda"))
        if moneda_txt:
            f.moneda = MONEDAS_ALIAS.get(normalizar(moneda_txt)) or (
                moneda_txt.upper() if moneda_txt.upper() in MONEDAS else None
            )
            if f.moneda is None:
                f.errores.append(f"Moneda no habilitada: «{moneda_txt[:10]}».")
        elif f.cuenta is not None:
            f.moneda = f.cuenta.moneda

        # Descripción
        desc = _texto(celda(valores, "descripcion"))
        if len(desc) > MAX_DESCRIPCION:
            f.avisos.append(f"La descripción se recortó a {MAX_DESCRIPCION} caracteres.")
            desc = desc[:MAX_DESCRIPCION]
        f.descripcion = desc or None

        # Categoría (solo gastos): la del archivo si coincide; si no, CU-05 automático.
        if f.tipo == TipoMovimiento.GASTO:
            nombre_cat = _texto(celda(valores, "categoria"))
            f.categoria = categorias.get(normalizar(nombre_cat)) if nombre_cat else None
            if f.categoria is None:
                s = categorizacion.sugerir(ctx, f.descripcion, f.monto)
                f.categoria, f.categoria_metodo = s.categoria, s.metodo.value
                if nombre_cat:
                    f.avisos.append(
                        f"Categoría «{nombre_cat[:40]}» desconocida: se categoriza "
                        f"automáticamente ({s.categoria.nombre})."
                    )
            else:
                f.categoria_metodo = OrigenCategoria.MANUAL.value

    _marcar_duplicados(session, usuario_id, filas)
    columnas = {campo: _texto(encabezado[i]) for campo, i in col.items()}
    return Vista(columnas=columnas, filas=filas)


def _clave(cuenta_id, d: date, tipo, monto, moneda, descripcion) -> tuple:
    return (cuenta_id, d, str(tipo), Decimal(monto), moneda, normalizar(descripcion or ""))


def _marcar_duplicados(session: Session, usuario_id: uuid.UUID, filas: list[Fila]) -> None:
    validas = [f for f in filas if f.valida]
    if not validas:
        return
    desde = min(f.fecha for f in validas)  # type: ignore[type-var]
    hasta = max(f.fecha for f in validas)  # type: ignore[type-var]
    existentes = {
        _clave(m.cuenta_id, a_local(m.fecha).date(), m.tipo, m.monto, m.moneda, m.descripcion)
        for m in session.scalars(
            select(Movimiento).where(
                Movimiento.usuario_id == usuario_id,
                Movimiento.fecha >= inicio_del_dia(desde),  # type: ignore[arg-type]
                Movimiento.fecha < inicio_del_dia(hasta + timedelta(days=1)),  # type: ignore[operator]
            )
        )
    }
    vistas: set[tuple] = set()
    for f in validas:
        k = _clave(f.cuenta.id, f.fecha, f.tipo, f.monto, f.moneda, f.descripcion)  # type: ignore[union-attr]
        if k in existentes:
            f.duplicado = True
            f.avisos.append("Ya existe un movimiento igual en la cuenta.")
        elif k in vistas:
            f.duplicado = True
            f.avisos.append("Está repetida en el archivo.")
        vistas.add(k)


# ------------------------------------------------------------------ API del servicio
def previsualizar(
    session: Session,
    *,
    usuario_id: uuid.UUID,
    nombre: str,
    contenido: bytes,
    cuenta_defecto_id: uuid.UUID | None,
    ahora: datetime,
) -> Vista:
    return _analizar(session, usuario_id, nombre, contenido, cuenta_defecto_id, ahora)


@dataclass(frozen=True)
class ResultadoImportacion:
    lote: uuid.UUID
    cantidad: int


def importar(
    session: Session,
    *,
    usuario_id: uuid.UUID,
    nombre: str,
    contenido: bytes,
    cuenta_defecto_id: uuid.UUID | None,
    filas_elegidas: list[int],
    ahora: datetime,
    ip: str | None,
) -> ResultadoImportacion:
    vista = _analizar(session, usuario_id, nombre, contenido, cuenta_defecto_id, ahora)
    ctx = categorizacion.armar_contexto(session, usuario_id)
    por_numero = {f.numero: f for f in vista.filas}
    elegidas = sorted(set(filas_elegidas))
    if not elegidas:
        raise AppError(422, "SIN_FILAS", mensajes.IMPORTAR_SIN_FILAS)
    for n in elegidas:
        f = por_numero.get(n)
        if f is None:
            raise AppError(422, "FILA_INEXISTENTE", mensajes.IMPORTAR_FILA_INEXISTENTE.format(n))
        if not f.valida:
            raise AppError(
                422, "FILA_CON_ERRORES", mensajes.IMPORTAR_FILA_CON_ERRORES.format(n, f.errores[0])
            )

    cuotas.verificar(session, usuario_id, "movimientos", len(elegidas))
    lote = uuid.uuid4()
    try:
        for n in elegidas:
            f = por_numero[n]
            # Fecha sin hora: se guarda al mediodía argentino (evita corrimientos de día).
            fecha = datetime.combine(f.fecha, time(12, 0), tzinfo=TZ)  # type: ignore[arg-type]
            if fecha > ahora:
                fecha = ahora
            svc_mov.registrar(
                session,
                usuario_id=usuario_id,
                tipo=str(f.tipo),
                cuenta_id=f.cuenta.id,  # type: ignore[union-attr]
                monto=f.monto,
                moneda=f.moneda,
                descripcion=f.descripcion,
                # Si la categoría fue automática se recalcula al registrar (mismo resultado).
                categoria_id=(
                    f.categoria.id
                    if f.categoria and f.categoria_metodo == OrigenCategoria.MANUAL
                    else None
                ),
                fecha=fecha,
                confirmar_retroactivo=True,  # confirmar la importación es la confirmación
                ahora=ahora,
                ip=ip,
                commit=False,
                origen=OrigenMovimiento.OTRO,
                verificar_cuota=False,
                referencia_externa=f"{PREFIJO_LOTE}{lote}",
                auditar_alta=False,
                contexto=ctx,
            )
        auditar(
            session,
            accion="IMPORTACION",
            entidad="importacion",
            entidad_id=lote,
            usuario_id=usuario_id,
            ahora=ahora,
            ip=ip,
            detalle={"cantidad": len(elegidas)},
        )
        session.commit()
    except AppError as e:
        session.rollback()
        raise AppError(e.status_code, e.codigo, f"{mensajes.IMPORTAR_NADA} {e.mensaje}") from e
    except SQLAlchemyError as e:
        session.rollback()
        log.exception("CU-19: falló la importación (se revirtió completa)")
        raise AppError(500, "ERROR_IMPORTACION", mensajes.IMPORTAR_NADA) from e
    return ResultadoImportacion(lote=lote, cantidad=len(elegidas))


@dataclass(frozen=True)
class Lote:
    lote: uuid.UUID
    cantidad: int
    creado: datetime


def listar_lotes(session: Session, usuario_id: uuid.UUID, limite: int = 10) -> list[Lote]:
    filas = session.execute(
        select(Movimiento.referencia_externa, func.count(), func.min(Movimiento.creado))
        .where(
            Movimiento.usuario_id == usuario_id,
            Movimiento.referencia_externa.like(f"{PREFIJO_LOTE}%"),
        )
        .group_by(Movimiento.referencia_externa)
        .order_by(func.min(Movimiento.creado).desc())
        .limit(limite)
    ).all()
    return [
        Lote(lote=uuid.UUID(ref.removeprefix(PREFIJO_LOTE)), cantidad=n, creado=creado)
        for ref, n, creado in filas
    ]


def deshacer(
    session: Session, *, usuario_id: uuid.UUID, lote: uuid.UUID, ahora: datetime, ip: str | None
) -> int:
    movs = list(
        session.scalars(
            select(Movimiento)
            .where(
                Movimiento.usuario_id == usuario_id,
                Movimiento.referencia_externa == f"{PREFIJO_LOTE}{lote}",
            )
            .with_for_update()
        )
    )
    if not movs:
        raise AppError(404, "LOTE_NO_ENCONTRADO", mensajes.IMPORTAR_LOTE_NO_ENCONTRADO)
    try:
        # Se agrupa el impacto por cuenta y moneda: un UPSERT por saldo, no por fila.
        impacto: dict[tuple[uuid.UUID, str], Decimal] = defaultdict(lambda: CERO)
        for m in movs:
            impacto[(m.cuenta_id, m.moneda)] += saldos.impacto(m.tipo, m.monto)
            session.delete(m)
        for (cuenta_id, moneda), delta in impacto.items():
            saldos.aplicar(session, cuenta_id, moneda, -delta)
        auditar(
            session,
            accion="IMPORTACION_DESHECHA",
            entidad="importacion",
            entidad_id=lote,
            usuario_id=usuario_id,
            ahora=ahora,
            ip=ip,
            detalle={"cantidad": len(movs)},
        )
        session.commit()
    except SQLAlchemyError as e:
        session.rollback()
        log.exception("no se pudo deshacer la importación")
        raise AppError(500, "ERROR_PERSISTENCIA", mensajes.MODIFICAR_ERROR_PERSISTENCIA) from e
    return len(movs)


PLANTILLA = (
    "Fecha;Tipo;Descripción;Categoría;Cuenta;Moneda;Monto\r\n"
    "05/11/2026;Gasto;Supermercado (ejemplo);Alimentación;;ARS;-12500,00\r\n"
    "03/11/2026;Gasto;Colectivo (ejemplo);Transporte;;ARS;-1200,50\r\n"
    "01/11/2026;Ingreso;Sueldo (ejemplo);;;ARS;850000,00\r\n"
)
