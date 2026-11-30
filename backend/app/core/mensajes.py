"""Mensajes para el usuario. Los marcados con el CU salen textuales del TP."""

# CU-12 — Generar Nuevo Usuario
REGISTRO_OK = (
    "Te enviamos un correo de confirmación. Abrí el enlace para activar tu cuenta "
    "(vence en 24 horas)."
)
REGISTRO_DATOS_INVALIDOS = (  # CU-12 A1
    "Los datos ingresados no son válidos. Verifique el formato del correo y los "
    "requisitos de la contraseña."
)
REGISTRO_EMAIL_EXISTENTE = (  # CU-12 A2
    "El correo electrónico ingresado ya se encuentra registrado. Por favor utilice otro "
    "correo o inicie sesión."
)
REGISTRO_ERROR_CORREO = (  # CU-12 A3
    "No fue posible enviar el correo de confirmación. Por favor verifique su dirección de "
    "correo o solicite el reenvío."
)
ACTIVACION_OK = (  # CU-12 paso 11
    "Su cuenta ha sido activada exitosamente. Ya puede iniciar sesión."
)
ACTIVACION_INVALIDA = "El enlace de activación no es válido o ya fue utilizado."
ACTIVACION_VENCIDA = "El enlace de activación venció. Solicitá un nuevo correo de confirmación."
REENVIO_OK = (
    "Si el correo corresponde a una cuenta pendiente de activación, te enviamos un nuevo enlace."
)

# CU-13 — Login de Usuario
LOGIN_CREDENCIALES_INVALIDAS = (  # CU-13 A1
    "Usuario o contraseña incorrectos. Verifique sus datos."
)
LOGIN_BLOQUEADO = (  # CU-13 A1, tras 5 intentos
    "Su cuenta ha sido bloqueada temporalmente por exceso de intentos fallidos. Intente "
    "nuevamente en 15 minutos."
)
LOGIN_CUENTA_NO_ACTIVADA = (  # CU-13 Problemas/Comentarios
    "La cuenta no ha sido activada aún. Revisá tu correo o solicitá un nuevo enlace de activación."
)
LOGIN_CUENTA_NO_HABILITADA = "La cuenta no está habilitada para iniciar sesión."
LOGIN_CODIGO_ENVIADO = "Te enviamos un código de 6 dígitos a tu correo (vence en 10 minutos)."
LOGIN_ERROR_CORREO = "No fue posible enviar el código de verificación. Intente nuevamente."
OTP_INVALIDO = (  # CU-13 A2
    "El código ingresado no es válido. Verifique e intente de nuevo."
)
OTP_EXPIRADO = (  # CU-13 A3
    "El código ha expirado. Se generará un nuevo código."
)
LOGIN_OK = "Sesión iniciada exitosamente. Bienvenido."  # CU-13 paso 11

# Sesión
NO_AUTENTICADO = "Tenés que iniciar sesión."
SESION_INVALIDA = "La sesión no es válida o expiró. Iniciá sesión nuevamente."
SIN_PERMISO = "No tenés permiso para realizar esta acción."

# Genéricos
DATOS_INVALIDOS = "Los datos enviados no son válidos."
DEMASIADAS_SOLICITUDES = "Demasiadas solicitudes. Esperá un momento e intentá de nuevo."
