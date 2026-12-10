"""CU-15 — Eliminar Usuario (Fase 8, ADR-0018) y borrado de cuentas en general.

Doble confirmación: contraseña actual (con bloqueo propio de 15 minutos tras 5 errores) y
un código de 6 dígitos por correo que vence a los 10 minutos.

El borrado es físico (D8): las tablas del usuario se borran en cascada desde `usuario`.
La auditoría se conserva sin nada que identifique a la persona: se borran usuario_id,
entidad_id cuando apunta al usuario, y la IP. Todo pasa en una sola transacción (A5).
"""

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core import mensajes
from app.core.errors import AppError
from app.email import plantillas
from app.email.mailer import Mailer, MailerError
from app.models import Auditoria, BajaReciente, CodigoOtp, EstadoUsuario, Rol, Usuario
from app.models.auth import PropositoOtp
from app.security import tokens
from app.security.passwords import verify_password
from app.services.auditoria import auditar

log = logging.getLogger(__name__)

MAX_INTENTOS_PASSWORD = 5
DURACION_BLOQUEO = timedelta(minutes=15)
VIDA_CODIGO = timedelta(minutes=10)
MAX_INTENTOS_CODIGO = 5
MAX_REENVIOS = 3
ENTIDAD = "usuario"


# ---------------------------------------------------------------- borrado
def borrar_usuario(
    session: Session, usuario_id: uuid.UUID, *, ahora: datetime, motivo: str
) -> None:
    """Anonimiza la auditoría del usuario y lo borra con todos sus datos (sin commit).

    Lo usan la baja (CU-15) y la purga de cuentas que nunca se activaron.
    """
    session.execute(
        update(Auditoria)
        .where(or_(Auditoria.usuario_id == usuario_id, Auditoria.entidad_id == usuario_id))
        .values(usuario_id=None, entidad_id=None, ip=None)
    )
    # Fase 10: para volver a borrarla si se restaura un backup anterior (solo el id).
    session.merge(BajaReciente(id=usuario_id, fecha=ahora))
    # El registro de la baja ya nace anónimo: no guarda quién era.
    auditar(
        session, accion="BAJA_USUARIO", entidad=ENTIDAD, ahora=ahora, detalle={"motivo": motivo}
    )
    session.execute(delete(Usuario).where(Usuario.id == usuario_id))


# ---------------------------------------------------------------- utilidades
def _bloqueada(usuario: Usuario, ahora: datetime) -> bool:
    return usuario.baja_bloqueada_hasta is not None and usuario.baja_bloqueada_hasta > ahora


def _error_bloqueo(usuario: Usuario, ahora: datetime) -> AppError:
    restante = 1
    if usuario.baja_bloqueada_hasta is not None:
        restante = max(int((usuario.baja_bloqueada_hasta - ahora).total_seconds()), 1)
    return AppError(
        423, "BAJA_BLOQUEADA", mensajes.BAJA_BLOQUEADA, headers={"Retry-After": str(restante)}
    )


def _verificar_permitida(usuario: Usuario) -> None:
    if usuario.rol == Rol.DEMO.value:
        raise AppError(403, "SIN_PERMISO", mensajes.BAJA_NO_DISPONIBLE_DEMO)


def _enviar_codigo(
    session: Session, desafio: CodigoOtp, usuario: Usuario, ahora: datetime, mailer: Mailer
) -> None:
    """Genera un código nuevo en el mismo desafío y lo envía (A6 si el correo falla)."""
    codigo = tokens.nuevo_codigo_otp()
    desafio.codigo_hash = tokens.hash_otp(codigo, desafio.id)
    desafio.creado = ahora
    desafio.expira = ahora + VIDA_CODIGO
    desafio.intentos = 0
    session.commit()
    asunto, texto = plantillas.codigo_baja(usuario.nombre, codigo)
    try:
        mailer.enviar(usuario.email, asunto, texto)
    except MailerError as e:
        raise AppError(
            503, "ERROR_CORREO", mensajes.BAJA_ERROR_CORREO, desafio_id=str(desafio.id)
        ) from e


