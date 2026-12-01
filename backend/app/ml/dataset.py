"""Dataset SINTÉTICO etiquetado de descripciones de gastos (H0007).

Determinista (semilla fija). Imita descripciones de extractos y cargas manuales en
Argentina: marcas conocidas, comercios genéricos ("Farmacia San Martín"), prefijos
bancarios ("COMPRA TARJ 1234", "MERPAGO*", "DEB AUT"), mayúsculas, números y errores de
tipeo. Ver ml/README.md (hoja de datos) para alcance y limitaciones.

Se generan tres conjuntos:
- entrenamiento;
- prueba_vistos: misma distribución que el entrenamiento (comercios ya vistos);
- prueba_no_vistos: comercios genéricos armados con NOMBRES PROPIOS QUE EL MODELO NUNCA
  VIO. Mide si generaliza a comercios nuevos; es la métrica de aceptación (H0008).
- prueba_marcas_no_vistas: MARCAS que el modelo nunca vio y que no dicen su rubro
  (p. ej. una cadena nueva). Es informativo: muestra el límite del modelo, que en la app se
  cubre con las reglas del usuario y el historial de correcciones.
"""

import hashlib
import random
from dataclasses import dataclass

CATEGORIAS = (
    "Alimentación",
    "Transporte",
    "Servicios",
    "Entretenimiento",
    "Impuestos",
    "Salud",
    "Otros",
)

# Vocabulario del dominio (rubros) y marcas por categoría.
RUBROS: dict[str, list[str]] = {
    "Alimentación": [
        "supermercado", "super", "almacen", "verduleria", "carniceria", "panaderia",
        "fiambreria", "dietetica", "autoservicio", "mercado", "kiosco", "restaurante",
        "resto", "parrilla", "pizzeria", "cafe", "cafeteria", "heladeria", "rotiseria",
        "comidas", "hamburgueseria", "sushi", "polleria", "pastas", "vinoteca", "bar",
    ],
    "Transporte": [
        "nafta", "combustible", "estacion de servicio", "peaje", "estacionamiento",
        "cochera", "taxi", "remis", "colectivo", "subte", "tren", "autopista", "gnc",
        "lavadero de autos", "gomeria", "taller mecanico", "pasajes", "micros", "viaje",
        "carga sube", "garage",
    ],
    "Servicios": [
        "luz", "gas", "agua", "internet", "telefono", "celular", "cable", "abono",
        "expensas", "alquiler", "seguro", "suscripcion", "streaming", "hosting",
        "factura", "recarga", "mantenimiento", "limpieza", "lavanderia", "servicio tecnico",
    ],
    "Entretenimiento": [
        "cine", "teatro", "recital", "show", "entradas", "boliche", "museo",
        "parque de diversiones", "videojuegos", "libreria", "bowling", "karaoke",
        "escape room", "festival", "paddle", "cancha", "juegos", "eventos", "espectaculo",
    ],
    "Impuestos": [
        "impuesto", "abl", "patente", "monotributo", "ganancias", "bienes personales",
        "tasa municipal", "rentas", "municipalidad", "sellos", "ingresos brutos", "multa",
        "vtv", "contribucion", "tasa", "infraccion",
    ],
    "Salud": [
        "farmacia", "prepaga", "obra social", "medico", "consulta medica", "odontologo",
        "dentista", "clinica", "hospital", "laboratorio", "analisis clinicos",
        "kinesiologia", "optica", "psicologo", "gimnasio", "nutricionista", "guardia",
        "vacunatorio", "sanatorio", "centro medico",
    ],
    "Otros": [
        "regalo", "varios", "ropa", "zapatillas", "indumentaria", "electronica",
        "ferreteria", "bazar", "muebles", "decoracion", "mascotas", "veterinaria",
        "jugueteria", "transferencia", "efectivo", "extraccion cajero", "donacion",
        "compra online", "perfumeria", "joyeria", "colchoneria",
    ],
}  # fmt: skip

MARCAS: dict[str, list[str]] = {
    "Alimentación": [
        "coto", "disco", "jumbo", "carrefour", "dia", "vea", "changomas", "la anonima",
        "walmart", "maxiconsumo", "makro", "pedidosya", "rappi", "mcdonalds",
        "burger king", "starbucks", "havanna", "mostaza", "freddo", "grido",
        "cafe martinez", "kentucky", "la panera rosa", "toledo",
    ],
    "Transporte": [
        "ypf", "shell", "axion", "puma energy", "uber", "cabify", "didi", "sube",
        "telepase", "ausa", "aerolineas argentinas", "flybondi", "jetsmart",
        "trenes argentinos", "emova", "plataforma 10", "despegar",
    ],
    "Servicios": [
        "edenor", "edesur", "metrogas", "naturgy", "aysa", "telecom", "personal",
        "movistar", "claro", "fibertel", "telecentro", "directv", "flow", "netflix",
        "spotify", "disney plus", "hbo max", "amazon prime", "youtube premium", "icloud",
        "google one", "chatgpt plus",
    ],
    "Entretenimiento": [
        "hoyts", "cinemark", "showcase", "ticketek", "all access", "passline", "steam",
        "playstation store", "nintendo eshop", "xbox", "temaiken", "tecnopolis",
        "cuspide", "el ateneo", "yenny",
    ],
    "Impuestos": [
        "arba", "agip", "afip", "arca", "rentas cordoba", "api santa fe", "dgr",
    ],
    "Salud": [
        "osde", "swiss medical", "galeno", "medife", "omint", "farmacity", "dr ahorro",
        "farmaplus", "megatlon", "sportclub", "hospital italiano", "hospital aleman",
        "sanatorio guemes", "ioma", "pami",
    ],
    "Otros": [
        "zara", "adidas", "nike", "falabella", "garbarino", "fravega", "musimundo",
        "easy", "sodimac", "mercadolibre", "amazon", "aliexpress", "shein", "temu",
        "dexter", "puppis",
    ],
}  # fmt: skip

