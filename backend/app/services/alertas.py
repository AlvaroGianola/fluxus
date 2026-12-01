"""CU-06 — Avisar quiebre de caja: motor de reglas (H0012), alertas (Tabla 13) y
notificaciones por la app y por correo (Tabla 14, H0013).

Reglas, por cada moneda proyectable (ver ADR-0015):

| Severidad | Tipo | Condición | Mensaje |
|---|---|---|---|
| CRITICA | QUIEBRE_CAJA | saldo actual ≤ 0 | CU-06 A2 |
| CRITICA | QUIEBRE_CAJA | 3+ meses cerrados seguidos con balance en baja | CU-06 A2 |
| ALTA | QUIEBRE_CAJA | el saldo proyectado llega a ≤ 0 en los próximos 30 días | CU-06 normal |
| MEDIA | SALDO_BAJO | el neto mensual proyectado es negativo (tendencia en baja) | CU-06 A1 |
| BAJA | GASTO_ALTO | una categoría ya gastó este mes 1,5 veces su promedio | propio |
| BAJA | SUSCRIPCION | un compromiso recurrente se cobró 2+ veces este mes | propio |

- **Deduplicación:** cada condición tiene una `clave`; mientras siga vigente no se repite
  la alerta ni la notificación (se actualizan los datos).
- **Resolución automática:** si la condición deja de cumplirse, la alerta pasa a RESUELTA.
- **Canales:** toda alerta nueva genera una notificación en la app; las ALTA y CRITICA
  también van por correo si el usuario no lo desactivó. El resultado queda registrado.
- Las alertas son informativas: nunca bloquean el registro de movimientos (CU-06).
"""

import logging
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core import mensajes
from app.core.errors import AppError
from app.core.tiempo import a_local, inicio_del_dia
from app.email import plantillas
from app.email.mailer import Mailer, MailerError
from app.ml import proyeccion as modelo
from app.models import (
    Alerta,
    Categoria,
    Cuenta,
    EstadoAlerta,
    Movimiento,
    Notificacion,
    Severidad,
    TipoAlerta,
    TipoMovimiento,
    Usuario,
)
from app.services import proyeccion as svc_proyeccion

log = logging.getLogger(__name__)

DIAS_QUIEBRE = 30  # ALTA si el saldo proyectado llega a 0 dentro de este plazo
MESES_DEFICIT = 3  # CU-06: tres o más períodos consecutivos con balance en baja
FACTOR_GASTO_ALTO = 1.5
SEVERIDADES_CORREO = {Severidad.ALTA.value, Severidad.CRITICA.value}
ORDEN_SEVERIDAD = {s.value: i for i, s in enumerate(Severidad)}
VIGENTES = (EstadoAlerta.ACTIVA.value, EstadoAlerta.LEIDA.value)


@dataclass
class Disparo:
    clave: str
    tipo: TipoAlerta
    severidad: Severidad
    titulo: str
    mensaje: str
    moneda: str
    datos: dict[str, Any] = field(default_factory=dict)


@dataclass
class Resultado:
    disparos: list[Disparo] = field(default_factory=list)
    nuevas: list[Alerta] = field(default_factory=list)
    resueltas: int = 0
    proyecciones: dict[str, modelo.Proyeccion] = field(default_factory=dict)


def _fmt(valor) -> str:
    """Monto con separadores argentinos: 1.234.567,89."""
    s = f"{float(valor):,.2f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def _cuando(dias: int) -> str:
    return "mañana" if dias == 1 else f"en {dias} días"


