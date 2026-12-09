"""CU-01/02/03 (registrar), CU-14 (modificar), baja (H0005) y CU-11 (histórico).

Toda escritura ocurre en UNA transacción: el movimiento y su impacto en el saldo
(CU-04) se confirman juntos o no se confirma nada.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core import mensajes
from app.core.errors import AppError
from app.core.tiempo import a_local, inicio_del_dia
from app.models import (
    MONEDAS,
    Categoria,
    EstadoMovimiento,
    Movimiento,
    OrigenCategoria,
    OrigenMovimiento,
    TipoCuenta,
    TipoMovimiento,
)
from app.services import categorizacion, cuentas, cuotas, saldos
from app.services.auditoria import auditar

log = logging.getLogger(__name__)

ENTIDAD = "movimiento"
MAX_DESCRIPCION = 200  # CU-02: texto libre de hasta 200 caracteres
MONTO_MAXIMO = Decimal("9999999999999999.99")  # NUMERIC(18, 2)
TOLERANCIA_RELOJ = timedelta(minutes=5)
NOMBRE_CATEGORIA_DEFECTO = "Otros"  # CU-03: si no se identifica, "Otros"


# ------------------------------------------------------------------ validaciones
def parse_monto(valor: Any, *, permitir_negativo: bool = False) -> Decimal:
    """CU-02/03 A1: numérico, mayor a cero y con hasta dos decimales."""
    error = AppError(422, "MONTO_INVALIDO", mensajes.MONTO_INVALIDO)
    if isinstance(valor, bool) or valor is None:
        raise error
    try:
        monto = Decimal(str(valor).strip().replace(",", "."))
    except (InvalidOperation, ValueError):
        raise error from None
    if not monto.is_finite() or monto.as_tuple().exponent < -2 or abs(monto) > MONTO_MAXIMO:
        raise error
    if monto == 0 or (monto < 0 and not permitir_negativo):
        raise error
    return monto.quantize(Decimal("0.01"))


def _validar_fecha(
    fecha: datetime | None, *, ahora: datetime, exigir_confirmacion: bool, confirmado: bool
) -> datetime:
    if fecha is None:
        return ahora
    fecha = a_local(fecha)
    if fecha > ahora + TOLERANCIA_RELOJ:
        raise AppError(422, "FECHA_FUTURA", mensajes.FECHA_FUTURA)
    # CU-02: "No se permite registro de ingresos retroactivos sin confirmación explícita".
    if exigir_confirmacion and fecha.date() < a_local(ahora).date() and not confirmado:
        raise AppError(422, "RETROACTIVO_SIN_CONFIRMAR", mensajes.RETROACTIVO_SIN_CONFIRMAR)
    return fecha


def _categoria_valida(
    session: Session, usuario_id: uuid.UUID, categoria_id: uuid.UUID
) -> Categoria | None:
    return session.scalar(
        select(Categoria).where(
            Categoria.id == categoria_id,
            or_(Categoria.usuario_id.is_(None), Categoria.usuario_id == usuario_id),
        )
    )


def categoria_por_defecto(session: Session) -> Categoria:
    cat = session.scalar(
        select(Categoria).where(
            Categoria.nombre == NOMBRE_CATEGORIA_DEFECTO, Categoria.es_sistema.is_(True)
        )
    )
    if cat is None:  # pragma: no cover - la migración 0003 la crea
        raise RuntimeError("falta la categoría del sistema 'Otros'")
    return cat


def _resolver_categoria(
    session: Session,
    usuario_id: uuid.UUID,
    tipo: str,
    categoria_id: uuid.UUID | None,
    error: AppError,
) -> uuid.UUID | None:
    """Solo los gastos llevan categoría; sin categoría, un gasto queda en 'Otros'."""
    if tipo != TipoMovimiento.GASTO:
        if categoria_id is not None:
            raise error
        return None
    if categoria_id is None:
        return categoria_por_defecto(session).id
    if _categoria_valida(session, usuario_id, categoria_id) is None:
        raise error
    return categoria_id


def _descripcion(texto: str | None, error: AppError) -> str | None:
    if texto is None:
        return None
    texto = texto.strip()
    if len(texto) > MAX_DESCRIPCION:
        raise error
    return texto or None


def _error_cuenta(tipo: str) -> AppError:
    if tipo == TipoMovimiento.GASTO:
        return AppError(422, "ORIGEN_NO_DISPONIBLE", mensajes.GASTO_ORIGEN_NO_DISPONIBLE)
    return AppError(422, "CUENTA_NO_DISPONIBLE", mensajes.INGRESO_CUENTA_NO_DISPONIBLE)


def _estado(tipo: str) -> str:
    if tipo == TipoMovimiento.GASTO:
        return EstadoMovimiento.CATEGORIZADA.value
    return EstadoMovimiento.PROCESADA.value


# ------------------------------------------------------------------ alta
@dataclass(frozen=True)
class ResultadoRegistro:
    movimiento: Movimiento
    saldo_resultante: Decimal
    mensaje: str
    advertencia: str | None


def registrar(
    session: Session,
    *,
    usuario_id: uuid.UUID,
    tipo: str,
    cuenta_id: uuid.UUID,
    monto: Any,
    moneda: str | None,
    descripcion: str | None,
    categoria_id: uuid.UUID | None,
    fecha: datetime | None,
    confirmar_retroactivo: bool,
    ahora: datetime,
    ip: str | None,
    commit: bool = True,
    origen: str = OrigenMovimiento.MANUAL,
    referencia_externa: str | None = None,
    auditar_alta: bool = True,
    contexto: "categorizacion.Contexto | None" = None,
    verificar_cuota: bool = True,  # la importación verifica el lote completo antes
) -> ResultadoRegistro:
    invalido = AppError(422, "DATOS_INVALIDOS", mensajes.MOVIMIENTO_DATOS_INVALIDOS)
    if verificar_cuota:
        cuotas.verificar(session, usuario_id, "movimientos")
    if tipo not in TipoMovimiento.__members__:
        raise invalido

    # Paso 6 (CU-02/03): monto válido y cuenta/origen existente.
    valor = parse_monto(monto, permitir_negativo=tipo == TipoMovimiento.AJUSTE)
    cuenta = cuentas.obtener_propia(session, usuario_id, cuenta_id)
    if cuenta is None or not cuenta.activa:
        raise _error_cuenta(tipo)

    moneda = (moneda or cuenta.moneda).upper()
    if moneda not in MONEDAS:
        raise invalido
    fecha_ok = _validar_fecha(
        fecha,
        ahora=ahora,
        exigir_confirmacion=tipo != TipoMovimiento.AJUSTE,
        confirmado=confirmar_retroactivo,
    )
    desc = _descripcion(descripcion, invalido)
    # CU-05: un gasto sin categoría elegida se categoriza automáticamente (paso 8 de CU-03).
    sugerencia = None
    if tipo == TipoMovimiento.GASTO and categoria_id is None:
        ctx = contexto or categorizacion.armar_contexto(session, usuario_id)
        sugerencia = categorizacion.sugerir(ctx, desc, valor)
        cat_id: uuid.UUID | None = sugerencia.categoria.id
    else:
        cat_id = _resolver_categoria(session, usuario_id, tipo, categoria_id, invalido)

    try:
        mov = Movimiento(
            usuario_id=usuario_id,
            cuenta_id=cuenta.id,
            categoria_id=cat_id,
            categoria_origen=(
                OrigenCategoria.MANUAL.value
                if tipo == TipoMovimiento.GASTO and sugerencia is None
                else None
            ),
            tipo=tipo,
            monto=valor,
            moneda=moneda,
            fecha=fecha_ok,
            descripcion=desc,
            origen=OrigenMovimiento(origen).value,
            referencia_externa=referencia_externa,
            estado=_estado(tipo),
            creado=ahora,
            actualizado=ahora,
        )
        session.add(mov)
        session.flush()
        if sugerencia is not None:
            categorizacion.aplicar(session, mov, sugerencia, ahora)
        # Paso 7/8: CU-04 en la misma transacción.
        nuevo_saldo = saldos.aplicar(session, cuenta.id, moneda, saldos.impacto(tipo, valor))
        if auditar_alta:
            auditar(
                session,
                accion="MOVIMIENTO_CREADO",
                entidad=ENTIDAD,
                entidad_id=mov.id,
                usuario_id=usuario_id,
                ahora=ahora,
                ip=ip,
                detalle={"estado": tipo},
            )
        if commit:
            session.commit()
    except SQLAlchemyError as e:
        session.rollback()
        log.exception("CU-04: no se pudo registrar el movimiento ni actualizar el balance")
        raise AppError(500, "ERROR_BALANCE", mensajes.BALANCE_ERROR) from e

    advertencia = None
    # CU-03 A2: el gasto se registra igual, pero se advierte si el saldo queda en 0 o
    # negativo. No aplica a tarjetas de crédito (su saldo es deuda).
    if (
        tipo == TipoMovimiento.GASTO
        and cuenta.tipo != TipoCuenta.TARJETA_CREDITO
        and nuevo_saldo <= 0
    ):
        advertencia = mensajes.ADVERTENCIA_SALDO_INSUFICIENTE

    mensaje = {
        TipoMovimiento.INGRESO: mensajes.INGRESO_OK,
        TipoMovimiento.GASTO: mensajes.GASTO_OK,
        TipoMovimiento.AJUSTE: mensajes.AJUSTE_OK,
    }[TipoMovimiento(tipo)]
    return ResultadoRegistro(mov, nuevo_saldo, mensaje, advertencia)


# ------------------------------------------------------------------ consulta
def obtener(session: Session, usuario_id: uuid.UUID, movimiento_id: uuid.UUID) -> Movimiento:
    mov = session.scalar(
        select(Movimiento).where(
            Movimiento.id == movimiento_id, Movimiento.usuario_id == usuario_id
        )
    )
    if mov is None:
        raise AppError(404, "MOVIMIENTO_NO_ENCONTRADO", mensajes.MOVIMIENTO_NO_ENCONTRADO)
    return mov


def _bloquear(session: Session, usuario_id: uuid.UUID, movimiento_id: uuid.UUID) -> Movimiento:
    mov = session.scalar(
        select(Movimiento)
        .where(Movimiento.id == movimiento_id, Movimiento.usuario_id == usuario_id)
        .with_for_update()
    )
    if mov is None:
        raise AppError(404, "MOVIMIENTO_NO_ENCONTRADO", mensajes.MOVIMIENTO_NO_ENCONTRADO)
    return mov


@dataclass(frozen=True)
class Filtros:
    desde: date | None = None
    hasta: date | None = None
    tipo: str | None = None
    cuenta_id: uuid.UUID | None = None
    categoria_id: uuid.UUID | None = None
    moneda: str | None = None
    q: str | None = None  # búsqueda por texto en descripción o categoría


def _like(texto: str) -> str:
    """Patrón ILIKE con los comodines del usuario escapados."""
    t = texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{t}%"


def condiciones_de(usuario_id: uuid.UUID, filtros: Filtros) -> list[Any]:
    """Condiciones SQL de los filtros del histórico (CU-11); siempre acotadas al usuario."""
    if filtros.desde and filtros.hasta and filtros.desde > filtros.hasta:
        raise AppError(422, "DATOS_INVALIDOS", mensajes.DATOS_INVALIDOS)
    if filtros.tipo is not None and filtros.tipo not in TipoMovimiento.__members__:
        raise AppError(422, "DATOS_INVALIDOS", mensajes.DATOS_INVALIDOS)
    if filtros.moneda is not None and filtros.moneda not in MONEDAS:
        raise AppError(422, "DATOS_INVALIDOS", mensajes.DATOS_INVALIDOS)

    condiciones: list[Any] = [Movimiento.usuario_id == usuario_id]
    if filtros.moneda:
        condiciones.append(Movimiento.moneda == filtros.moneda)
    if filtros.q and filtros.q.strip():
        patron = _like(filtros.q.strip()[:100])
        condiciones.append(
            or_(
                Movimiento.descripcion.ilike(patron, escape="\\"),
                Movimiento.categoria_id.in_(
                    select(Categoria.id).where(Categoria.nombre.ilike(patron, escape="\\"))
                ),
            )
        )
    if filtros.desde:
        condiciones.append(Movimiento.fecha >= inicio_del_dia(filtros.desde))
    if filtros.hasta:
        condiciones.append(Movimiento.fecha < inicio_del_dia(filtros.hasta + timedelta(days=1)))
    if filtros.tipo:
        condiciones.append(Movimiento.tipo == filtros.tipo)
    if filtros.cuenta_id:
        condiciones.append(Movimiento.cuenta_id == filtros.cuenta_id)
    if filtros.categoria_id:
        condiciones.append(Movimiento.categoria_id == filtros.categoria_id)
    return condiciones


ORDEN_HISTORICO = (Movimiento.fecha.desc(), Movimiento.creado.desc(), Movimiento.id)


@dataclass(frozen=True)
class TotalesMoneda:
    moneda: str
    ingresos: Decimal
    gastos: Decimal

    @property
    def neto(self) -> Decimal:
        return self.ingresos - self.gastos


def historico(
    session: Session,
    usuario_id: uuid.UUID,
    filtros: Filtros,
    *,
    limite: int,
    desplazamiento: int,
) -> tuple[list[Movimiento], int, list[TotalesMoneda]]:
    """CU-11: movimientos filtrados (más reciente primero), total y totales por moneda.

    Los totales suman ingresos y gastos del filtro completo (no solo la página); los
    ajustes de saldo no cuentan como ingreso ni gasto.
    """
    condiciones = condiciones_de(usuario_id, filtros)
    total = session.scalar(select(func.count()).select_from(Movimiento).where(*condiciones)) or 0
    items = session.scalars(
        select(Movimiento)
        .options(joinedload(Movimiento.cuenta), joinedload(Movimiento.categoria))
        .where(*condiciones)
        .order_by(*ORDEN_HISTORICO)
        .limit(limite)
        .offset(desplazamiento)
    )
    filas = session.execute(
        select(Movimiento.moneda, Movimiento.tipo, func.sum(Movimiento.monto))
        .where(*condiciones, Movimiento.tipo.in_([TipoMovimiento.INGRESO, TipoMovimiento.GASTO]))
        .group_by(Movimiento.moneda, Movimiento.tipo)
    ).all()
    acumulado: dict[str, dict[str, Decimal]] = {}
    for moneda, tipo, suma in filas:
        acumulado.setdefault(moneda, {})[tipo] = suma
    totales = [
        TotalesMoneda(
            moneda=m,
            ingresos=v.get(TipoMovimiento.INGRESO, Decimal("0.00")),
            gastos=v.get(TipoMovimiento.GASTO, Decimal("0.00")),
        )
        for m, v in sorted(acumulado.items())
    ]
    return list(items), total, totales


MAX_EXPORTACION = 10_000


def para_exportar(session: Session, usuario_id: uuid.UUID, filtros: Filtros) -> list[Movimiento]:
    return list(
        session.scalars(
            select(Movimiento)
            .options(joinedload(Movimiento.cuenta), joinedload(Movimiento.categoria))
            .where(*condiciones_de(usuario_id, filtros))
            .order_by(*ORDEN_HISTORICO)
            .limit(MAX_EXPORTACION)
        )
    )


# ------------------------------------------------------------------ CU-14
CAMPOS_EDITABLES = ("tipo", "cuenta_id", "monto", "moneda", "descripcion", "fecha", "categoria_id")


def modificar(
    session: Session,
    *,
    usuario_id: uuid.UUID,
    movimiento_id: uuid.UUID,
    cambios: dict[str, Any],
    ahora: datetime,
    ip: str | None,
) -> Movimiento:
    invalido = AppError(422, "DATOS_INVALIDOS", mensajes.MODIFICAR_DATOS_INVALIDOS)
    mov = _bloquear(session, usuario_id, movimiento_id)  # A2

    # --- nuevos valores (A1) ---
    tipo = cambios.get("tipo", mov.tipo)
    if tipo not in TipoMovimiento.__members__:
        raise invalido
    # Un ajuste no se convierte en ingreso/gasto ni al revés.
    if (tipo == TipoMovimiento.AJUSTE) != (mov.tipo == TipoMovimiento.AJUSTE):
        raise invalido

    try:
        monto = (
            parse_monto(cambios["monto"], permitir_negativo=tipo == TipoMovimiento.AJUSTE)
            if "monto" in cambios
            else mov.monto
        )
    except AppError:
        raise invalido from None

    cuenta_id = cambios.get("cuenta_id") or mov.cuenta_id
    cuenta = cuentas.obtener_propia(session, usuario_id, cuenta_id)
    if cuenta is None or (not cuenta.activa and cuenta_id != mov.cuenta_id):
        raise invalido

    moneda = (cambios.get("moneda") or mov.moneda).upper()
    if moneda not in MONEDAS:
        raise invalido

    fecha = mov.fecha
    if cambios.get("fecha") is not None:
        fecha = a_local(cambios["fecha"])
        if fecha > ahora + TOLERANCIA_RELOJ:
            raise invalido

    descripcion = (
        _descripcion(cambios["descripcion"], invalido)
        if "descripcion" in cambios
        else mov.descripcion
    )

    # Categoría (solo gastos). Elegida a mano → MANUAL. Se recategoriza automáticamente
    # (CU-05) si se pide explícitamente (categoria_id = null), si pasa a ser gasto o si
    # cambia la descripción de un gasto con categoría automática.
    manual = False
    sugerencia = None
    if tipo != TipoMovimiento.GASTO:
        categoria_id = None
    elif cambios.get("categoria_id") is not None:
        categoria_id = _resolver_categoria(
            session, usuario_id, tipo, cambios["categoria_id"], invalido
        )
        manual = True
    elif (
        "categoria_id" in cambios
        or mov.tipo != TipoMovimiento.GASTO
        or (descripcion != mov.descripcion and mov.categoria_origen != OrigenCategoria.MANUAL)
    ):
        ctx = categorizacion.armar_contexto(session, usuario_id, excluir_movimiento=mov.id)
        sugerencia = categorizacion.sugerir(ctx, descripcion, monto)
        categoria_id = sugerencia.categoria.id
    else:
        categoria_id = mov.categoria_id
    # Confirmar a mano la categoría automática también es un cambio (pasa a MANUAL).
    confirma_manual = manual and mov.categoria_origen != OrigenCategoria.MANUAL

    nuevo = {
        "tipo": tipo,
        "cuenta_id": cuenta.id,
        "monto": monto,
        "moneda": moneda,
        "descripcion": descripcion,
        "fecha": fecha,
        "categoria_id": categoria_id,
    }
    modificados = [c for c in CAMPOS_EDITABLES if getattr(mov, c) != nuevo[c]]
    if not modificados and not confirma_manual and sugerencia is None:
        raise AppError(422, "SIN_CAMBIOS", mensajes.MODIFICAR_SIN_CAMBIOS)  # A4

    try:
        # CU-04: se revierte el impacto anterior y se aplica el nuevo (misma transacción).
        saldos.aplicar(session, mov.cuenta_id, mov.moneda, -saldos.impacto(mov.tipo, mov.monto))
        if manual and categoria_id != mov.categoria_id:
            categorizacion.marcar_corregida(session, mov)  # para la precisión observada
        for campo in modificados:
            setattr(mov, campo, nuevo[campo])
        if tipo != TipoMovimiento.GASTO:
            mov.categoria_origen = None
            mov.categoria_confianza = None
        elif manual:
            mov.categoria_origen = OrigenCategoria.MANUAL.value
            mov.categoria_confianza = None
        mov.estado = _estado(mov.tipo)
        mov.actualizado = ahora
        session.flush()
        if sugerencia is not None:
            categorizacion.aplicar(session, mov, sugerencia, ahora)
        saldos.aplicar(session, mov.cuenta_id, mov.moneda, saldos.impacto(mov.tipo, mov.monto))
        auditar(
            session,
            accion="MOVIMIENTO_MODIFICADO",
            entidad=ENTIDAD,
            entidad_id=mov.id,
            usuario_id=usuario_id,
            ahora=ahora,
            ip=ip,
            # Solo los nombres de los campos, nunca los valores (datos financieros).
            detalle={"motivo": ",".join(modificados or ["categoria"])},
        )
        session.commit()
    except SQLAlchemyError as e:  # A3
        session.rollback()
        log.exception("CU-14: no se pudo modificar el movimiento")
        raise AppError(500, "ERROR_PERSISTENCIA", mensajes.MODIFICAR_ERROR_PERSISTENCIA) from e
    session.refresh(mov)
    return mov


# ------------------------------------------------------------------ baja (H0005)
def eliminar(
    session: Session,
    *,
    usuario_id: uuid.UUID,
    movimiento_id: uuid.UUID,
    ahora: datetime,
    ip: str | None,
) -> None:
    mov = _bloquear(session, usuario_id, movimiento_id)
    try:
        saldos.aplicar(session, mov.cuenta_id, mov.moneda, -saldos.impacto(mov.tipo, mov.monto))
        session.delete(mov)
        auditar(
            session,
            accion="MOVIMIENTO_ELIMINADO",
            entidad=ENTIDAD,
            entidad_id=movimiento_id,
            usuario_id=usuario_id,
            ahora=ahora,
            ip=ip,
        )
        session.commit()
    except SQLAlchemyError as e:
        session.rollback()
        log.exception("no se pudo eliminar el movimiento")
        raise AppError(500, "ERROR_PERSISTENCIA", mensajes.MODIFICAR_ERROR_PERSISTENCIA) from e
