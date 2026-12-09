"""Lógica de identidad: CU-12 (registro y activación) y CU-13 (login con OTP).

Cada función recibe la sesión, la hora actual (reloj inyectable) y, si envía correo, el
mailer. Los errores de negocio se lanzan como AppError con los mensajes del TP.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core import mensajes
from app.core.errors import AppError
from app.core.legal import TERMINOS_VERSION
from app.email import plantillas
from app.email.mailer import Mailer, MailerError
from app.models import CodigoOtp, EstadoUsuario, SesionRefresh, TokenVerificacion, Usuario
from app.models.auth import PropositoOtp, PropositoToken
from app.security import tokens
from app.security.passwords import cumple_politica, hash_password, verify_password
from app.services.auditoria import auditar

log = logging.getLogger(__name__)

MAX_INTENTOS = 5
DURACION_BLOQUEO = timedelta(minutes=15)
VIDA_ENLACE_ACTIVACION = timedelta(hours=24)
VIDA_OTP = timedelta(minutes=10)
VIDA_ENLACE_RECUPERACION = timedelta(minutes=30)
MAX_REENVIOS_OTP = 3
ENTIDAD = "usuario"


# ---------------------------------------------------------------- utilidades
def normalizar_email(email: str) -> str | None:
    """Devuelve el correo normalizado en minúsculas, o None si el formato no es válido."""
    try:
        info = validate_email(email.strip(), check_deliverability=False)
    except EmailNotValidError:
        return None
    normalizado = info.normalized.lower()
    return normalizado if len(normalizado) <= 150 else None


def _buscar_por_email(session: Session, email: str) -> Usuario | None:
    return session.scalar(select(Usuario).where(Usuario.email == email))


def _esta_bloqueado(usuario: Usuario, ahora: datetime) -> bool:
    return usuario.bloqueado_hasta is not None and usuario.bloqueado_hasta > ahora


def _error_bloqueo(usuario: Usuario, ahora: datetime) -> AppError:
    restante = 0
    if usuario.bloqueado_hasta is not None:
        restante = int((usuario.bloqueado_hasta - ahora).total_seconds())
    return AppError(
        423,
        "CUENTA_BLOQUEADA",
        mensajes.LOGIN_BLOQUEADO,
        headers={"Retry-After": str(max(restante, 1))},
    )


def _limpiar_bloqueo_vencido(usuario: Usuario, ahora: datetime) -> None:
    if usuario.bloqueado_hasta is not None and usuario.bloqueado_hasta <= ahora:
        usuario.bloqueado_hasta = None
        usuario.intentos_fallidos = 0


def _registrar_fallo(
    session: Session, usuario: Usuario, ahora: datetime, ip: str | None, motivo: str
) -> bool:
    """Suma un intento fallido (contraseña u OTP). Devuelve True si quedó bloqueado."""
    usuario.intentos_fallidos += 1
    bloqueado = usuario.intentos_fallidos >= MAX_INTENTOS
    auditar(
        session,
        accion="LOGIN_FALLIDO" if motivo == "password" else "OTP_FALLIDO",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
        detalle={"intentos": usuario.intentos_fallidos},
    )
    if bloqueado:
        usuario.bloqueado_hasta = ahora + DURACION_BLOQUEO
        auditar(
            session,
            accion="BLOQUEO",
            entidad=ENTIDAD,
            entidad_id=usuario.id,
            usuario_id=usuario.id,
            ahora=ahora,
            ip=ip,
            detalle={"motivo": motivo},
        )
    session.commit()
    return bloqueado


# ---------------------------------------------------------------- CU-12
@dataclass(frozen=True)
class ResultadoRegistro:
    usuario_id: uuid.UUID
    correo_enviado: bool


def _emitir_enlace(
    session: Session,
    usuario: Usuario,
    ahora: datetime,
    mailer: Mailer,
    proposito: PropositoToken = PropositoToken.ACTIVACION,
) -> bool:
    """Invalida los enlaces anteriores del mismo propósito, crea uno nuevo y lo envía.

    Devuelve True si el correo salió.
    """
    session.execute(
        update(TokenVerificacion)
        .where(
            TokenVerificacion.usuario_id == usuario.id,
            TokenVerificacion.proposito == proposito.value,
            TokenVerificacion.usado_en.is_(None),
        )
        .values(usado_en=ahora)
    )
    token = tokens.nuevo_token_opaco()
    vida = (
        VIDA_ENLACE_ACTIVACION
        if proposito == PropositoToken.ACTIVACION
        else VIDA_ENLACE_RECUPERACION
    )
    session.add(
        TokenVerificacion(
            usuario_id=usuario.id,
            proposito=proposito.value,
            token_hash=tokens.hash_token(token),
            creado=ahora,
            expira=ahora + vida,
        )
    )
    session.commit()
    base = get_settings().app_public_url.rstrip("/")
    if proposito == PropositoToken.ACTIVACION:
        asunto, texto = plantillas.activacion(usuario.nombre, f"{base}/activar?token={token}")
    else:
        asunto, texto = plantillas.recuperacion(usuario.nombre, f"{base}/restablecer?token={token}")
    try:
        mailer.enviar(usuario.email, asunto, texto)
    except MailerError:
        return False
    return True


def registrar(
    session: Session,
    *,
    nombre: str,
    email: str,
    password: str,
    password_confirmacion: str,
    ahora: datetime,
    mailer: Mailer,
    ip: str | None,
    acepta_terminos: bool = False,
) -> ResultadoRegistro:
    # Fase 9: el administrador puede cerrar el registro (REGISTRO_ABIERTO=false).
    if not get_settings().registro_abierto:
        raise AppError(403, "REGISTRO_CERRADO", mensajes.REGISTRO_CERRADO)
    nombre = nombre.strip()
    email_norm = normalizar_email(email)
    # Paso 4 / A1: formato de correo, fortaleza y coincidencia de contraseñas.
    if (
        not nombre
        or len(nombre) > 100
        or email_norm is None
        or not cumple_politica(password)
        or password != password_confirmacion
    ):
        raise AppError(422, "DATOS_INVALIDOS", mensajes.REGISTRO_DATOS_INVALIDOS)
    # Fase 8: sin aceptar términos y privacidad no se crea la cuenta.
    if not acepta_terminos:
        raise AppError(422, "TERMINOS_NO_ACEPTADOS", mensajes.TERMINOS_NO_ACEPTADOS)

    # Paso 5 / A2
    if _buscar_por_email(session, email_norm) is not None:
        raise AppError(409, "EMAIL_EXISTENTE", mensajes.REGISTRO_EMAIL_EXISTENTE)

    # Pasos 6 y 7
    usuario = Usuario(
        nombre=nombre,
        email=email_norm,
        password_hash=hash_password(password),
        fecha_registro=ahora,
        estado=EstadoUsuario.PENDIENTE_VALIDACION.value,
        intentos_fallidos=0,
        terminos_version=TERMINOS_VERSION,
        terminos_aceptados_en=ahora,
    )
    session.add(usuario)
    session.flush()
    auditar(
        session,
        accion="REGISTRO",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
    )
    # Paso 8 (si falla el envío: A3, la cuenta queda creada y se puede reenviar)
    enviado = _emitir_enlace(session, usuario, ahora, mailer)
    return ResultadoRegistro(usuario_id=usuario.id, correo_enviado=enviado)


def reenviar_activacion(
    session: Session, *, email: str, ahora: datetime, mailer: Mailer, ip: str | None
) -> None:
    """Responde siempre igual hacia afuera: no revela si el correo existe."""
    email_norm = normalizar_email(email)
    if email_norm is None:
        return
    usuario = _buscar_por_email(session, email_norm)
    if usuario is None or usuario.estado != EstadoUsuario.PENDIENTE_VALIDACION.value:
        return
    auditar(
        session,
        accion="REENVIO_ACTIVACION",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
    )
    _emitir_enlace(session, usuario, ahora, mailer)


def activar(session: Session, *, token: str, ahora: datetime, ip: str | None) -> None:
    """Pasos 9 y 10 del CU-12."""
    registro = _buscar_token(session, token, PropositoToken.ACTIVACION)
    if registro is None or registro.usado_en is not None:
        raise AppError(400, "ENLACE_INVALIDO", mensajes.ACTIVACION_INVALIDA)
    if registro.expira <= ahora:
        raise AppError(410, "ENLACE_VENCIDO", mensajes.ACTIVACION_VENCIDA)
    usuario = registro.usuario
    if usuario.estado != EstadoUsuario.PENDIENTE_VALIDACION.value:
        raise AppError(400, "ENLACE_INVALIDO", mensajes.ACTIVACION_INVALIDA)

    registro.usado_en = ahora
    usuario.estado = EstadoUsuario.ACTIVO.value
    auditar(
        session,
        accion="ACTIVACION",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
    )
    session.commit()


# ---------------------------------------------------------------- CU-13
def _enviar_otp(
    session: Session, desafio: CodigoOtp, usuario: Usuario, ahora: datetime, mailer: Mailer
) -> None:
    codigo = tokens.nuevo_codigo_otp()
    desafio.codigo_hash = tokens.hash_otp(codigo, desafio.id)
    desafio.creado = ahora
    desafio.expira = ahora + VIDA_OTP
    session.commit()
    asunto, texto = plantillas.codigo_otp(usuario.nombre, codigo)
    try:
        mailer.enviar(usuario.email, asunto, texto)
    except MailerError as e:
        raise AppError(503, "ERROR_CORREO", mensajes.LOGIN_ERROR_CORREO) from e


def iniciar_login(
    session: Session,
    *,
    email: str,
    password: str,
    ahora: datetime,
    mailer: Mailer,
    ip: str | None,
) -> uuid.UUID:
    """Pasos 3 a 7: valida credenciales, genera y envía el OTP. Devuelve el desafío."""
    email_norm = normalizar_email(email)
    usuario = _buscar_por_email(session, email_norm) if email_norm else None

    if usuario is None:
        verify_password(None, password)  # mismo costo que con un usuario real
        auditar(
            session,
            accion="LOGIN_FALLIDO",
            entidad=ENTIDAD,
            ahora=ahora,
            ip=ip,
            detalle={"motivo": "usuario_inexistente"},
        )
        session.commit()
        raise AppError(401, "CREDENCIALES_INVALIDAS", mensajes.LOGIN_CREDENCIALES_INVALIDAS)

    if _esta_bloqueado(usuario, ahora):
        raise _error_bloqueo(usuario, ahora)
    _limpiar_bloqueo_vencido(usuario, ahora)

    # Paso 4 / A1
    if not verify_password(usuario.password_hash, password):
        if _registrar_fallo(session, usuario, ahora, ip, motivo="password"):
            raise _error_bloqueo(usuario, ahora)
        raise AppError(401, "CREDENCIALES_INVALIDAS", mensajes.LOGIN_CREDENCIALES_INVALIDAS)

    # El estado se informa solo con la contraseña correcta (no revela cuentas ajenas).
    if usuario.estado == EstadoUsuario.PENDIENTE_VALIDACION.value:
        raise AppError(403, "CUENTA_NO_ACTIVADA", mensajes.LOGIN_CUENTA_NO_ACTIVADA)
    if usuario.estado != EstadoUsuario.ACTIVO.value:
        raise AppError(403, "CUENTA_NO_HABILITADA", mensajes.LOGIN_CUENTA_NO_HABILITADA)

    # Pasos 5 y 6: un desafío vigente por usuario.
    session.execute(
        update(CodigoOtp)
        .where(
            CodigoOtp.usuario_id == usuario.id,
            CodigoOtp.proposito == PropositoOtp.LOGIN.value,
            CodigoOtp.usado_en.is_(None),
        )
        .values(usado_en=ahora)
    )
    desafio = CodigoOtp(
        id=uuid.uuid4(), usuario_id=usuario.id, codigo_hash="", creado=ahora, expira=ahora
    )
    session.add(desafio)
    session.flush()
    _enviar_otp(session, desafio, usuario, ahora, mailer)
    return desafio.id


@dataclass(frozen=True)
class SesionEmitida:
    access_token: str
    expira_en: int
    refresh_token: str
    usuario: Usuario


def verificar_otp(
    session: Session,
    *,
    desafio_id: uuid.UUID,
    codigo: str,
    ahora: datetime,
    mailer: Mailer,
    ip: str | None,
) -> SesionEmitida:
    """Pasos 8 a 10: valida el código y emite la sesión."""
    desafio = session.get(CodigoOtp, desafio_id)
    if desafio is None or desafio.usado_en is not None or desafio.proposito != PropositoOtp.LOGIN:
        raise AppError(401, "OTP_INVALIDO", mensajes.OTP_INVALIDO)
    usuario = desafio.usuario

    if _esta_bloqueado(usuario, ahora):
        raise _error_bloqueo(usuario, ahora)
    if usuario.estado != EstadoUsuario.ACTIVO.value:
        raise AppError(401, "OTP_INVALIDO", mensajes.OTP_INVALIDO)

    # A3: código vencido → se genera y envía uno nuevo en el mismo desafío.
    if desafio.expira <= ahora:
        desafio.reenvios += 1
        auditar(
            session,
            accion="OTP_REENVIADO",
            entidad=ENTIDAD,
            entidad_id=usuario.id,
            usuario_id=usuario.id,
            ahora=ahora,
            ip=ip,
            detalle={"reenvio": desafio.reenvios},
        )
        _enviar_otp(session, desafio, usuario, ahora, mailer)
        raise AppError(410, "OTP_EXPIRADO", mensajes.OTP_EXPIRADO, desafio_id=str(desafio.id))

    # A2: código inválido (suma al mismo contador que la contraseña).
    if not (codigo.isdigit() and tokens.otp_coincide(codigo, desafio.id, desafio.codigo_hash)):
        if _registrar_fallo(session, usuario, ahora, ip, motivo="otp"):
            desafio.usado_en = ahora
            session.commit()
            raise _error_bloqueo(usuario, ahora)
        raise AppError(401, "OTP_INVALIDO", mensajes.OTP_INVALIDO)

    # Paso 10
    desafio.usado_en = ahora
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    usuario.ultimo_login = ahora
    refresh = _nueva_sesion_refresh(session, usuario, ahora, familia=uuid.uuid4())
    auditar(
        session,
        accion="LOGIN_OK",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
    )
    session.commit()
    access, expira_en = tokens.crear_access_token(usuario.id, usuario.rol, ahora)
    return SesionEmitida(access, expira_en, refresh, usuario)


# ---------------------------------------------------------------- sesión
def _nueva_sesion_refresh(
    session: Session, usuario: Usuario, ahora: datetime, familia: uuid.UUID
) -> str:
    token = tokens.nuevo_token_opaco()
    session.add(
        SesionRefresh(
            usuario_id=usuario.id,
            familia=familia,
            token_hash=tokens.hash_token(token),
            creado=ahora,
            expira=ahora + timedelta(days=get_settings().refresh_days),
        )
    )
    return token


def _revocar_familia(session: Session, familia: uuid.UUID, ahora: datetime) -> None:
    session.execute(
        update(SesionRefresh)
        .where(SesionRefresh.familia == familia, SesionRefresh.revocado_en.is_(None))
        .values(revocado_en=ahora)
    )


def _en_gracia(session: Session, actual: SesionRefresh, ahora: datetime) -> bool:
    """El token se ROTÓ hace menos de REFRESH_GRACIA_SEGUNDOS y la sesión sigue viva.

    Un token revocado por logout, cambio de contraseña o suspensión no tiene `rotado_en`,
    y si la familia ya no tiene ningún token vigente (la cerraron) tampoco hay gracia.
    """
    gracia = get_settings().refresh_gracia_segundos
    if gracia <= 0 or actual.rotado_en is None:
        return False
    if ahora - actual.rotado_en > timedelta(seconds=gracia):
        return False
    vigente = session.scalar(
        select(SesionRefresh.id).where(
            SesionRefresh.familia == actual.familia, SesionRefresh.revocado_en.is_(None)
        )
    )
    return vigente is not None


def renovar_sesion(
    session: Session, *, refresh_token: str | None, ahora: datetime, ip: str | None
) -> SesionEmitida:
    """Rota el refresh token. Reusar uno ya rotado revoca toda la sesión (robo probable)."""
    error = AppError(401, "SESION_INVALIDA", mensajes.SESION_INVALIDA)
    if not refresh_token:
        raise error
    actual = session.scalar(
        select(SesionRefresh).where(SesionRefresh.token_hash == tokens.hash_token(refresh_token))
    )
    if actual is None:
        raise error
    if actual.revocado_en is not None and _en_gracia(session, actual, ahora):
        # Fase 9: una recarga cortó la renovación anterior y el navegador se quedó con el
        # token viejo. Se emite otro en la misma familia en vez de cerrar la sesión.
        auditar(
            session,
            accion="REFRESH_GRACIA",
            entidad=ENTIDAD,
            entidad_id=actual.usuario_id,
            usuario_id=actual.usuario_id,
            ahora=ahora,
            ip=ip,
            detalle={"familia": str(actual.familia)},
        )
    elif actual.revocado_en is not None:
        _revocar_familia(session, actual.familia, ahora)
        auditar(
            session,
            accion="REFRESH_REUSO",
            entidad=ENTIDAD,
            entidad_id=actual.usuario_id,
            usuario_id=actual.usuario_id,
            ahora=ahora,
            ip=ip,
            detalle={"familia": str(actual.familia)},
        )
        session.commit()
        raise error
    usuario = actual.usuario
    if (
        actual.expira <= ahora
        or usuario.estado != EstadoUsuario.ACTIVO.value
        or _esta_bloqueado(usuario, ahora)
    ):
        raise error

    if actual.revocado_en is None:
        actual.revocado_en = ahora
        actual.rotado_en = ahora
    nuevo = _nueva_sesion_refresh(session, usuario, ahora, familia=actual.familia)
    session.commit()
    access, expira_en = tokens.crear_access_token(usuario.id, usuario.rol, ahora)
    return SesionEmitida(access, expira_en, nuevo, usuario)


def cerrar_sesion(
    session: Session, *, refresh_token: str | None, ahora: datetime, ip: str | None
) -> None:
    if not refresh_token:
        return
    actual = session.scalar(
        select(SesionRefresh).where(SesionRefresh.token_hash == tokens.hash_token(refresh_token))
    )
    if actual is None:
        return
    _revocar_familia(session, actual.familia, ahora)
    auditar(
        session,
        accion="LOGOUT",
        entidad=ENTIDAD,
        entidad_id=actual.usuario_id,
        usuario_id=actual.usuario_id,
        ahora=ahora,
        ip=ip,
    )
    session.commit()


# ---------------------------------------------------------------- utilidades de enlaces
def _buscar_token(
    session: Session, token: str, proposito: PropositoToken
) -> TokenVerificacion | None:
    return session.scalar(
        select(TokenVerificacion).where(
            TokenVerificacion.token_hash == tokens.hash_token(token),
            TokenVerificacion.proposito == proposito.value,
        )
    )


def _revocar_todas_las_sesiones(
    session: Session, usuario_id: uuid.UUID, ahora: datetime, excepto_familia: uuid.UUID | None
) -> None:
    q = update(SesionRefresh).where(
        SesionRefresh.usuario_id == usuario_id, SesionRefresh.revocado_en.is_(None)
    )
    if excepto_familia is not None:
        q = q.where(SesionRefresh.familia != excepto_familia)
    session.execute(q.values(revocado_en=ahora))


def _validar_nueva_password(password: str, confirmacion: str) -> None:
    if not cumple_politica(password) or password != confirmacion:
        raise AppError(422, "DATOS_INVALIDOS", mensajes.PASSWORD_NO_CUMPLE)


_ESTADOS_RECUPERABLES = (EstadoUsuario.ACTIVO.value, EstadoUsuario.PENDIENTE_VALIDACION.value)


# ---------------------------------------------------------------- CU-16 (agregado)
def solicitar_recuperacion(
    session: Session, *, email: str, ahora: datetime, mailer: Mailer, ip: str | None
) -> None:
    """Envía el enlace de recuperación. Hacia afuera responde siempre igual."""
    email_norm = normalizar_email(email)
    usuario = _buscar_por_email(session, email_norm) if email_norm else None
    if usuario is None or usuario.estado not in _ESTADOS_RECUPERABLES:
        return
    auditar(
        session,
        accion="RECUPERACION_SOLICITADA",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
    )
    _emitir_enlace(session, usuario, ahora, mailer, PropositoToken.RECUPERACION)


def restablecer_password(
    session: Session,
    *,
    token: str,
    password: str,
    password_confirmacion: str,
    ahora: datetime,
    ip: str | None,
) -> None:
    registro = _buscar_token(session, token, PropositoToken.RECUPERACION)
    if registro is None or registro.usado_en is not None:
        raise AppError(400, "ENLACE_INVALIDO", mensajes.RECUPERACION_INVALIDA)
    if registro.expira <= ahora:
        raise AppError(410, "ENLACE_VENCIDO", mensajes.RECUPERACION_VENCIDA)
    usuario = registro.usuario
    if usuario.estado not in _ESTADOS_RECUPERABLES:
        raise AppError(400, "ENLACE_INVALIDO", mensajes.RECUPERACION_INVALIDA)
    _validar_nueva_password(password, password_confirmacion)

    registro.usado_en = ahora
    usuario.password_hash = hash_password(password)
    # Abrir el enlace prueba que el correo es suyo: una cuenta pendiente queda activa.
    if usuario.estado == EstadoUsuario.PENDIENTE_VALIDACION.value:
        usuario.estado = EstadoUsuario.ACTIVO.value
    # El dueño recuperó el acceso: se levanta el bloqueo y se cierran las sesiones abiertas.
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    _revocar_todas_las_sesiones(session, usuario.id, ahora, excepto_familia=None)
    auditar(
        session,
        accion="PASSWORD_RESTABLECIDA",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
    )
    session.commit()


# ---------------------------------------------------------------- CU-17 / CU-18 (agregados)
def cambiar_password(
    session: Session,
    *,
    usuario: Usuario,
    actual: str,
    nueva: str,
    confirmacion: str,
    refresh_token: str | None,
    ahora: datetime,
    ip: str | None,
) -> None:
    """Cambia la contraseña y cierra las demás sesiones (se conserva la actual)."""
    if not verify_password(usuario.password_hash, actual):
        auditar(
            session,
            accion="PASSWORD_CAMBIO_FALLIDO",
            entidad=ENTIDAD,
            entidad_id=usuario.id,
            usuario_id=usuario.id,
            ahora=ahora,
            ip=ip,
        )
        session.commit()
        raise AppError(400, "PASSWORD_ACTUAL_INCORRECTA", mensajes.PASSWORD_ACTUAL_INCORRECTA)
    _validar_nueva_password(nueva, confirmacion)
    if verify_password(usuario.password_hash, nueva):
        raise AppError(422, "PASSWORD_IGUAL", mensajes.PASSWORD_IGUAL)

    familia_actual = None
    if refresh_token:
        sesion_actual = session.scalar(
            select(SesionRefresh).where(
                SesionRefresh.token_hash == tokens.hash_token(refresh_token),
                SesionRefresh.usuario_id == usuario.id,
            )
        )
        familia_actual = sesion_actual.familia if sesion_actual else None

    usuario.password_hash = hash_password(nueva)
    _revocar_todas_las_sesiones(session, usuario.id, ahora, excepto_familia=familia_actual)
    auditar(
        session,
        accion="PASSWORD_CAMBIADA",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
    )
    session.commit()


def actualizar_perfil(
    session: Session,
    *,
    usuario: Usuario,
    nombre: str | None,
    ahora: datetime,
    ip: str | None,
    alertas_correo: bool | None = None,
) -> Usuario:
    if nombre is None and alertas_correo is None:
        raise AppError(422, "DATOS_INVALIDOS", mensajes.PERFIL_DATOS_INVALIDOS)
    if nombre is not None:
        nombre = nombre.strip()
        if not nombre or len(nombre) > 100:
            raise AppError(422, "DATOS_INVALIDOS", mensajes.PERFIL_DATOS_INVALIDOS)
        usuario.nombre = nombre
    if alertas_correo is not None:
        usuario.alertas_correo = alertas_correo
    auditar(
        session,
        accion="PERFIL_MODIFICADO",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
    )
    session.commit()
    session.refresh(usuario)
    return usuario


# ---------------------------------------------------------------- CU-13 (reenviar código)
def reenviar_otp(
    session: Session, *, desafio_id: uuid.UUID, ahora: datetime, mailer: Mailer, ip: str | None
) -> None:
    """Genera y envía un código nuevo para el mismo desafío (hasta 3 veces)."""
    desafio = session.get(CodigoOtp, desafio_id)
    if desafio is None or desafio.usado_en is not None or desafio.proposito != PropositoOtp.LOGIN:
        raise AppError(401, "OTP_INVALIDO", mensajes.OTP_INVALIDO)
    usuario = desafio.usuario
    if _esta_bloqueado(usuario, ahora):
        raise _error_bloqueo(usuario, ahora)
    if desafio.reenvios >= MAX_REENVIOS_OTP:
        raise AppError(429, "LIMITE_REENVIOS", mensajes.OTP_LIMITE_REENVIOS)
    desafio.reenvios += 1
    auditar(
        session,
        accion="OTP_REENVIADO",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
        detalle={"reenvio": desafio.reenvios},
    )
    _enviar_otp(session, desafio, usuario, ahora, mailer)