# ------------------------------------------------------------------ reglas (puras)
def reglas_saldo(p: modelo.Proyeccion, moneda: str) -> list[Disparo]:
    """Reglas de quiebre de caja y tendencia a partir de una proyección."""
    disparos: list[Disparo] = []
    if p.saldo_actual <= 0:
        disparos.append(
            Disparo(
                clave=f"QUIEBRE_CAJA:SALDO:{moneda}",
                tipo=TipoAlerta.QUIEBRE_CAJA,
                severidad=Severidad.CRITICA,
                titulo=f"Saldo negativo o en cero ({moneda})",
                mensaje=mensajes.ALERTA_CRITICA,
                moneda=moneda,
                datos={"saldo_actual": str(p.saldo_actual)},
            )
        )
    if p.deficits_consecutivos >= MESES_DEFICIT:
        disparos.append(
            Disparo(
                clave=f"QUIEBRE_CAJA:DEFICIT:{moneda}",
                tipo=TipoAlerta.QUIEBRE_CAJA,
                severidad=Severidad.CRITICA,
                titulo=f"Déficit recurrente ({moneda})",
                mensaje=mensajes.ALERTA_DEFICIT.format(p.deficits_consecutivos),
                moneda=moneda,
                datos={"meses": p.deficits_consecutivos},
            )
        )
    if p.saldo_actual > 0 and p.fecha_quiebre is not None:
        dias = (p.fecha_quiebre - p.hoy).days
        if dias <= DIAS_QUIEBRE:
            disparos.append(
                Disparo(
                    clave=f"QUIEBRE_CAJA:PROYECTADO:{moneda}",
                    tipo=TipoAlerta.QUIEBRE_CAJA,
                    severidad=Severidad.ALTA,
                    titulo=f"Quiebre de caja proyectado ({moneda})",
                    mensaje=(
                        f"{mensajes.ALERTA_QUIEBRE} Según la proyección, el saldo llegaría a "
                        f"cero el {p.fecha_quiebre:%d/%m/%Y} ({_cuando(dias)})."
                    ),
                    moneda=moneda,
                    datos={
                        "fecha_quiebre": p.fecha_quiebre.isoformat(),
                        "dias": dias,
                        "saldo_cierre_mes": str(p.cierre_mes.saldo_final),
                    },
                )
            )
    urgentes = any(d.severidad == Severidad.CRITICA for d in disparos) or any(
        d.severidad == Severidad.ALTA for d in disparos
    )
    neto = p.neto_variable_mensual + p.neto_recurrente_mensual
    if not urgentes and p.saldo_actual > 0 and neto < 0 and p.meses_historial > 0:
        a3 = p.a_meses(3)
        disparos.append(
            Disparo(
                clave=f"SALDO_BAJO:{moneda}",
                tipo=TipoAlerta.SALDO_BAJO,
                severidad=Severidad.MEDIA,
                titulo=f"Tu saldo viene en baja ({moneda})",
                mensaje=(
                    f"{mensajes.ALERTA_TENDENCIA} Se proyecta un neto de {_fmt(neto)} por mes "
                    f"y un saldo de {_fmt(a3.saldo_final)} al cierre de {a3.mes}."
                ),
                moneda=moneda,
                datos={"neto_mensual": str(neto), "saldo_3_meses": str(a3.saldo_final)},
            )
        )
    return disparos


def reglas_suscripcion(
    p: modelo.Proyeccion, flujos: list[modelo.Flujo], moneda: str
) -> list[Disparo]:
    mes = modelo.clave_mes(p.hoy)
    disparos = []
    for r in p.recurrentes:
        if r.tipo != TipoMovimiento.GASTO:
            continue
        cobros = [
            f
            for f in flujos
            if f.clave == r.clave
            and f.tipo == r.tipo
            and modelo.clave_mes(f.fecha) == mes
            and abs(float(f.impacto) - r.monto) <= 0.2 * abs(r.monto)
        ]
        if len(cobros) >= 2:
            disparos.append(
                Disparo(
                    clave=f"SUSCRIPCION:{moneda}:{r.clave}:{mes}",
                    tipo=TipoAlerta.SUSCRIPCION,
                    severidad=Severidad.BAJA,
                    titulo="Posible cobro duplicado",
                    mensaje=(
                        f"«{r.clave}» se cobró {len(cobros)} veces este mes. Revisá si se trata "
                        "de un cobro duplicado."
                    ),
                    moneda=moneda,
                    datos={"descripcion": r.clave, "cobros": len(cobros)},
                )
            )
    return disparos


