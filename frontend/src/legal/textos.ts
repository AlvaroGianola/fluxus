// Términos y condiciones y política de privacidad (Fase 8, ADR-0018).
//
// TEXTO BASE: lo redactó el equipo de desarrollo y lo tiene que revisar el responsable del
// sitio antes de publicarlo. No es asesoramiento legal.
//
// Al cambiar cualquier texto, subir TERMINOS_VERSION acá Y en backend/app/core/legal.py
// (tienen que coincidir): los usuarios con una versión anterior la aceptan de nuevo al entrar.

export const TERMINOS_VERSION = '2026-12-10'

/** Contacto del responsable de los datos. Completar antes de publicar el sitio. */
export const CONTACTO_PRIVACIDAD = 'el correo de contacto publicado por el responsable del sitio'

export interface Seccion {
  titulo: string
  parrafos: string[]
}

export const TERMINOS: Seccion[] = [
  {
    titulo: '1. Qué es Fluxus',
    parrafos: [
      'Fluxus es una aplicación web gratuita y sin fines comerciales para registrar movimientos de dinero, categorizarlos, proyectar el saldo y simular gastos futuros.',
      'Al crear una cuenta aceptás estos términos y la política de privacidad. Si no estás de acuerdo, no uses el servicio.',
    ],
  },
  {
    titulo: '2. No es asesoramiento financiero',
    parrafos: [
      'Las proyecciones, alertas, simulaciones y recomendaciones son estimaciones automáticas basadas en los datos que cargás. No constituyen asesoramiento financiero, contable ni impositivo, y pueden equivocarse.',
      'Las decisiones que tomes con esa información son tuyas.',
    ],
  },
  {
    titulo: '3. Tu cuenta',
    parrafos: [
      'Tenés que dar un correo propio y válido, y mantener tu contraseña en secreto. Sos responsable de lo que se haga con tu cuenta.',
      'Fluxus no se conecta con tu banco ni guarda datos de tarjetas: los movimientos los cargás vos, a mano o con un archivo.',
      'Podés eliminar tu cuenta cuando quieras desde Configuración. La eliminación es definitiva.',
    ],
  },
  {
    titulo: '4. Uso aceptable',
    parrafos: [
      'No está permitido usar el servicio para actividades ilegales, intentar acceder a cuentas o datos ajenos, sobrecargar el sistema ni automatizar registros masivos.',
      'Ante un uso abusivo, el responsable puede suspender la cuenta.',
    ],
  },
  {
    titulo: '5. Disponibilidad',
    parrafos: [
      'El servicio se ofrece "tal cual", sin garantía de disponibilidad continua. Puede tener interrupciones, cambios o dejar de ofrecerse. Te recomendamos exportar tus datos de vez en cuando desde Configuración.',
    ],
  },
  {
    titulo: '6. Cambios en estos términos',
    parrafos: [
      'Si los términos cambian, te lo vamos a pedir aceptar de nuevo al entrar. Si no los aceptás, podés exportar tus datos y eliminar tu cuenta.',
    ],
  },
]

export const PRIVACIDAD: Seccion[] = [
  {
    titulo: '1. Responsable',
    parrafos: [
      `El responsable de los datos es quien opera este sitio. Para consultas sobre tus datos escribí a ${CONTACTO_PRIVACIDAD}.`,
      'Esta política se rige por la Ley 25.326 de Protección de los Datos Personales de la República Argentina.',
    ],
  },
  {
    titulo: '2. Qué datos guardamos',
    parrafos: [
      'Datos de la cuenta: nombre, correo electrónico y tu contraseña guardada solo como hash (nunca en texto plano).',
      'Datos financieros que cargás: cuentas, movimientos, categorías, reglas, escenarios simulados, proyecciones y alertas calculadas a partir de ellos.',
      'Registros de seguridad: inicios de sesión, cambios en la cuenta y la dirección IP desde la que se hicieron, para detectar accesos indebidos.',
      'No guardamos datos de tarjetas ni credenciales bancarias.',
    ],
  },
  {
    titulo: '3. Para qué los usamos',
    parrafos: [
      'Solo para darte el servicio: mostrarte tus saldos, categorizar tus gastos, proyectar tu saldo, enviarte los códigos de acceso y las alertas que elegiste recibir.',
      'No vendemos ni compartimos tus datos con terceros, no los usamos para publicidad y no se usan para entrenar los modelos que comparten todos los usuarios (esos se entrenan con datos sintéticos).',
    ],
  },
  {
    titulo: '4. Dónde y cómo se guardan',
    parrafos: [
      'En un servidor administrado por el responsable, con la base de datos sin acceso desde internet, conexiones cifradas (HTTPS) y copias de seguridad cifradas.',
      'Los correos se envían a través de un proveedor de correo electrónico.',
    ],
  },
  {
    titulo: '5. Cuánto tiempo',
    parrafos: [
      'Mientras tengas la cuenta. Las cuentas que nunca se activan se borran a los 7 días.',
      'Al eliminar tu cuenta se borran todos tus datos de forma definitiva. Los registros de seguridad se conservan sin nada que te identifique.',
      'Las copias de seguridad cifradas se conservan 14 días: durante ese plazo pueden contener datos de una cuenta ya eliminada. Si hubiera que restaurar una copia, esas cuentas se vuelven a eliminar.',
    ],
  },
  {
    titulo: '6. Tus derechos',
    parrafos: [
      'Acceso: podés descargar todos tus datos en Configuración > Privacidad.',
      'Rectificación: podés editar tu perfil y tus movimientos en cualquier momento.',
      'Supresión: podés eliminar tu cuenta en Configuración > Privacidad.',
      'La Agencia de Acceso a la Información Pública, órgano de control de la Ley 25.326, atiende las denuncias por incumplimientos de las normas sobre protección de datos personales.',
    ],
  },
]
