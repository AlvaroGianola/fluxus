"""CU-09 (proyección), H0011 (precisión), CU-06 (alertas) y notificaciones (H0013)."""

import uuid
from typing import Literal

from fastapi import APIRouter

from app.api.deps import ClockDep, SessionDep, UsuarioActual
from app.core import mensajes
from app.core.errors import AppError
from app.core.tiempo import a_local
from app.ml import proyeccion as modelo
from app.models import MONEDAS, Alerta, Notificacion
from app.schemas.auth import MensajeOut
from app.schemas.proyeccion import (
    AlertaOut,
    AlertasOut,
    ErrorMesOut,
    MesProyectadoOut,
    NotificacionesOut,
    NotificacionOut,
    PrecisionOut,
    ProyeccionOut,
    PuntoProyectadoOut,
    RecurrenteOut,
)
from app.services import alertas as svc_alertas
from app.services import proyeccion as svc

router = APIRouter(tags=["proyección y alertas"])

DIAS_SERIE = 62  # la serie diaria cubre este mes y el próximo


def _moneda(moneda: str) -> str:
    moneda = moneda.upper()
    if moneda not in MONEDAS:
        raise AppError(422, "DATOS_INVALIDOS", mensajes.DATOS_INVALIDOS)
    return moneda


def _mes(m: modelo.MesProyectado) -> MesProyectadoOut:
    return MesProyectadoOut(
        mes=m.mes,
        saldo_inicial=m.saldo_inicial,
        saldo_final=m.saldo_final,
        inferior=m.inferior,
        superior=m.superior,
    )


@router.get("/proyeccion", response_model=ProyeccionOut)
def proyeccion(
    usuario: UsuarioActual, session: SessionDep, clock: ClockDep, moneda: str = "ARS"
) -> ProyeccionOut:
    """Proyección del saldo a fin de mes y a 1, 3 y 6 meses (CU-09). Se guarda (H0010)."""
    moneda = _moneda(moneda)
    ahora = clock.now()
    fl = svc.flujos(session, usuario.id, moneda, ahora)
    saldo = svc.saldo_actual(session, usuario.id, moneda)
    p = modelo.proyectar(fl, saldo, a_local(ahora).date())
    sin_datos = not fl
    if not sin_datos:
        svc.guardar(session, usuario.id, moneda, p, ahora)
        session.commit()
    mensaje = None
    if sin_datos:
        mensaje = mensajes.SALUD_SIN_DATOS
    elif p.parcial:
        mensaje = mensajes.PROYECCION_PARCIAL
    return ProyeccionOut(
        moneda=moneda,
        saldo_actual=p.saldo_actual,
        cierre_mes=_mes(p.cierre_mes) if p.meses else None,
        meses=[_mes(m) for m in p.meses],
        serie=[
            PuntoProyectadoOut(
                fecha=x.fecha, saldo=x.saldo, inferior=x.inferior, superior=x.superior
            )
            for x in p.serie[:DIAS_SERIE]
        ],
        recurrentes=[
            RecurrenteOut(descripcion=r.clave, tipo=r.tipo, monto=modelo._q(r.monto), dia=r.dia)
            for r in p.recurrentes
        ],
        neto_recurrente_mensual=p.neto_recurrente_mensual,
        neto_variable_mensual=p.neto_variable_mensual,
        meses_historial=p.meses_historial,
        parcial=p.parcial,
        confianza=p.confianza,
        fecha_quiebre=p.fecha_quiebre,
        dias_hasta_quiebre=(p.fecha_quiebre - p.hoy).days if p.fecha_quiebre else None,
        sin_datos=sin_datos,
        mensaje=mensaje,
        aviso=mensajes.PROYECCION_AVISO,
        modelo=f"{modelo.NOMBRE}-{modelo.VERSION}",
    )


@router.get("/proyeccion/precision", response_model=PrecisionOut)
def precision(
    usuario: UsuarioActual, session: SessionDep, clock: ClockDep, moneda: str = "ARS"
) -> PrecisionOut:
    """H0011 con los datos del usuario: proyección vs. saldo real de los meses cerrados."""
    moneda = _moneda(moneda)
    v = svc.precision(session, usuario.id, moneda, clock.now())
    return PrecisionOut(
        moneda=moneda,
        meses_evaluados=len(v.detalle),
        mae=v.mae,
        mape=v.mape,
        wape=v.wape,
        umbral_mape=v.umbral_mape,
        detalle=[
            ErrorMesOut(
                mes=e.mes,
                proyectado=e.proyectado,
                real=e.real,
                error=e.error,
                meses_historial=e.meses_historial,
            )
            for e in v.detalle
        ],
        mensaje=None if v.detalle else mensajes.PRECISION_SIN_DATOS,
    )


