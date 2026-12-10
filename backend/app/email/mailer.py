"""Envío de correo por SMTP. En dev va a mailpit; en tests se reemplaza por un falso."""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Protocol

from app.config import get_settings

log = logging.getLogger(__name__)


class MailerError(Exception):
    pass


class Mailer(Protocol):
    def enviar(self, destinatario: str, asunto: str, texto: str) -> None: ...


class SmtpMailer:
    def enviar(self, destinatario: str, asunto: str, texto: str) -> None:
        s = get_settings()
        msg = EmailMessage()
        msg["From"] = s.smtp_from
        msg["To"] = destinatario
        msg["Subject"] = asunto
        msg.set_content(texto)
        try:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=s.smtp_timeout) as smtp:
                if s.smtp_starttls:
                    # El contexto verifica el certificado del servidor (por defecto no se verifica).
                    smtp.starttls(context=ssl.create_default_context())
                if s.smtp_user:
                    smtp.login(s.smtp_user, s.smtp_password.get_secret_value())
                smtp.send_message(msg)
        except (OSError, smtplib.SMTPException) as e:
            # No se loguea el destinatario (dato personal).
            log.warning("no se pudo enviar el correo: %s", type(e).__name__)
            raise MailerError(str(e)) from e


_mailer = SmtpMailer()


def get_mailer() -> Mailer:
    """Dependencia de FastAPI."""
    return _mailer
