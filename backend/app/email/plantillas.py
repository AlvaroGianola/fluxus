"""Textos de los correos."""


def activacion(nombre: str, enlace: str) -> tuple[str, str]:
    asunto = "Fluxus: activá tu cuenta"
    texto = (
        f"Hola {nombre}:\n\n"
        "Gracias por registrarte en Fluxus. Para activar tu cuenta abrí este enlace:\n\n"
        f"{enlace}\n\n"
        "El enlace vence en 24 horas. Si no fuiste vos, ignorá este correo.\n"
    )
    return asunto, texto


def codigo_otp(nombre: str, codigo: str) -> tuple[str, str]:
    asunto = "Fluxus: tu código de verificación"
    texto = (
        f"Hola {nombre}:\n\n"
        f"Tu código para iniciar sesión es: {codigo}\n\n"
        "Vence en 10 minutos. Si no intentaste iniciar sesión, cambiá tu contraseña.\n"
    )
    return asunto, texto


def recuperacion(nombre: str, enlace: str) -> tuple[str, str]:
    asunto = "Fluxus: restablecé tu contraseña"
    texto = (
        f"Hola {nombre}:\n\n"
        "Recibimos un pedido para restablecer tu contraseña. Abrí este enlace para elegir "
        "una nueva:\n\n"
        f"{enlace}\n\n"
        "El enlace vence en 30 minutos y sirve una sola vez. Si no lo pediste, ignorá este "
        "correo: tu contraseña actual sigue funcionando.\n"
    )
    return asunto, texto


def alerta(nombre: str, titulo: str, mensaje: str, enlace: str) -> tuple[str, str]:
    asunto = f"Fluxus: {titulo}"
    texto = (
        f"Hola {nombre}:\n\n"
        f"{mensaje}\n\n"
        f"Mirá el detalle en el centro de alertas: {enlace}\n\n"
        "Las proyecciones son estimaciones y no constituyen asesoramiento financiero. "
        "Podés dejar de recibir estos correos desde Configuración > Seguridad.\n"
    )
    return asunto, texto
