"""CU-05: reglas de categorización (Tabla 6), recategorización, sugerencia y métricas."""

import uuid
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Request, status

from app.api.deps import ClockDep, SessionDep, UsuarioActual, client_ip
from app.core import mensajes
from app.models import ReglaCategorizacion
from app.schemas.auth import MensajeOut
from app.schemas.finanzas import (
    MetricasOut,
    ReglaIn,
    ReglaOut,
    ReglaPatch,
    ReglaRespuesta,
    SugerenciaIn,
    SugerenciaOut,
)
from app.services import categorizacion as svc

router = APIRouter(tags=["categorización"])


def regla_out(r: ReglaCategorizacion) -> ReglaOut:
    return ReglaOut(
        id=r.id,
        nombre=r.nombre,
        descripcion=r.descripcion,
        condiciones=r.condiciones,
        categoria_id=r.categoria_id,
        categoria_nombre=r.categoria.nombre if r.categoria else "",
        prioridad=r.prioridad,
        activa=r.activa,
    )


@router.get("/reglas", response_model=list[ReglaOut])
def listar(usuario: UsuarioActual, session: SessionDep) -> list[ReglaOut]:
    return [regla_out(r) for r in svc.listar_reglas(session, usuario.id)]


@router.post("/reglas", response_model=ReglaRespuesta, status_code=status.HTTP_201_CREATED)
def crear(
    request: Request, datos: ReglaIn, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> ReglaRespuesta:
    r = svc.crear_regla(
        session,
        usuario_id=usuario.id,
        nombre=datos.nombre,
        descripcion=datos.descripcion,
        condiciones=datos.condiciones.model_dump(),
        categoria_id=datos.categoria_id,
        prioridad=datos.prioridad,
        activa=datos.activa,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    return ReglaRespuesta(mensaje=mensajes.REGLA_CREADA, regla=regla_out(r))


@router.patch("/reglas/{regla_id}", response_model=ReglaRespuesta)
def actualizar(
    request: Request,
    regla_id: uuid.UUID,
    datos: ReglaPatch,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
) -> ReglaRespuesta:
    cambios = datos.model_dump(exclude_unset=True)
    r = svc.actualizar_regla(
        session,
        usuario_id=usuario.id,
        regla_id=regla_id,
        cambios=cambios,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    return ReglaRespuesta(mensaje=mensajes.REGLA_ACTUALIZADA, regla=regla_out(r))


@router.delete("/reglas/{regla_id}", response_model=MensajeOut)
def eliminar(
    request: Request,
    regla_id: uuid.UUID,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
) -> MensajeOut:
    svc.eliminar_regla(
        session, usuario_id=usuario.id, regla_id=regla_id, ahora=clock.now(), ip=client_ip(request)
    )
    return MensajeOut(mensaje=mensajes.REGLA_ELIMINADA)


@router.post("/categorizacion/recategorizar", response_model=MensajeOut)
def recategorizar(
    request: Request, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> MensajeOut:
    n = svc.recategorizar(session, usuario.id, clock.now(), client_ip(request))
    return MensajeOut(mensaje=mensajes.RECATEGORIZADOS.format(n))


@router.post("/categorizacion/sugerir", response_model=SugerenciaOut)
def sugerir(datos: SugerenciaIn, usuario: UsuarioActual, session: SessionDep) -> SugerenciaOut:
    """Vista previa de CU-05 para el formulario (no guarda nada)."""
    monto = None
    if datos.monto not in (None, ""):
        try:
            monto = Decimal(str(datos.monto).replace(",", "."))
        except InvalidOperation:
            monto = None
    s = svc.sugerir(svc.armar_contexto(session, usuario.id), datos.descripcion, monto)
    return SugerenciaOut(
        categoria_id=s.categoria.id,
        categoria_nombre=s.categoria.nombre,
        metodo=s.metodo.value,
        confianza=s.confianza,
    )


@router.get("/categorizacion/metricas", response_model=MetricasOut)
def metricas(usuario: UsuarioActual, session: SessionDep) -> MetricasOut:
    return MetricasOut.model_validate(svc.metricas(session, usuario.id))
