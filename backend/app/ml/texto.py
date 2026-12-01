"""Normalización de descripciones de gastos (la usan el entrenamiento y la predicción)."""

import re
import unicodedata

# Ruido típico de los extractos bancarios argentinos que no aporta a la categoría.
_RUIDO = re.compile(
    r"\b(compra|tarj|tarjeta|deb|debito|aut|automatico|pos|pago|cuota|suc|sucursal|"
    r"merpago|mp|ref|nro|op|caba|arg|ar|sa|srl)\b"
)


def normalizar(texto: str | None) -> str:
    """minúsculas, sin tildes, sin números ni signos y con espacios simples."""
    if not texto:
        return ""
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def para_modelo(texto: str | None) -> str:
    """Texto que ve el modelo: normalizado y sin las palabras de ruido bancario."""
    t = _RUIDO.sub(" ", normalizar(texto))
    return re.sub(r"\s+", " ", t).strip()


def clave_historial(texto: str | None) -> str:
    """Clave para reconocer "el mismo gasto" que el usuario ya categorizó a mano."""
    return para_modelo(texto)
