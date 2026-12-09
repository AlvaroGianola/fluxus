"""Usuarios SINTÉTICOS para la prueba de carga (Fase 9, ADR-0019). Solo APP_ENV=carga.

Crea N usuarios carga-001@example.com … ya activos, con términos aceptados, dos cuentas y
12 meses de movimientos generados con semilla fija. La contraseña sale de CARGA_PASSWORD
(la genera scripts/carga.sh). Nunca corre en otro entorno: no hay forma de que toque una
base real.

Uso: python -m app.scripts.seed_carga --usuarios 50
"""

import argparse
import os
import random
import sys
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.clock import get_clock
from app.core.legal import TERMINOS_VERSION
from app.core.tiempo import a_local
from app.db import get_engine
from app.models import Categoria, EstadoUsuario, Rol, TipoCuenta, Usuario
from app.scripts.seed_dev import GASTOS
from app.security.passwords import cumple_politica, hash_password
from app.services import cuentas, movimientos

MESES = 12
PREFIJO = "carga-"


def email(i: int) -> str:
    return f"{PREFIJO}{i:03d}@example.com"


def _usuario(s: Session, i: int, password_hash: str, rnd: random.Random) -> int:
    ahora = get_clock().now()
    inicio = ahora - timedelta(days=30 * MESES)
    u = Usuario(
        nombre=f"Carga {i:03d}",
        email=email(i),
        password_hash=password_hash,
        fecha_registro=inicio,
        estado=EstadoUsuario.ACTIVO.value,
        intentos_fallidos=0,
        rol=Rol.USUARIO.value,
        terminos_version=TERMINOS_VERSION,
        terminos_aceptados_en=inicio,
    )
    s.add(u)
    s.flush()
    comun = dict(usuario_id=u.id, moneda="ARS", ahora=inicio, ip=None)
    caja = cuentas.crear(
        s, alias="Caja de ahorro", tipo=TipoCuenta.CAJA_AHORRO, es_principal=True,
        saldo_inicial=Decimal("200000"), **comun,
    )  # fmt: skip
    tarjeta = cuentas.crear(
        s, alias="Visa", tipo=TipoCuenta.TARJETA_CREDITO, es_principal=False,
        saldo_inicial=None, **comun,
    )  # fmt: skip
    categorias = {c.nombre: c.id for c in s.scalars(select(Categoria))}
    total = 0

    def mov(tipo: str, cuenta_id, monto: Decimal, fecha, desc: str, cat: str | None) -> None:
        nonlocal total
        movimientos.registrar(
            s,
            usuario_id=u.id,
            tipo=tipo,
            cuenta_id=cuenta_id,
            monto=monto,
            moneda=None,
            descripcion=desc,
            categoria_id=categorias.get(cat) if cat else None,
            fecha=fecha,
            confirmar_retroactivo=True,
            ahora=ahora,
            ip=None,
            commit=False,
            auditar_alta=False,
        )
        total += 1

    for mes in range(MESES):
        base = a_local(inicio + timedelta(days=30 * mes))
        sueldo = Decimal(rnd.randint(700, 1300) * 1000)
        mov("INGRESO", caja.id, sueldo, base + timedelta(days=1), "Sueldo", None)
        mov("GASTO", caja.id, sueldo * Decimal("0.3"), base + timedelta(days=3), "Alquiler",
            "Servicios")  # fmt: skip
        for cat, descs, (lo, hi), veces in GASTOS:
            for _ in range(veces):
                fecha = base + timedelta(days=rnd.randint(0, 29), hours=rnd.randint(8, 21))
                if fecha > ahora:
                    continue
                cuenta = tarjeta if rnd.random() < 0.4 else caja
                mov("GASTO", cuenta.id, Decimal(rnd.randint(lo, hi)), fecha, rnd.choice(descs), cat)
    s.commit()
    return total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Usuarios sintéticos para la prueba de carga")
    parser.add_argument("--usuarios", type=int, default=50)
    args = parser.parse_args(argv)

    if get_settings().app_env != "carga":
        print(
            "seed_carga solo corre con APP_ENV=carga (stack de scripts/carga.sh)", file=sys.stderr
        )
        return 1
    password = os.environ.get("CARGA_PASSWORD", "")
    if not cumple_politica(password):
        print("Falta CARGA_PASSWORD válida", file=sys.stderr)
        return 1

    rnd = random.Random(20261203)
    password_hash = hash_password(password)  # una vez: argon2 es lento a propósito
    with Session(get_engine()) as s:
        s.execute(delete(Usuario).where(Usuario.email.like(f"{PREFIJO}%@example.com")))
        s.commit()
        total = sum(_usuario(s, i, password_hash, rnd) for i in range(1, args.usuarios + 1))
    print(f"Usuarios sintéticos: {args.usuarios} · movimientos: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