def _desafio_del_usuario(session: Session, usuario: Usuario, desafio_id: uuid.UUID) -> CodigoOtp:
    desafio = session.scalar(
        select(CodigoOtp).where(
            CodigoOtp.id == desafio_id,
            CodigoOtp.usuario_id == usuario.id,
            CodigoOtp.proposito == PropositoOtp.BAJA.value,
            CodigoOtp.usado_en.is_(None),
        )
    )
    if desafio is None:
        raise AppError(400, "CODIGO_INVALIDO", mensajes.BAJA_CODIGO_INVALIDO)
    return desafio


# ---------------------------------------------------------------- pasos 5 a 7
def solicitar(
    session: Session,
    *,
    usuario: Usuario,
    password: str,
    ahora: datetime,
    mailer: Mailer,
    ip: str | None,
) -> uuid.UUID:
    """Valida la contraseña actual y envía el código de confirmación. Devuelve el desafío."""
    _verificar_permitida(usuario)
    if _bloqueada(usuario, ahora):
        raise _error_bloqueo(usuario, ahora)
    if usuario.baja_bloqueada_hasta is not None:  # bloqueo vencido
        usuario.baja_bloqueada_hasta = None
        usuario.baja_intentos = 0

    # Paso 6 / A2
    if not verify_password(usuario.password_hash, password):
        usuario.baja_intentos += 1
        auditar(
            session,
            accion="BAJA_PASSWORD_FALLIDA",
            entidad=ENTIDAD,
            entidad_id=usuario.id,
            usuario_id=usuario.id,
            ahora=ahora,
            ip=ip,
            detalle={"intentos": usuario.baja_intentos},
        )
        if usuario.baja_intentos >= MAX_INTENTOS_PASSWORD:
            usuario.baja_bloqueada_hasta = ahora + DURACION_BLOQUEO
            auditar(
                session,
                accion="BLOQUEO",
                entidad=ENTIDAD,
                entidad_id=usuario.id,
                usuario_id=usuario.id,
                ahora=ahora,
                ip=ip,
                detalle={"motivo": "baja"},
            )
            session.commit()
            raise _error_bloqueo(usuario, ahora)
        session.commit()
        raise AppError(400, "PASSWORD_INCORRECTA", mensajes.BAJA_PASSWORD_INCORRECTA)

    usuario.baja_intentos = 0
    # Paso 7: un solo desafío de baja vigente por usuario.
    session.execute(
        update(CodigoOtp)
        .where(
            CodigoOtp.usuario_id == usuario.id,
            CodigoOtp.proposito == PropositoOtp.BAJA.value,
            CodigoOtp.usado_en.is_(None),
        )
        .values(usado_en=ahora)
    )
    desafio = CodigoOtp(
        id=uuid.uuid4(),
        usuario_id=usuario.id,
        proposito=PropositoOtp.BAJA.value,
        codigo_hash="",
        creado=ahora,
        expira=ahora,
    )
    session.add(desafio)
    auditar(
        session,
        accion="BAJA_SOLICITADA",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
    )
    session.flush()
    _enviar_codigo(session, desafio, usuario, ahora, mailer)
    return desafio.id


def reenviar(
    session: Session,
    *,
    usuario: Usuario,
    desafio_id: uuid.UUID,
    ahora: datetime,
    mailer: Mailer,
    ip: str | None,
) -> None:
    """A3 / A6: el usuario pide un código nuevo (hasta 3 veces por desafío)."""
    _verificar_permitida(usuario)
    desafio = _desafio_del_usuario(session, usuario, desafio_id)
    if desafio.reenvios >= MAX_REENVIOS:
        raise AppError(429, "LIMITE_REENVIOS", mensajes.BAJA_LIMITE_REENVIOS)
    desafio.reenvios += 1
    auditar(
        session,
        accion="BAJA_CODIGO_REENVIADO",
        entidad=ENTIDAD,
        entidad_id=usuario.id,
        usuario_id=usuario.id,
        ahora=ahora,
        ip=ip,
        detalle={"reenvio": desafio.reenvios},
    )
    _enviar_codigo(session, desafio, usuario, ahora, mailer)


