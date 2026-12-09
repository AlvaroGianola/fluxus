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

# CU-01 / CU-02 / CU-03 — Registrar movimientos
MOVIMIENTO_DATOS_INVALIDOS = (  # CU-01 curso alternativo
    "Existen datos inválidos o incompletos. Verifique la información ingresada"
)
MONTO_INVALIDO = (  # CU-02 A1 / CU-03 A1
    "El monto ingresado no es válido. Debe ser un valor numérico mayor a cero."
)
INGRESO_CUENTA_NO_DISPONIBLE = (  # CU-02 A2
    "La cuenta seleccionada no está disponible. Por favor seleccione otra cuenta."
)
GASTO_ORIGEN_NO_DISPONIBLE = (  # CU-03 A3
    "El origen seleccionado no está disponible. Por favor seleccione otro origen."
)
INGRESO_OK = "El ingreso fue registrado exitosamente."  # CU-02
GASTO_OK = "El gasto fue registrado exitosamente."  # CU-03
AJUSTE_OK = "El ajuste fue registrado exitosamente."
ADVERTENCIA_SALDO_INSUFICIENTE = (  # CU-03 A2
    "Advertencia: esta operación dejará su cuenta con saldo insuficiente."
)
RETROACTIVO_SIN_CONFIRMAR = (
    "La fecha es anterior a hoy. Confirmá que querés registrar un movimiento retroactivo."
)
FECHA_FUTURA = "La fecha del movimiento no puede ser futura."

# CU-04 — Actualizar balance
BALANCE_ERROR = (  # CU-04 A1
    "No fue posible actualizar el balance. Se registró el incidente para revisión."
)

# CU-10 / CU-11 — Consultas
BALANCE_CONSULTA_ERROR = (  # CU-10 A1
    "No fue posible obtener la información de balance en este momento. Por favor intente "
    "nuevamente."
)
HISTORICO_SIN_RESULTADOS = (  # CU-11 A1
    "No se encontraron movimientos que coincidan con los criterios de búsqueda seleccionados."
)

# CU-14 — Modificar movimiento
MODIFICAR_DATOS_INVALIDOS = (  # CU-14 A1
    "Los datos ingresados no son válidos. Verifique el monto y los campos requeridos."
)
MOVIMIENTO_NO_ENCONTRADO = (  # CU-14 A2
    "El movimiento seleccionado no existe o no está disponible."
)
MODIFICAR_ERROR_PERSISTENCIA = (  # CU-14 A3
    "No fue posible guardar los cambios. No se aplicaron modificaciones parciales. Por favor "
    "intente nuevamente."
)
MODIFICAR_SIN_CAMBIOS = (  # CU-14 A4
    "No se detectaron modificaciones respecto al estado original del movimiento."
)
MODIFICAR_OK = "El movimiento fue actualizado exitosamente."  # CU-14
ELIMINAR_OK = "El movimiento fue eliminado y el balance se recalculó."

# Cuentas (gestión agregada; el TP no tiene CU propio)
CUENTA_CREADA = "La cuenta fue creada exitosamente."
CUENTA_ACTUALIZADA = "La cuenta fue actualizada."
CUENTA_ELIMINADA = "La cuenta fue eliminada."
CUENTA_ARCHIVADA = "La cuenta fue archivada. Sus movimientos se conservan en el histórico."
CUENTA_NO_ENCONTRADA = "La cuenta seleccionada no existe o no está disponible."
CUENTA_CON_SALDO = (
    "La cuenta tiene saldo distinto de cero. Registrá un ajuste para dejarla en cero antes "
    "de archivarla."
)
CUENTA_DATOS_INVALIDOS = "Los datos de la cuenta no son válidos. Verifique alias, tipo y moneda."

# CU-16 (agregado) — Recuperar contraseña
RECUPERACION_SOLICITADA = (
    "Si el correo está registrado, te enviamos un enlace para restablecer tu contraseña "
    "(vence en 30 minutos)."
)
RECUPERACION_INVALIDA = "El enlace para restablecer la contraseña no es válido o ya fue utilizado."
RECUPERACION_VENCIDA = "El enlace para restablecer la contraseña venció. Solicitá uno nuevo."
RECUPERACION_OK = "Tu contraseña fue actualizada. Ya podés iniciar sesión."
PASSWORD_NO_CUMPLE = (
    "La contraseña debe tener al menos 8 caracteres, con mayúsculas, minúsculas y al menos un "
    "número, y coincidir con la confirmación."
)

# CU-17 (agregado) — Cambiar contraseña
PASSWORD_ACTUAL_INCORRECTA = "La contraseña actual es incorrecta."
PASSWORD_IGUAL = "La nueva contraseña debe ser distinta de la actual."
PASSWORD_CAMBIADA = "Tu contraseña fue actualizada. Cerramos las demás sesiones abiertas."