# Nombres propios para comercios genéricos. Los de PRUEBA nunca aparecen en entrenamiento.
NOMBRES_ENTRENAMIENTO = [
    "san martin", "el sol", "don pepe", "la esquina", "del centro", "norte", "los andes",
    "maria", "el progreso", "la estrella", "belgrano", "palermo", "el trebol", "la union",
    "san jose", "don luis", "los amigos", "del parque", "rivadavia", "la plaza",
    "el puente", "santa rita", "los hermanos", "la familia", "nuevo siglo",
]  # fmt: skip
NOMBRES_PRUEBA = [
    "la colonia", "don carlos", "el faro", "sur", "las heras", "mitre", "el roble",
    "santa ana", "los pinos", "la paz", "dorrego", "el mirador", "san cayetano",
]  # fmt: skip

MARCAS_RESERVADAS = 3  # por categoría, las últimas de cada lista: solo para prueba

CIUDADES = ["caba", "la plata", "cordoba", "rosario", "mendoza", "quilmes", "moron"]


@dataclass(frozen=True)
class Dataset:
    entrenamiento: list[tuple[str, str]]
    prueba_vistos: list[tuple[str, str]]
    prueba_no_vistos: list[tuple[str, str]]
    prueba_marcas_no_vistas: list[tuple[str, str]]

    def huella(self) -> str:
        """Hash del contenido (para versionar el modelo junto con sus datos)."""
        h = hashlib.sha256()
        for parte in (
            self.entrenamiento,
            self.prueba_vistos,
            self.prueba_no_vistos,
            self.prueba_marcas_no_vistas,
        ):
            for texto, cat in parte:
                h.update(f"{texto}\t{cat}\n".encode())
        return h.hexdigest()


def _typo(rnd: random.Random, s: str) -> str:
    if len(s) < 5:
        return s
    i = rnd.randrange(1, len(s) - 1)
    op = rnd.random()
    if op < 0.4:
        return s[:i] + s[i + 1 :]  # falta una letra
    if op < 0.7:
        return s[:i] + s[i + 1] + s[i] + s[i + 2 :]  # letras invertidas
    return s[:i] + s[i] + s[i:]  # letra repetida


def _formatear(rnd: random.Random, comercio: str) -> str:
    m = comercio
    if rnd.random() < 0.12:
        m = _typo(rnd, m)
    plantillas = [
        lambda: m,
        lambda: m.title(),
        lambda: m.upper(),
        lambda: f"COMPRA TARJ {rnd.randint(1000, 9999)} {m.upper()}",
        lambda: f"MERPAGO*{m.upper().replace(' ', '')}",
        lambda: f"DEB AUT {m.upper()}",
        lambda: f"Pago {m}",
        lambda: f"{m.title()} suc {rnd.randint(1, 99)}",
        lambda: f"{m.upper()} {rnd.choice(CIUDADES).upper()}",
        lambda: f"POS {m.upper()} {rnd.randint(100000, 999999)}",
        lambda: f"{m} cuota {rnd.randint(1, 6)}/{rnd.choice([3, 6, 12])}",
        lambda: f"compra {m}",
    ]
    return rnd.choice(plantillas)()


def _comercio_generico(rnd: random.Random, categoria: str, nombres: list[str]) -> str:
    rubro = rnd.choice(RUBROS[categoria])
    if rnd.random() < 0.25:
        return rubro  # a veces la carga manual es solo el rubro ("nafta", "farmacia")
    return f"{rubro} {rnd.choice(nombres)}"


def generar(n_por_categoria: int = 1200, semilla: int = 20261201) -> Dataset:
    """Devuelve el dataset completo, siempre igual para la misma semilla."""
    rnd = random.Random(semilla)
    datos: list[tuple[str, str]] = []
    for cat in CATEGORIAS:
        for _ in range(n_por_categoria):
            if rnd.random() < 0.45:
                comercio = rnd.choice(MARCAS[cat][:-MARCAS_RESERVADAS])
            else:
                comercio = _comercio_generico(rnd, cat, NOMBRES_ENTRENAMIENTO)
            datos.append((_formatear(rnd, comercio), cat))
    rnd.shuffle(datos)
    corte = int(len(datos) * 0.8)

    no_vistos = [
        (_formatear(rnd, _comercio_generico(rnd, cat, NOMBRES_PRUEBA)), cat)
        for cat in CATEGORIAS
        for _ in range(max(n_por_categoria // 6, 20))
    ]
    marcas_no_vistas = [
        (_formatear(rnd, rnd.choice(MARCAS[cat][-MARCAS_RESERVADAS:])), cat)
        for cat in CATEGORIAS
        for _ in range(max(n_por_categoria // 12, 10))
    ]
    return Dataset(
        entrenamiento=datos[:corte],
        prueba_vistos=datos[corte:],
        prueba_no_vistos=no_vistos,
        prueba_marcas_no_vistas=marcas_no_vistas,
    )
