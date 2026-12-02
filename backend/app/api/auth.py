"""Endpoints de identidad: CU-12 (registro/activación) y CU-13 (login con OTP)."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import UsuarioActual
from app.config import get_settings
from app.core import mensajes
from app.core.clock import Clock, get_clock
from app.core.errors import AppError
from app.core.rate_limit import (
    LIMITE_ACTIVAR,
    LIMITE_CAMBIO_PASSWORD,
    LIMITE_LOGIN,
    LIMITE_RECUPERAR,
    LIMITE_REENVIO,
    LIMITE_REENVIO_OTP,
    LIMITE_REFRESH,
    LIMITE_REGISTRO,
    LIMITE_VERIFICAR,
    limiter,
)
from app.db import get_session
from app.email.mailer import Mailer, get_mailer
from app.schemas.auth import (
    ActivarIn,
    CambiarPasswordIn,
    DesafioIn,
    DesafioOut,
    EmailIn,
    LoginIn,
    MensajeOut,
    RegistroIn,
    RegistroOut,
    RestablecerIn,
    SesionOut,
    UsuarioOut,
    VerificarIn,
)
from app.services import auth as svc

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_REFRESH = "fluxus_refresh"
COOKIE_PATH = "/api/auth"
# Cabecera propia exigida en refresh/logout: un formulario de otro sitio no puede
# mandarla, así que es una defensa CSRF extra además de SameSite=Strict.
CSRF_HEADER = "X-Requested-With"
CSRF_VALOR = "fluxus"

SessionDep = Annotated[Session, Depends(get_session)]
ClockDep = Annotated[Clock, Depends(get_clock)]
MailerDep = Annotated[Mailer, Depends(get_mailer)]


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _set_refresh_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        COOKIE_REFRESH,
        token,
        max_age=s.refresh_days * 24 * 3600,
        path=COOKIE_PATH,
        httponly=True,
        secure=s.cookie_secure,
        samesite="strict",
    )


def _clear_refresh_cookie(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(
        COOKIE_REFRESH, path=COOKIE_PATH, httponly=True, secure=s.cookie_secure, samesite="strict"
    )


def _check_csrf(valor: str | None) -> None:
    if valor != CSRF_VALOR:
        raise AppError(403, "CSRF", mensajes.SIN_PERMISO)


def _sesion_out(sesion: svc.SesionEmitida, mensaje: str) -> SesionOut:
    return SesionOut(
        mensaje=mensaje,
        access_token=sesion.access_token,
        expira_en=sesion.expira_en,
        usuario=UsuarioOut.model_validate(sesion.usuario),
    )


# ------------------------------------------------------------------ CU-12
@router.post("/registro", status_code=status.HTTP_201_CREATED, response_model=RegistroOut)
@limiter.limit(LIMITE_REGISTRO)
def registro(
    request: Request, datos: RegistroIn, session: SessionDep, clock: ClockDep, mailer: MailerDep
) -> RegistroOut:
    resultado = svc.registrar(
        session,
        nombre=datos.nombre,
        email=datos.email,
        password=datos.password,
        password_confirmacion=datos.password_confirmacion,
        acepta_terminos=datos.acepta_terminos,
        ahora=clock.now(),
        mailer=mailer,
        ip=_ip(request),
    )
    mensaje = mensajes.REGISTRO_OK if resultado.correo_enviado else mensajes.REGISTRO_ERROR_CORREO
    return RegistroOut(mensaje=mensaje, correo_enviado=resultado.correo_enviado)


@router.post("/registro/reenviar", status_code=status.HTTP_202_ACCEPTED, response_model=MensajeOut)
@limiter.limit(LIMITE_REENVIO)
def reenviar(
    request: Request, datos: EmailIn, session: SessionDep, clock: ClockDep, mailer: MailerDep
) -> MensajeOut:
    svc.reenviar_activacion(
        session, email=datos.email, ahora=clock.now(), mailer=mailer, ip=_ip(request)
    )
    return MensajeOut(mensaje=mensajes.REENVIO_OK)


@router.post("/activar", response_model=MensajeOut)
@limiter.limit(LIMITE_ACTIVAR)
def activar(request: Request, datos: ActivarIn, session: SessionDep, clock: ClockDep) -> MensajeOut:
    svc.activar(session, token=datos.token, ahora=clock.now(), ip=_ip(request))
    return MensajeOut(mensaje=mensajes.ACTIVACION_OK)


# ------------------------------------------------------------------ CU-13
@router.post("/login", response_model=DesafioOut)
@limiter.limit(LIMITE_LOGIN)
def login(
    request: Request, datos: LoginIn, session: SessionDep, clock: ClockDep, mailer: MailerDep
) -> DesafioOut:
    desafio_id = svc.iniciar_login(
        session,
        email=datos.email,
        password=datos.password,
        ahora=clock.now(),
        mailer=mailer,
        ip=_ip(request),
    )
    return DesafioOut(mensaje=mensajes.LOGIN_CODIGO_ENVIADO, desafio_id=desafio_id)


@router.post("/login/verificar", response_model=SesionOut)
@limiter.limit(LIMITE_VERIFICAR)
def verificar(
    request: Request,
    response: Response,
    datos: VerificarIn,
    session: SessionDep,
    clock: ClockDep,
    mailer: MailerDep,
) -> SesionOut:
    sesion = svc.verificar_otp(
        session,
        desafio_id=datos.desafio_id,
        codigo=datos.codigo.strip(),
        ahora=clock.now(),
        mailer=mailer,
        ip=_ip(request),
    )
    _set_refresh_cookie(response, sesion.refresh_token)
    return _sesion_out(sesion, mensajes.LOGIN_OK)


# ------------------------------------------------------------------ sesión
@router.post("/refresh", response_model=SesionOut)
@limiter.limit(LIMITE_REFRESH)
def refresh(
    request: Request,
    response: Response,
    session: SessionDep,
    clock: ClockDep,
    fluxus_refresh: Annotated[str | None, Cookie()] = None,
    x_requested_with: Annotated[str | None, Header()] = None,
) -> SesionOut:
    _check_csrf(x_requested_with)
    try:
        sesion = svc.renovar_sesion(
            session, refresh_token=fluxus_refresh, ahora=clock.now(), ip=_ip(request)
        )
    except AppError as e:
        e.headers = {**(e.headers or {}), "Set-Cookie": _cookie_borrada()}
        raise
    _set_refresh_cookie(response, sesion.refresh_token)
    return _sesion_out(sesion, "Sesión renovada.")


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    session: SessionDep,
    clock: ClockDep,
    fluxus_refresh: Annotated[str | None, Cookie()] = None,
    x_requested_with: Annotated[str | None, Header()] = None,
) -> Response:
    _check_csrf(x_requested_with)
    svc.cerrar_sesion(session, refresh_token=fluxus_refresh, ahora=clock.now(), ip=_ip(request))
    response.status_code = status.HTTP_204_NO_CONTENT
    _clear_refresh_cookie(response)
    return response


@router.post("/login/reenviar", response_model=MensajeOut)
@limiter.limit(LIMITE_REENVIO_OTP)
def reenviar_codigo(
    request: Request, datos: DesafioIn, session: SessionDep, clock: ClockDep, mailer: MailerDep
) -> MensajeOut:
    """CU-13: el usuario pide un código nuevo sin esperar a que venza."""
    svc.reenviar_otp(
        session, desafio_id=datos.desafio_id, ahora=clock.now(), mailer=mailer, ip=_ip(request)
    )
    return MensajeOut(mensaje=mensajes.OTP_REENVIADO)


# ------------------------------------------------------------------ CU-16 (agregado)
@router.post("/recuperar", status_code=status.HTTP_202_ACCEPTED, response_model=MensajeOut)
@limiter.limit(LIMITE_RECUPERAR)
def recuperar(
    request: Request, datos: EmailIn, session: SessionDep, clock: ClockDep, mailer: MailerDep
) -> MensajeOut:
    svc.solicitar_recuperacion(
        session, email=datos.email, ahora=clock.now(), mailer=mailer, ip=_ip(request)
    )
    return MensajeOut(mensaje=mensajes.RECUPERACION_SOLICITADA)


@router.post("/recuperar/confirmar", response_model=MensajeOut)
@limiter.limit(LIMITE_ACTIVAR)
def restablecer(
    request: Request, response: Response, datos: RestablecerIn, session: SessionDep, clock: ClockDep
) -> MensajeOut:
    svc.restablecer_password(
        session,
        token=datos.token,
        password=datos.password,
        password_confirmacion=datos.password_confirmacion,
        ahora=clock.now(),
        ip=_ip(request),
    )
    _clear_refresh_cookie(response)
    return MensajeOut(mensaje=mensajes.RECUPERACION_OK)


# ------------------------------------------------------------------ CU-17 (agregado)
# Vive bajo /api/auth porque ahí llega la cookie de refresh: se usa para conservar la
# sesión actual y cerrar todas las demás.
@router.post("/password", response_model=MensajeOut)
@limiter.limit(LIMITE_CAMBIO_PASSWORD)
def cambiar_password(
    request: Request,
    datos: CambiarPasswordIn,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    fluxus_refresh: Annotated[str | None, Cookie()] = None,
) -> MensajeOut:
    svc.cambiar_password(
        session,
        usuario=usuario,
        actual=datos.actual,
        nueva=datos.nueva,
        confirmacion=datos.confirmacion,
        refresh_token=fluxus_refresh,
        ahora=clock.now(),
        ip=_ip(request),
    )
    return MensajeOut(mensaje=mensajes.PASSWORD_CAMBIADA)


def _cookie_borrada() -> str:
    """Cabecera Set-Cookie que elimina la cookie de refresh (para respuestas de error)."""
    tmp = Response()
    _clear_refresh_cookie(tmp)
    return tmp.headers["set-cookie"]