def reglas_gasto_alto(
    gastos_mes: dict[str, dict[str, float]], p: modelo.Proyeccion, moneda: str
) -> list[Disparo]:
    """gastos_mes[categoria][YYYY-MM] = total gastado."""
    if p.meses_historial < modelo.MIN_MESES:
        return []
    mes = modelo.clave_mes(p.hoy)
    previos = list(p.netos_mensuales)[-modelo.MIN_MESES :]
    minimo = 0.10 * float(p.gasto_mensual_promedio)
    disparos = []
    for categoria, por_mes in gastos_mes.items():
        actual = por_mes.get(mes, 0.0)
        promedio = sum(por_mes.get(m, 0.0) for m in previos) / len(previos)
        if actual > FACTOR_GASTO_ALTO * promedio and actual - promedio > minimo:
            disparos.append(
                Disparo(
                    clave=f"GASTO_ALTO:{moneda}:{categoria}:{mes}",
                    tipo=TipoAlerta.GASTO_ALTO,
                    severidad=Severidad.BAJA,
                    titulo=f"Gasto alto en {categoria}",
                    mensaje=(
                        f"Este mes ya gastaste {_fmt(actual)} {moneda} en {categoria}, más que "
                        f"tu promedio de {_fmt(promedio)} de los últimos 3 meses."
                    ),
                    moneda=moneda,
                    datos={"categoria": categoria, "actual": actual, "promedio": promedio},
                )
            )
    return disparos


# ------------------------------------------------------------------ datos
def _gastos_por_categoria(
    session: Session, usuario_id: uuid.UUID, moneda: str, ahora: datetime
) -> dict[str, dict[str, float]]:
    hoy = a_local(ahora).date()
    desde = inicio_del_dia((hoy.replace(day=1) - timedelta(days=31 * 3)).replace(day=1))
    filas = session.execute(
        select(Movimiento.fecha, Categoria.nombre, Movimiento.monto)
        .join(Categoria, Categoria.id == Movimiento.categoria_id)
        .join(Cuenta, Cuenta.id == Movimiento.cuenta_id)
        .where(
            Movimiento.usuario_id == usuario_id,
            Movimiento.moneda == moneda,
            Movimiento.tipo == TipoMovimiento.GASTO,
            Cuenta.activa.is_(True),
            Movimiento.fecha >= desde,
        )
    ).all()
    total: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for fecha, nombre, monto in filas:
        total[nombre][modelo.clave_mes(a_local(fecha).date())] += float(monto)
    return total


def detectar(session: Session, usuario_id: uuid.UUID, ahora: datetime) -> Resultado:
    """Calcula las proyecciones de cada moneda y las alertas que corresponden."""
    res = Resultado()
    disparos = res.disparos
    for moneda in svc_proyeccion.monedas_proyectables(session, usuario_id):
        fl = svc_proyeccion.flujos(session, usuario_id, moneda, ahora)
        saldo = svc_proyeccion.saldo_actual(session, usuario_id, moneda)
        if not fl and saldo == 0:
            continue  # moneda sin actividad: nada que analizar (precondición de CU-06)
        p = modelo.proyectar(fl, saldo, a_local(ahora).date())
        res.proyecciones[moneda] = p
        disparos += reglas_saldo(p, moneda)
        disparos += reglas_suscripcion(p, fl, moneda)
        disparos += reglas_gasto_alto(
            _gastos_por_categoria(session, usuario_id, moneda, ahora), p, moneda
        )
    return res


