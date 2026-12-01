"""CU-09 — Proyectar gastos: arma los datos del usuario, llama al modelo y guarda el
resultado (Tabla 10). La lógica del modelo está en app/ml/proyeccion.py.

Qué se proyecta: el saldo consolidado de las cuentas activas en una moneda (el mismo del
KPI "Saldo actual" del dashboard, CU-10), incluidas las tarjetas de crédito: sus consumos
son salidas reales de dinero. Los ajustes mueven el saldo pero no son flujo (ADR-0015).
"""

import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.tiempo import a_local, inicio_del_dia
from app.ml import proyeccion as modelo
from app.ml.texto import clave_historial
from app.models import (
    Cuenta,
    ModeloPredictivo,
    Movimiento,
    ProyeccionMensual,
    SaldoCuenta,
    TipoCuenta,
    TipoModelo,
)
from app.services.saldos import impacto

# Historia que se lee: 12 meses cerrados + el mes en curso (+ margen del primer mes).
DIAS_HISTORIA = 31 * (modelo.MAX_MESES_HISTORIA + 2)


def _cuentas_activas(usuario_id: uuid.UUID):
    return select(Cuenta.id).where(Cuenta.usuario_id == usuario_id, Cuenta.activa.is_(True))


def monedas_proyectables(session: Session, usuario_id: uuid.UUID) -> list[str]:
    """Monedas con al menos una cuenta activa que no es tarjeta de crédito.

    Una moneda que solo tiene tarjeta (saldo siempre negativo: es deuda) no se proyecta ni
    dispara alertas de saldo.
    """
    return sorted(
        set(
            session.scalars(
                select(Cuenta.moneda).where(
                    Cuenta.usuario_id == usuario_id,
                    Cuenta.activa.is_(True),
                    Cuenta.tipo != TipoCuenta.TARJETA_CREDITO,
                )
            )
        )
    )


def saldo_actual(session: Session, usuario_id: uuid.UUID, moneda: str) -> Decimal:
    total = session.scalar(
        select(func.coalesce(func.sum(SaldoCuenta.saldo), 0)).where(
            SaldoCuenta.cuenta_id.in_(_cuentas_activas(usuario_id)), SaldoCuenta.moneda == moneda
        )
    )
    return Decimal(total).quantize(Decimal("0.01"))


def flujos(
    session: Session, usuario_id: uuid.UUID, moneda: str, ahora: datetime
) -> list[modelo.Flujo]:
    desde = inicio_del_dia(a_local(ahora).date() - timedelta(days=DIAS_HISTORIA))
    filas = session.execute(
        select(Movimiento.fecha, Movimiento.tipo, Movimiento.monto, Movimiento.descripcion)
        .where(
            Movimiento.usuario_id == usuario_id,
            Movimiento.moneda == moneda,
            Movimiento.cuenta_id.in_(_cuentas_activas(usuario_id)),
            Movimiento.fecha >= desde,
        )
        .order_by(Movimiento.fecha)
    ).all()
    return [
        modelo.Flujo(a_local(f).date(), impacto(t, m), t, clave_historial(d) if d else "")
        for f, t, m, d in filas
    ]


def calcular(
    session: Session, usuario_id: uuid.UUID, moneda: str, ahora: datetime
) -> modelo.Proyeccion:
    hoy = a_local(ahora).date()
    return modelo.proyectar(
        flujos(session, usuario_id, moneda, ahora), saldo_actual(session, usuario_id, moneda), hoy
    )


def precision(
    session: Session, usuario_id: uuid.UUID, moneda: str, ahora: datetime
) -> modelo.Validacion:
    """H0011 con los datos del propio usuario: backtest de los últimos 6 meses cerrados."""
    hoy = a_local(ahora).date()
    return modelo.validar(
        flujos(session, usuario_id, moneda, ahora), saldo_actual(session, usuario_id, moneda), hoy
    )


# ------------------------------------------------------------------ registro (Tabla 8)
def asegurar_modelo(session: Session, ahora: datetime) -> ModeloPredictivo:
    """Fila del modelo en uso (H0009: versionado y registrado). Se crea la primera vez."""
    m = session.scalar(
        select(ModeloPredictivo).where(
            ModeloPredictivo.nombre == modelo.NOMBRE, ModeloPredictivo.version == modelo.VERSION
        )
    )
    if m is None:
        stmt = (
            insert(ModeloPredictivo)
            .values(
                id=uuid.uuid4(),
                nombre=modelo.NOMBRE,
                tipo_modelo=TipoModelo.REGRESION_LINEAL.value,
                version=modelo.VERSION,
                algoritmo=modelo.ALGORITMO,
                fecha_entrenamiento=ahora,
                metricas=None,
                estado="ACTIVO",
            )
            .on_conflict_do_nothing(constraint="uq_modelo_predictivo_nombre_version")
        )
        session.execute(stmt)
        m = session.scalars(
            select(ModeloPredictivo).where(
                ModeloPredictivo.nombre == modelo.NOMBRE,
                ModeloPredictivo.version == modelo.VERSION,
            )
        ).one()
    return m


def guardar(
    session: Session,
    usuario_id: uuid.UUID,
    moneda: str,
    p: modelo.Proyeccion,
    ahora: datetime,
) -> None:
    """Guarda (o reemplaza) la proyección de cada mes: H0010 "proyección guardada"."""
    registro = asegurar_modelo(session, ahora)
    filas = [
        {
            "id": uuid.uuid4(),
            "usuario_id": usuario_id,
            "moneda": moneda,
            "mes": m.mes,
            "saldo_inicial_proyectado": m.saldo_inicial,
            "saldo_final_proyectado": m.saldo_final,
            "intervalo_inferior": m.inferior,
            "intervalo_superior": m.superior,
            "confianza": p.confianza,
            "modelo_id": registro.id,
            "modelo_utilizado": f"{registro.nombre}-{registro.version}",
            "meses_historial": p.meses_historial,
            "parcial": p.parcial,
            "fecha_generacion": ahora,
        }
        for m in p.meses
    ]
    if not filas:
        return
    stmt = insert(ProyeccionMensual).values(filas)
    cambia = (
        "saldo_inicial_proyectado",
        "saldo_final_proyectado",
        "intervalo_inferior",
        "intervalo_superior",
        "confianza",
        "modelo_id",
        "modelo_utilizado",
        "meses_historial",
        "parcial",
        "fecha_generacion",
    )
    stmt = stmt.on_conflict_do_update(
        constraint="uq_proyeccion_usuario_moneda_mes",
        set_={c: stmt.excluded[c] for c in cambia},
    )
    session.execute(stmt)
