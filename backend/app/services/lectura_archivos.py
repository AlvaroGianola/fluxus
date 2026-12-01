"""Lectura de planillas para la importación (CU-19): CSV y Excel (.xlsx).

Devuelve una tabla "cruda" (lista de filas) sin interpretar los valores. Protecciones:
- tamaño máximo del archivo y cantidad máxima de filas;
- el .xlsx tiene que ser un zip real y no puede descomprimirse a algo desmedido
  (protección contra "zip bombs");
- openpyxl en modo solo lectura y con valores cacheados: nunca se evalúan fórmulas ni
  se ejecutan macros.
El contenido de las filas nunca se loguea (pueden ser datos financieros reales).
"""

import csv
import io
import zipfile
from datetime import date, datetime
from typing import Any

from openpyxl import load_workbook

from app.core import mensajes
from app.core.errors import AppError

MAX_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_FILAS = 5_000
MAX_XLSX_DESCOMPRIMIDO = 50 * 1024 * 1024  # 50 MB
MAX_RATIO_COMPRESION = 100

Celda = str | int | float | date | datetime | None


def _error(mensaje: str) -> AppError:
    return AppError(422, "ARCHIVO_INVALIDO", mensaje)


def _decodificar(contenido: bytes) -> str:
    """UTF-8 (con o sin BOM) y si no, Windows-1252/Latin-1 (exportaciones de bancos)."""
    for codificacion in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return contenido.decode(codificacion)
        except UnicodeDecodeError:
            continue
    raise _error(mensajes.IMPORTAR_ARCHIVO_ILEGIBLE)  # pragma: no cover (latin-1 no falla)


def _separador(texto: str) -> str:
    muestra = "\n".join(texto.splitlines()[:20])
    try:
        return csv.Sniffer().sniff(muestra, delimiters=";,\t").delimiter
    except csv.Error:
        primera = texto.splitlines()[0] if texto else ""
        return max(";,\t", key=primera.count)


def leer_csv(contenido: bytes) -> list[list[Celda]]:
    texto = _decodificar(contenido)
    if "\x00" in texto:
        raise _error(mensajes.IMPORTAR_ARCHIVO_ILEGIBLE)
    lector = csv.reader(io.StringIO(texto), delimiter=_separador(texto))
    return [list(fila) for fila in lector]


def _verificar_zip(contenido: bytes) -> None:
    if not contenido.startswith(b"PK\x03\x04"):
        raise _error(mensajes.IMPORTAR_ARCHIVO_ILEGIBLE)
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as z:
            total = 0
            for info in z.infolist():
                total += info.file_size
                if (
                    info.compress_size
                    and info.file_size / info.compress_size > MAX_RATIO_COMPRESION
                ):
                    raise _error(mensajes.IMPORTAR_ARCHIVO_ILEGIBLE)
            if total > MAX_XLSX_DESCOMPRIMIDO:
                raise _error(mensajes.IMPORTAR_ARCHIVO_ILEGIBLE)
    except zipfile.BadZipFile as e:
        raise _error(mensajes.IMPORTAR_ARCHIVO_ILEGIBLE) from e


def leer_xlsx(contenido: bytes) -> list[list[Celda]]:
    _verificar_zip(contenido)
    try:
        libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except Exception as e:  # openpyxl lanza varios tipos según el daño del archivo
        raise _error(mensajes.IMPORTAR_ARCHIVO_ILEGIBLE) from e
    try:
        hoja = libro.worksheets[0]
        filas: list[list[Celda]] = []
        for fila in hoja.iter_rows(values_only=True):
            filas.append([_celda(v) for v in fila])
            if len(filas) > MAX_FILAS + 50:  # tope temprano (encabezado y filas vacías)
                break
        return filas
    finally:
        libro.close()


def _celda(v: Any) -> Celda:
    if v is None or isinstance(v, str | int | float | date | datetime):
        return v
    return str(v)


def leer_tabla(nombre: str, contenido: bytes) -> list[tuple[int, list[Celda]]]:
    """Lee el archivo y devuelve las filas no vacías con su número de fila original
    (como lo ve el usuario en Excel). La primera es el encabezado."""
    if len(contenido) == 0:
        raise _error(mensajes.IMPORTAR_ARCHIVO_VACIO)
    if len(contenido) > MAX_BYTES:
        raise AppError(413, "ARCHIVO_MUY_GRANDE", mensajes.IMPORTAR_ARCHIVO_GRANDE)

    extension = nombre.lower().rsplit(".", 1)[-1] if "." in nombre else ""
    if extension in ("csv", "txt"):
        filas = leer_csv(contenido)
    elif extension == "xlsx":
        filas = leer_xlsx(contenido)
    else:
        raise _error(mensajes.IMPORTAR_FORMATO_NO_SOPORTADO)

    no_vacias = [
        (i, f)
        for i, f in enumerate(filas, start=1)
        if any(c is not None and str(c).strip() for c in f)
    ]
    if len(no_vacias) < 2:
        raise _error(mensajes.IMPORTAR_ARCHIVO_VACIO)
    if len(no_vacias) - 1 > MAX_FILAS:
        raise _error(mensajes.IMPORTAR_DEMASIADAS_FILAS)
    return no_vacias