# CU-18 (agregado) — Actualizar perfil
PERFIL_ACTUALIZADO = "Tus datos fueron actualizados."
PERFIL_DATOS_INVALIDOS = "El nombre no puede estar vacío ni superar los 100 caracteres."

# CU-13 — Reenviar código
OTP_REENVIADO = "Te enviamos un nuevo código (vence en 10 minutos)."
OTP_LIMITE_REENVIOS = (
    "Alcanzaste el límite de reenvíos para este inicio de sesión. Volvé a ingresar tus datos."
)

# CU-19 (agregado) — Importar movimientos
IMPORTAR_ARCHIVO_VACIO = "El archivo está vacío o no tiene filas de datos debajo del encabezado."
IMPORTAR_ARCHIVO_GRANDE = "El archivo supera el tamaño máximo de 2 MB."
IMPORTAR_DEMASIADAS_FILAS = "El archivo tiene más de 5.000 filas. Dividilo en partes más chicas."
IMPORTAR_FORMATO_NO_SOPORTADO = (
    "Formato no soportado. Subí un archivo .csv o .xlsx (los .xls viejos se pueden guardar "
    "como .xlsx desde Excel)."
)
IMPORTAR_ARCHIVO_ILEGIBLE = "No pudimos leer el archivo. Verificá que sea un CSV o un Excel válido."
IMPORTAR_COLUMNAS_FALTANTES = (
    "No encontramos las columnas obligatorias: Fecha y Monto (o Débito/Crédito). Descargá la "
    "plantilla de ejemplo."
)
IMPORTAR_FALTA_CUENTA = "Elegí la cuenta de destino o agregá una columna «Cuenta» al archivo."
IMPORTAR_SIN_FILAS = "No elegiste ninguna fila para importar."
IMPORTAR_FILA_INEXISTENTE = "La fila {} no está en el archivo."
IMPORTAR_FILA_CON_ERRORES = "La fila {} tiene errores: {}"
IMPORTAR_NADA = "No se importó ningún movimiento."
IMPORTAR_OK = "Se importaron {} movimientos. Los saldos ya están actualizados."
IMPORTAR_LOTE_NO_ENCONTRADO = "La importación no existe o ya fue deshecha."
IMPORTAR_DESHECHA = (
    "Se deshizo la importación: se eliminaron {} movimientos y se recalcularon los saldos."
)

# CU-05 — Categorizar gasto (reglas y recategorización)
REGLA_DATOS_INVALIDOS = (
    "La regla no es válida. Indicá un nombre, al menos una palabra a buscar (hasta 20) y una "
    "categoría; si usás montos, el mínimo no puede superar al máximo."
)
REGLA_NO_ENCONTRADA = "La regla no existe o no está disponible."
REGLA_CREADA = "La regla fue creada. Se aplica a los próximos gastos."
REGLA_ACTUALIZADA = "La regla fue actualizada."
REGLA_ELIMINADA = "La regla fue eliminada."
RECATEGORIZADOS = "Se recategorizaron {} gastos. Las categorías elegidas a mano no se modificaron."

# CU-09 — Proyectar gastos / CU-08 — Consultar salud financiera
PROYECCION_PARCIAL = (  # CU-09 A1
    "Proyección parcial: hay menos de 3 meses de historial, así que la precisión es baja. "
    "Mejora a medida que registres movimientos."
)
SALUD_SIN_DATOS = (  # CU-08 A1
    "No hay información financiera suficiente para mostrar. Registra movimientos para "
    "visualizar su salud financiera."
)
PROYECCION_AVISO = "Las proyecciones son estimaciones y no constituyen asesoramiento financiero."
PRECISION_SIN_DATOS = (
    "Todavía no hay meses cerrados suficientes para medir la precisión de la proyección."
)

# CU-06 — Avisar quiebre de caja (textos del TP)
ALERTA_QUIEBRE = (  # curso normal
    "Alerta financiera: su saldo proyectado es insuficiente. Revise sus movimientos."
)
ALERTA_TENDENCIA = (  # A1 — riesgo moderado
    "Advertencia: su saldo está disminuyendo. Se recomienda revisar sus gastos próximos."
)
ALERTA_CRITICA = (  # A2 — riesgo crítico
    "Alerta crítica: su saldo es negativo o ha alcanzado cero. Se requiere acción inmediata."
)
ALERTA_DEFICIT = (  # A2 — déficits recurrentes
    "Alerta crítica: su balance disminuyó {} meses consecutivos. Se requiere acción inmediata."
)
ALERTA_NO_ENCONTRADA = "La alerta no existe o no está disponible."
NOTIFICACION_NO_ENCONTRADA = "La notificación no existe o no está disponible."
ALERTAS_LEIDAS = "Se marcaron {} alertas como leídas."
NOTIFICACIONES_LEIDAS = "Se marcaron {} notificaciones como leídas."