# ------------------------------------------------------------------ alertas
def alerta_out(a: Alerta) -> AlertaOut:
    return AlertaOut(
        id=a.id,
        tipo=a.tipo,
        severidad=a.severidad,
        titulo=a.titulo,
        mensaje=a.mensaje,
        estado=a.estado,
        moneda=a.moneda,
        datos=a.datos,
        fecha_creacion=a.fecha_creacion,
        fecha_lectura=a.fecha_lectura,
        fecha_resolucion=a.fecha_resolucion,
    )


EstadoFiltro = Literal["VIGENTES", "ACTIVA", "LEIDA", "RESUELTA", "TODAS"]
SeveridadFiltro = Literal["INFO", "BAJA", "MEDIA", "ALTA", "CRITICA"]


@router.get("/alertas", response_model=AlertasOut)
def alertas(
    usuario: UsuarioActual,
    session: SessionDep,
    estado: EstadoFiltro = "VIGENTES",
    severidad: SeveridadFiltro | None = None,
) -> AlertasOut:
    """Centro de alertas. Por defecto, las vigentes (activas y leídas) por severidad."""
    vigentes = svc_alertas.vigentes(session, usuario.id)
    if estado == "VIGENTES" and severidad is None:
        items = vigentes
    else:
        items = svc_alertas.listar(
            session,
            usuario.id,
            estado=None if estado == "TODAS" else estado,
            severidad=severidad,
        )
    return AlertasOut(
        items=[alerta_out(a) for a in items],
        vigentes=len(vigentes),
        no_leidas=sum(1 for a in vigentes if a.estado == "ACTIVA"),
        nivel_riesgo=svc_alertas.nivel_riesgo(vigentes),
    )


@router.post("/alertas/leer-todas", response_model=MensajeOut)
def leer_todas(usuario: UsuarioActual, session: SessionDep, clock: ClockDep) -> MensajeOut:
    n = svc_alertas.marcar_todas_leidas(session, usuario.id, clock.now())
    return MensajeOut(mensaje=mensajes.ALERTAS_LEIDAS.format(n))


@router.post("/alertas/{alerta_id}/leer", response_model=AlertaOut)
def leer(
    alerta_id: uuid.UUID, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> AlertaOut:
    return alerta_out(svc_alertas.marcar_leida(session, usuario.id, alerta_id, clock.now()))


# ------------------------------------------------------------------ notificaciones
def notificacion_out(n: Notificacion) -> NotificacionOut:
    return NotificacionOut(
        id=n.id,
        tipo=n.tipo,
        titulo=n.titulo,
        mensaje=n.mensaje,
        data=n.data,
        fecha_creacion=n.fecha_creacion,
        leida=n.leida,
    )


@router.get("/notificaciones", response_model=NotificacionesOut)
def notificaciones(usuario: UsuarioActual, session: SessionDep) -> NotificacionesOut:
    items, no_leidas = svc_alertas.notificaciones(session, usuario.id)
    return NotificacionesOut(items=[notificacion_out(n) for n in items], no_leidas=no_leidas)


@router.post("/notificaciones/leer-todas", response_model=MensajeOut)
def leer_todas_notificaciones(usuario: UsuarioActual, session: SessionDep) -> MensajeOut:
    n = svc_alertas.leer_todas_notificaciones(session, usuario.id)
    return MensajeOut(mensaje=mensajes.NOTIFICACIONES_LEIDAS.format(n))


@router.post("/notificaciones/{notificacion_id}/leer", response_model=MensajeOut)
def leer_notificacion(
    notificacion_id: uuid.UUID, usuario: UsuarioActual, session: SessionDep
) -> MensajeOut:
    svc_alertas.leer_notificacion(session, usuario.id, notificacion_id)
    return MensajeOut(mensaje=mensajes.NOTIFICACIONES_LEIDAS.format(1))
