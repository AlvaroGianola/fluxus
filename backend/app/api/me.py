"""Perfil del usuario autenticado: consultar (/me), editar (CU-18), aceptar los términos,
exportar todos sus datos y eliminar la cuenta (CU-15)."""

import json

from fastapi import APIRouter, Request, Response

from app.api.deps import ClockDep, MailerDep, SessionDep, UsuarioActual, client_ip
from app.config import get_settings
from app.core import mensajes
from app.core.errors import AppError
from app.core.legal import TERMINOS_VERSION
from app.core.rate_limit import LIMITE_BAJA, LIMITE_EXPORTAR, limiter
from app.schemas.auth import (
    BajaConfirmarIn,
    BajaDesafioIn,
    BajaSolicitarIn,
    DesafioOut,
    MensajeOut,
    PerfilIn,
    PerfilOut,
    TerminosIn,
    UsuarioOut,
)
from app.services import auth as svc
from app.services import baja
from app.services.auditoria import auditar
from app.services.exportar_datos import exportar

router = APIRouter(tags=["usuario"])

# La cookie de refresh vive en /api/auth (ver api/auth.py); se puede borrar desde acá
# porque el navegador acepta un Set-Cookie para otra ruta del mismo sitio.
COOKIE_REFRESH = "fluxus_refresh"
COOKIE_PATH = "/api/auth"


@router.get("/me", response_model=UsuarioOut)
def me(usuario: UsuarioActual) -> UsuarioOut:
    return UsuarioOut.model_validate(usuario)


@router.patch("/me", response_model=PerfilOut)
def actualizar_perfil(
    request: Request, datos: PerfilIn, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> PerfilOut:
    """CU-18 (agregado): nombre y preferencia de alertas por correo."""
    u = svc.actualizar_perfil(
        session,
        usuario=usuario,
        nombre=datos.nombre,
        alertas_correo=datos.alertas_correo,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    return PerfilOut(mensaje=mensajes.PERFIL_ACTUALIZADO, usuario=UsuarioOut.model_validate(u))


# ------------------------------------------------------------------ términos (Fase 8)
@router.post("/me/terminos", response_model=PerfilOut)
def aceptar_terminos(
    request: Request,
    datos: TerminosIn,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
) -> PerfilOut:
    """Acepta la versión vigente (cuentas anteriores o términos actualizados)."""
    if datos.version != TERMINOS_VERSION:
        raise AppError(409, "TERMINOS_VERSION_INVALIDA", mensajes.TERMINOS_VERSION_INVALIDA)
    ahora = clock.now()
    usuario.terminos_version = TERMINOS_VERSION
    usuario.terminos_aceptados_en = ahora
    auditar(
        session,
        accion="TERMINOS_ACEPTADOS",
        entidad="usuario",
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=client_ip(request),
    )
    session.commit()
    session.refresh(usuario)
    return PerfilOut(
        mensaje=mensajes.TERMINOS_ACEPTADOS, usuario=UsuarioOut.model_validate(usuario)
    )


# ------------------------------------------------------------------ exportación (Fase 8)
@router.get("/me/exportar", response_class=Response)
@limiter.limit(LIMITE_EXPORTAR)
def exportar_datos(
    request: Request, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> Response:
    """Todos los datos del usuario en JSON (derecho de acceso, Ley 25.326)."""
    ahora = clock.now()
    datos = exportar(session, usuario, ahora)
    auditar(
        session,
        accion="EXPORTACION_DATOS",
        entidad="usuario",
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=client_ip(request),
    )
    session.commit()
    nombre = f"fluxus-datos-{ahora.date().isoformat()}.json"
    return Response(
        content=json.dumps(datos, ensure_ascii=False, indent=2),
        media_type="application/json; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}"',
            "Cache-Control": "no-store",
        },
    )


# ------------------------------------------------------------------ CU-15
@router.post("/me/baja", response_model=DesafioOut)
@limiter.limit(LIMITE_BAJA)
def solicitar_baja(
    request: Request,
    datos: BajaSolicitarIn,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    mailer: MailerDep,
) -> DesafioOut:
    """Pasos 5 a 7: valida la contraseña y envía el código de confirmación."""
    desafio = baja.solicitar(
        session,
        usuario=usuario,
        password=datos.password,
        ahora=clock.now(),
        mailer=mailer,
        ip=client_ip(request),
    )
    return DesafioOut(mensaje=mensajes.BAJA_CODIGO_ENVIADO, desafio_id=desafio)


@router.post("/me/baja/reenviar", response_model=MensajeOut)
@limiter.limit(LIMITE_BAJA)
def reenviar_codigo_baja(
    request: Request,
    datos: BajaDesafioIn,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    mailer: MailerDep,
) -> MensajeOut:
    baja.reenviar(
        session,
        usuario=usuario,
        desafio_id=datos.desafio_id,
        ahora=clock.now(),
        mailer=mailer,
        ip=client_ip(request),
    )
    return MensajeOut(mensaje=mensajes.BAJA_CODIGO_REENVIADO)


@router.post("/me/baja/confirmar", response_model=MensajeOut)
@limiter.limit(LIMITE_BAJA)
def confirmar_baja(
    request: Request,
    response: Response,
    datos: BajaConfirmarIn,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    mailer: MailerDep,
) -> MensajeOut:
    """Pasos 8 a 12: valida el código, borra la cuenta y cierra la sesión."""
    baja.confirmar(
        session,
        usuario=usuario,
        desafio_id=datos.desafio_id,
        codigo=datos.codigo,
        ahora=clock.now(),
        mailer=mailer,
        ip=client_ip(request),
    )
    s = get_settings()
    response.delete_cookie(
        COOKIE_REFRESH, path=COOKIE_PATH, httponly=True, secure=s.cookie_secure, samesite="strict"
    )
    return MensajeOut(mensaje=mensajes.BAJA_OK)
