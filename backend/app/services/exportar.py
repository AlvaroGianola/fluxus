"""Exportación del histórico a CSV, pensada para abrirse en Excel en español (Argentina).

- Separador `;` y coma decimal (configuración regional es-AR).
- BOM UTF-8 para que Excel reconozca los acentos.
- Protección contra inyección de fórmulas (CSV injection): los campos de texto que
  empiezan con = + - @ o un tabulador/retorno se prefijan con un apóstrofo.
"""

import csv
import io
from collections.abc import Iterable
from decimal import Decimal

from app.core.tiempo import a_local
from app.models import Movimiento, TipoMovimiento

ENCABEZADO = ["Fecha", "Tipo", "Descripción", "Categoría", "Cuenta", "Moneda", "Monto"]
_PELIGROSOS = ("=", "+", "-", "@", "\t", "\r")
_TIPO = {
    TipoMovimiento.INGRESO: "Ingreso",
    TipoMovimiento.GASTO: "Gasto",
    TipoMovimiento.AJUSTE: "Ajuste",
}


def texto_seguro(valor: str | None) -> str:
    if not valor:
        return ""
    return f"'{valor}" if valor.startswith(_PELIGROSOS) else valor


def monto_con_signo(m: Movimiento) -> str:
    """Gastos en negativo; con coma decimal y sin separador de miles."""
    valor: Decimal = -m.monto if m.tipo == TipoMovimiento.GASTO else m.monto
    return f"{valor:.2f}".replace(".", ",")


def generar_csv(movimientos: Iterable[Movimiento]) -> str:
    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    escritor.writerow(ENCABEZADO)
    for m in movimientos:
        escritor.writerow(
            [
                a_local(m.fecha).strftime("%d/%m/%Y"),
                _TIPO.get(TipoMovimiento(m.tipo), m.tipo),
                texto_seguro(m.descripcion),
                texto_seguro(m.categoria.nombre if m.categoria else ""),
                texto_seguro(m.cuenta.alias),
                m.moneda,
                monto_con_signo(m),
            ]
        )
    return "﻿" + buffer.getvalue()