# --- CU-07 simulador what-if (Fase 6) ---
SIMULACION_DATOS_INVALIDOS = (  # CU-07 A1
    "Los datos ingresados no son válidos. Verifique el monto y la fecha estimada."
)
SIMULACION_ERROR = (  # CU-07 A2
    "No fue posible procesar la simulación en este momento. Por favor intente nuevamente."
)
SIMULACION_SIN_CUENTAS = (
    "Para simular en {} necesitás al menos una cuenta activa en esa moneda "
    "(que no sea una tarjeta de crédito)."
)
SIMULACION_PARCIAL = (  # CU-07: sin historial suficiente, se basa en el saldo actual
    "Hay poco historial: la simulación se basa sobre todo en tu saldo actual, "
    "así que es aproximada."
)
SIMULACION_AVISO = "La simulación no registra movimientos reales ni modifica tus saldos."
ESCENARIO_NO_ENCONTRADO = "El escenario no existe o no está disponible."
ESCENARIO_RECURRENTE_INEXISTENTE = (
    "El compromiso recurrente elegido no se detecta en tu historial. Elegí otro."
)
ESCENARIO_ELIMINADO = "El escenario fue eliminado."
COMPARACION_MONEDAS = "Solo se pueden comparar escenarios de la misma moneda."
COMPARACION_VACIA = "Todavía no tenés escenarios para comparar. Simulá un gasto para empezar."
COMPARACION_RECOMENDADO = (  # H0015
    "Te recomendamos «{}»: es el escenario con mayor saldo mínimo proyectado ($ {})."
)

# CU-15 — Eliminar Usuario
BAJA_AVISO = (  # CU-15 paso 3
    "Esta acción eliminará permanentemente su cuenta y todos sus datos financieros. Esta "
    "operación es irreversible. ¿Desea continuar?"
)
BAJA_CODIGO_ENVIADO = (  # CU-15 paso 7
    "Te enviamos un código de confirmación de 6 dígitos a tu correo (vence en 10 minutos)."
)
BAJA_PASSWORD_INCORRECTA = (  # CU-15 A2
    "La contraseña ingresada es incorrecta. Por favor verifique e intente nuevamente."
)
BAJA_BLOQUEADA = (  # CU-15 A2, tras varios intentos
    "El proceso de eliminación fue bloqueado por exceso de intentos fallidos. Intente "
    "nuevamente en 15 minutos."
)
BAJA_CODIGO_INVALIDO = (  # CU-15 A3
    "El código ingresado no es válido. Por favor verifique e intente nuevamente o solicite "
    "un nuevo código."
)
BAJA_CODIGO_EXPIRADO = (  # CU-15 A4
    "El código ha expirado. Se enviará un nuevo código a su correo electrónico."
)
BAJA_ERROR = (  # CU-15 A5
    "No fue posible completar la eliminación de la cuenta. No se aplicaron cambios "
    "parciales. Por favor intente nuevamente más tarde."
)
BAJA_ERROR_CORREO = (  # CU-15 A6
    "No fue posible enviar el código de confirmación. Por favor verifique su correo o "
    "solicite el reenvío."
)
BAJA_OK = (  # CU-15 paso 12
    "Su cuenta ha sido eliminada exitosamente. Lamentamos que se vaya."
)
BAJA_CODIGO_REENVIADO = "Te enviamos un nuevo código de confirmación."
BAJA_LIMITE_REENVIOS = "Alcanzaste el límite de reenvíos. Iniciá la eliminación nuevamente."
BAJA_NO_DISPONIBLE_DEMO = "La cuenta de demostración no se puede eliminar."

# Privacidad (Fase 8, agregado)
TERMINOS_NO_ACEPTADOS = (
    "Para crear la cuenta tenés que aceptar los términos y condiciones y la política de privacidad."
)
TERMINOS_VERSION_INVALIDA = "La versión de los términos no es la vigente. Recargá la página."
TERMINOS_ACEPTADOS = "Gracias. Registramos que aceptaste los términos vigentes."

# Operación multiusuario (Fase 9, agregado)
CUOTA_EXCEDIDA = (
    "Alcanzaste el límite de {limite} {nombre} por usuario. Para agregar más, primero "
    "tenés que eliminar parte de lo que ya cargaste."
)
REGISTRO_CERRADO = "El registro de nuevas cuentas está cerrado por el momento."
ADMIN_USUARIO_NO_ENCONTRADO = "El usuario no existe."
ADMIN_NO_SUSPENDIBLE = "No podés suspender tu propia cuenta ni la de otro administrador."
ADMIN_ESTADO_INVALIDO = "El usuario no está en un estado que permita esta acción."
ADMIN_SUSPENDIDO = "El usuario fue suspendido y se cerraron sus sesiones."
ADMIN_REACTIVADO = "El usuario fue reactivado."
