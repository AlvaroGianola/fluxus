"""Después de restaurar un backup, vuelve a borrar las cuentas ya eliminadas (ADR-0020).

Lee por la entrada estándar un UUID por línea (lo usa scripts/restaurar.sh).
Uso: python -m app.scripts.aplicar_bajas < bajas.txt
"""

import sys
import uuid

from sqlalchemy.orm import Session

from app.core.clock import get_clock
from app.db import get_engine
from app.services.baja import aplicar_bajas


def main() -> int:
    # PowerShell agrega un BOM a lo que manda por la entrada estándar.
    lineas = (linea.replace("\ufeff", "").strip() for linea in sys.stdin)
    ids = [uuid.UUID(linea) for linea in lineas if linea]
    with Session(get_engine()) as s:
        n = aplicar_bajas(s, ids, get_clock().now())
    print(f"Bajas reaplicadas: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
