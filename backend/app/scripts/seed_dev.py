"""Carga datos SINTÉTICOS para iterar en local. Solo corre con APP_ENV=dev.

Crea (o recrea) el usuario dev@example.com, ya activo, con 3 cuentas y ~6 meses de
movimientos generados con una semilla fija. La contraseña sale de DEV_SEED_PASSWORD
(.env, la genera scripts/dev.ps1). Nunca usar datos reales acá.

Uso: python -m app.scripts.seed_dev
"""

import os
import random
import sys
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.clock import get_clock
from app.core.tiempo import a_local
from app.db import get_engine
from app.models import Categoria, EstadoUsuario, Rol, TipoCuenta, Usuario
from app.security.passwords import cumple_politica, hash_password
from app.services import cuentas, movimientos

EMAIL = "dev@example.com"
MESES = 6

# (categoría, descripciones posibles, rango de monto en ARS, veces por mes)
GASTOS = [
    ("Alimentación", ["Supermercado", "Verdulería", "Delivery pizza", "Almacén"], (4000, 45000), 8),
    ("Transporte", ["SUBE", "Nafta", "Uber", "Peaje"], (1500, 30000), 5),
    ("Servicios", ["Internet fibra", "Luz", "Gas", "Celular"], (12000, 40000), 3),
    ("Entretenimiento", ["Streaming", "Cine", "Salida con amigos"], (5000, 35000), 2),
    ("Salud", ["Farmacia", "Consulta médica"], (6000, 25000), 1),
    ("Impuestos", ["ABL", "Patente"], (15000, 60000), 1),
]


def main() -> int:
    settings = get_settings()
    if not settings.is_dev:
        print("seed_dev solo corre con APP_ENV=dev", file=sys.stderr)
        return 1
    password = os.environ.get("DEV_SEED_PASSWORD", "")
    if not cumple_politica(password):
        print("Falta DEV_SEED_PASSWORD válida en .env (corré scripts/dev.ps1)", file=sys.stderr)
        return 1

    rnd = random.Random(20261130)  # semilla fija: mismos datos en cada corrida
    ahora = get_clock().now()

    with Session(get_engine()) as s:
        s.execute(delete(Usuario).where(Usuario.email == EMAIL))  # CASCADE limpia todo
        s.commit()

        usuario = Usuario(
            nombre="Usuario de prueba",
            email=EMAIL,
            password_hash=hash_password(password),
            fecha_registro=ahora - timedelta(days=30 * MESES),
            estado=EstadoUsuario.ACTIVO.value,
            intentos_fallidos=0,
            rol=Rol.USUARIO.value,
        )
        s.add(usuario)
        s.commit()

        inicio = ahora - timedelta(days=30 * MESES)
        caja = cuentas.crear(
            s,
            usuario_id=usuario.id,
            alias="Caja de ahorro",
            tipo=TipoCuenta.CAJA_AHORRO,
            moneda="ARS",
            es_principal=True,
            saldo_inicial=Decimal("150000"),
            ahora=inicio,
            ip=None,
        )
        tarjeta = cuentas.crear(
            s,
            usuario_id=usuario.id,
            alias="Visa",
            tipo=TipoCuenta.TARJETA_CREDITO,
            moneda="ARS",
            es_principal=False,
            saldo_inicial=None,
            ahora=inicio,
            ip=None,
        )
        dolares = cuentas.crear(
            s,
            usuario_id=usuario.id,
            alias="Ahorro USD",
            tipo=TipoCuenta.CAJA_AHORRO,
            moneda="USD",
            es_principal=False,
            saldo_inicial=Decimal("800"),
            ahora=inicio,
            ip=None,
        )
        categorias = {c.nombre: c.id for c in s.scalars(select(Categoria))}

        def mov(tipo: str, cuenta, monto, fecha, desc, cat=None, moneda=None) -> None:
            movimientos.registrar(
                s,
                usuario_id=usuario.id,
                tipo=tipo,
                cuenta_id=cuenta.id,
                monto=monto,
                moneda=moneda,
                descripcion=desc,
                categoria_id=categorias.get(cat) if cat else None,
                fecha=fecha,
                confirmar_retroactivo=True,
                ahora=ahora,
                ip=None,
            )

        total = 0
        for mes in range(MESES):
            base = a_local(inicio + timedelta(days=30 * mes))
            mov(
                "INGRESO", caja, Decimal("950000") + mes * 30000, base + timedelta(days=1), "Sueldo"
            )
            mov("GASTO", caja, Decimal("280000"), base + timedelta(days=3), "Alquiler", "Servicios")
            total += 2
            if mes % 2 == 0:
                mov(
                    "INGRESO",
                    dolares,
                    Decimal("100"),
                    base + timedelta(days=5),
                    "Compra de dólares",
                )
                total += 1
            for cat, descs, (lo, hi), veces in GASTOS:
                for _ in range(veces):
                    fecha = base + timedelta(days=rnd.randint(0, 29), hours=rnd.randint(8, 21))
                    if fecha > ahora:
                        continue
                    origen = tarjeta if rnd.random() < 0.4 else caja
                    monto = Decimal(rnd.randint(lo, hi)).quantize(Decimal("1"))
                    # 40 % sin categoría elegida: los categoriza CU-05 (modelo NLP).
                    elegida = cat if rnd.random() < 0.6 else None
                    mov("GASTO", origen, monto, fecha, rnd.choice(descs), elegida)
                    total += 1
            # Algún consumo en dólares en la tarjeta (saldo multi-moneda).
            if mes % 3 == 1:
                mov(
                    "GASTO",
                    tarjeta,
                    Decimal("12.99"),
                    base + timedelta(days=10),
                    "Suscripción software",
                    "Servicios",
                    moneda="USD",
                )
                total += 1

    print(f"Usuario sintético: {EMAIL} (contraseña: DEV_SEED_PASSWORD en .env)")
    print(f"Cuentas: 3 · Movimientos: {total} (+2 saldos iniciales)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