# ------------------------------------------------------------------ evaluación
def evaluar(
    session: Session, usuario: Usuario, ahora: datetime, mailer: Mailer | None
) -> Resultado:
    """Corre las reglas, crea/actualiza/resuelve alertas, guarda las proyecciones y avisa."""
    res = detectar(session, usuario.id, ahora)
    disparos = res.disparos
    vigentes = {
        a.clave: a
        for a in session.scalars(
            select(Alerta).where(Alerta.usuario_id == usuario.id, Alerta.estado.in_(VIGENTES))
        )
    }
    por_clave = {d.clave: d for d in disparos}
    nuevas: list[tuple[Alerta, Notificacion]] = []
    for clave, d in por_clave.items():
        a = vigentes.get(clave)
        if a is not None:
            a.titulo, a.mensaje, a.datos = d.titulo, d.mensaje, d.datos
            continue
        a = Alerta(
            id=uuid.uuid4(),
            usuario_id=usuario.id,
            tipo=d.tipo.value,
            severidad=d.severidad.value,
            titulo=d.titulo,
            mensaje=d.mensaje,
            fecha_creacion=ahora,
            estado=EstadoAlerta.ACTIVA.value,
            clave=clave,
            moneda=d.moneda,
            datos=d.datos,
        )
        correo = "NO_CORRESPONDE"
        if d.severidad.value in SEVERIDADES_CORREO:
            correo = "PENDIENTE" if usuario.alertas_correo else "DESACTIVADO"
        n = Notificacion(
            id=uuid.uuid4(),
            usuario_id=usuario.id,
            tipo=d.tipo.value,
            titulo=d.titulo,
            mensaje=d.mensaje,
            data={"alerta_id": str(a.id), "severidad": d.severidad.value, "correo": correo},
            fecha_creacion=ahora,
            leida=False,
        )
        session.add_all([a, n])
        nuevas.append((a, n))
    for clave, a in vigentes.items():
        if clave not in por_clave:
            a.estado = EstadoAlerta.RESUELTA.value
            a.fecha_resolucion = ahora
            res.resueltas += 1
    for moneda, p in res.proyecciones.items():
        svc_proyeccion.guardar(session, usuario.id, moneda, p, ahora)
    session.commit()

    # Correo después de confirmar: un SMTP lento o caído no deshace la alerta.
    for a, n in nuevas:
        if n.data and n.data.get("correo") == "PENDIENTE":
            n.data = {**n.data, "correo": _enviar(mailer, usuario, a)}
    if nuevas:
        session.commit()
    res.nuevas = [a for a, _ in nuevas]
    return res


def _enviar(mailer: Mailer | None, usuario: Usuario, a: Alerta) -> str:
    if mailer is None:
        return "FALLIDO"
    asunto, texto = plantillas.alerta(
        usuario.nombre, a.titulo, a.mensaje, f"{get_settings().app_public_url}/alertas"
    )
    try:
        mailer.enviar(usuario.email, asunto, texto)
    except MailerError:
        return "FALLIDO"
    return "ENVIADO"


def reevaluar_seguro(
    session: Session, usuario_id: uuid.UUID, ahora: datetime, mailer: Mailer | None
) -> None:
    """Reevalúa después de un cambio (tiempo real, CU-06). Nunca rompe la operación que lo
    disparó: si algo falla, se registra y la alerta se recalcula en la próxima pasada."""
    try:
        usuario = session.get(Usuario, usuario_id)
        if usuario is not None:
            evaluar(session, usuario, ahora, mailer)
    except Exception:
        session.rollback()
        log.exception("no se pudieron evaluar las alertas")


# ------------------------------------------------------------------ consultas
def nivel_riesgo(alertas: list[Alerta]) -> str:
    """CU-08: ALTO con alertas ALTA o CRITICA vigentes, MEDIO con MEDIA, si no BAJO."""
    sev = {a.severidad for a in alertas if a.estado in VIGENTES}
    if sev & SEVERIDADES_CORREO:
        return "ALTO"
    if Severidad.MEDIA.value in sev:
        return "MEDIO"
    return "BAJO"