# ---------------------------------------------------------------- pasos 8 a 12
def confirmar(
    session: Session,
    *,
    usuario: Usuario,
    desafio_id: uuid.UUID,
    codigo: str,
    ahora: datetime,
    mailer: Mailer,
    ip: str | None,
) -> None:
    """Valida el código y borra la cuenta. Después envía el correo de despedida."""
    _verificar_permitida(usuario)
    desafio = _desafio_del_usuario(session, usuario, desafio_id)

    # A4: código vencido → se genera y envía otro en el mismo desafío.
    if desafio.expira <= ahora:
        if desafio.reenvios >= MAX_REENVIOS:
            desafio.usado_en = ahora
            session.commit()
            raise AppError(429, "LIMITE_REENVIOS", mensajes.BAJA_LIMITE_REENVIOS)
        desafio.reenvios += 1
        _enviar_codigo(session, desafio, usuario, ahora, mailer)
        raise AppError(
            410, "CODIGO_EXPIRADO", mensajes.BAJA_CODIGO_EXPIRADO, desafio_id=str(desafio.id)
        )

    # A3: código inválido. A los 5 intentos el desafío deja de servir.
    if not (codigo.isdigit() and tokens.otp_coincide(codigo, desafio.id, desafio.codigo_hash)):
        desafio.intentos += 1
        if desafio.intentos >= MAX_INTENTOS_CODIGO:
            desafio.usado_en = ahora
        auditar(
            session,
            accion="BAJA_CODIGO_FALLIDO",
            entidad=ENTIDAD,
            entidad_id=usuario.id,
            usuario_id=usuario.id,
            ahora=ahora,
            ip=ip,
            detalle={"intentos": desafio.intentos},
        )
        session.commit()
        raise AppError(400, "CODIGO_INVALIDO", mensajes.BAJA_CODIGO_INVALIDO)

    # Paso 10 (A5: todo o nada). Pasos 11 y 12: las sesiones se borran con el usuario.
    nombre, email = usuario.nombre, usuario.email
    try:
        borrar_usuario(session, usuario.id, ahora=ahora, motivo="usuario")
        session.commit()
    except SQLAlchemyError as e:
        session.rollback()
        log.exception("baja de cuenta: falló el borrado")
        raise AppError(500, "ERROR_BAJA", mensajes.BAJA_ERROR) from e
    session.expunge_all()

    asunto, texto = plantillas.baja_confirmada(nombre)
    try:
        mailer.enviar(email, asunto, texto)
    except MailerError:
        # La baja ya está hecha y es irreversible: el correo es solo una confirmación.
        log.warning("baja de cuenta: no salió el correo de confirmación")


# ---------------------------------------------------------------- purga
DIAS_PURGA_PENDIENTES = 7
# Más que la retención de los backups (14 días), con margen.
DIAS_BAJA_RECIENTE = 30


def purgar_pendientes(session: Session, ahora: datetime) -> int:
    """Borra las cuentas que nunca se activaron (el enlace vence a las 24 h)."""
    limite = ahora - timedelta(days=DIAS_PURGA_PENDIENTES)
    ids = list(
        session.scalars(
            select(Usuario.id).where(
                Usuario.estado == EstadoUsuario.PENDIENTE_VALIDACION.value,
                Usuario.fecha_registro < limite,
            )
        )
    )
    for uid in ids:
        borrar_usuario(session, uid, ahora=ahora, motivo="sin_activar")
    session.execute(
        delete(BajaReciente).where(BajaReciente.fecha < ahora - timedelta(days=DIAS_BAJA_RECIENTE))
    )
    session.commit()
    return len(ids)


def aplicar_bajas(session: Session, ids: list[uuid.UUID], ahora: datetime) -> int:
    """Después de restaurar un backup: vuelve a borrar las cuentas que ya se habían eliminado."""
    existentes = list(session.scalars(select(Usuario.id).where(Usuario.id.in_(ids))))
    for uid in existentes:
        borrar_usuario(session, uid, ahora=ahora, motivo="restauracion")
    session.commit()
    return len(existentes)