def vigentes(session: Session, usuario_id: uuid.UUID) -> list[Alerta]:
    alertas = list(
        session.scalars(
            select(Alerta).where(Alerta.usuario_id == usuario_id, Alerta.estado.in_(VIGENTES))
        )
    )
    return sorted(
        alertas, key=lambda a: (-ORDEN_SEVERIDAD[a.severidad], -a.fecha_creacion.timestamp())
    )


def listar(
    session: Session,
    usuario_id: uuid.UUID,
    *,
    estado: str | None,
    severidad: str | None,
    limite: int = 50,
) -> list[Alerta]:
    q = select(Alerta).where(Alerta.usuario_id == usuario_id)
    if estado == "VIGENTES":
        q = q.where(Alerta.estado.in_(VIGENTES))
    elif estado:
        q = q.where(Alerta.estado == estado)
    if severidad:
        q = q.where(Alerta.severidad == severidad)
    return list(session.scalars(q.order_by(Alerta.fecha_creacion.desc()).limit(limite)))


def marcar_leida(
    session: Session, usuario_id: uuid.UUID, alerta_id: uuid.UUID, ahora: datetime
) -> Alerta:
    a = session.get(Alerta, alerta_id)
    if a is None or a.usuario_id != usuario_id:
        raise AppError(404, "NO_ENCONTRADA", mensajes.ALERTA_NO_ENCONTRADA)
    if a.estado == EstadoAlerta.ACTIVA.value:
        a.estado = EstadoAlerta.LEIDA.value
    if a.fecha_lectura is None:
        a.fecha_lectura = ahora
    _leer_notificaciones(session, usuario_id, [a.id])
    session.commit()
    return a


def marcar_todas_leidas(session: Session, usuario_id: uuid.UUID, ahora: datetime) -> int:
    ids = list(
        session.scalars(
            select(Alerta.id).where(
                Alerta.usuario_id == usuario_id, Alerta.estado == EstadoAlerta.ACTIVA.value
            )
        )
    )
    if ids:
        session.execute(
            update(Alerta)
            .where(Alerta.id.in_(ids))
            .values(estado=EstadoAlerta.LEIDA.value, fecha_lectura=ahora)
        )
        _leer_notificaciones(session, usuario_id, ids)
    session.commit()
    return len(ids)


def _leer_notificaciones(
    session: Session, usuario_id: uuid.UUID, alerta_ids: list[uuid.UUID]
) -> None:
    session.execute(
        update(Notificacion)
        .where(
            Notificacion.usuario_id == usuario_id,
            Notificacion.data["alerta_id"].astext.in_([str(i) for i in alerta_ids]),
        )
        .values(leida=True)
    )


# ------------------------------------------------------------------ notificaciones
def notificaciones(
    session: Session, usuario_id: uuid.UUID, limite: int = 20
) -> tuple[list[Notificacion], int]:
    items = list(
        session.scalars(
            select(Notificacion)
            .where(Notificacion.usuario_id == usuario_id)
            .order_by(Notificacion.fecha_creacion.desc())
            .limit(limite)
        )
    )
    no_leidas = session.scalar(
        select(func.count())
        .select_from(Notificacion)
        .where(Notificacion.usuario_id == usuario_id, Notificacion.leida.is_(False))
    )
    return items, int(no_leidas or 0)


def leer_notificacion(session: Session, usuario_id: uuid.UUID, notificacion_id: uuid.UUID) -> None:
    n = session.get(Notificacion, notificacion_id)
    if n is None or n.usuario_id != usuario_id:
        raise AppError(404, "NO_ENCONTRADA", mensajes.NOTIFICACION_NO_ENCONTRADA)
    n.leida = True
    session.commit()


def leer_todas_notificaciones(session: Session, usuario_id: uuid.UUID) -> int:
    r = session.execute(
        update(Notificacion)
        .where(Notificacion.usuario_id == usuario_id, Notificacion.leida.is_(False))
        .values(leida=True)
    )
    session.commit()
    return r.rowcount
