"""CU-07 — Simular gasto futuro (H0014) y comparar escenarios (H0015).

Arma la proyección base del usuario (CU-09), traduce lo que carga en movimientos simulados
(Tabla 12) y llama al motor de `app/ml/escenarios.py`. Nunca escribe en `movimiento` ni en
`saldo_cuenta`: los escenarios viven en sus propias tablas (H0014).
"""

import logging
import uuid
from datetime import date, datetime
from decimal import ROUND_DOWN, Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import mensajes
from app.core.errors import AppError
from app.ml import escenarios as motor
from app.ml import proyeccion as modelo
from app.models import (
    EscenarioMovimiento,
    EscenarioSimulacion,
    EstadoEscenario,
)
from app.schemas.escenarios import ModificacionIn, MovimientoSimuladoIn
from app.services import cuotas as cuotas_usuario  # (no confundir con las cuotas de un gasto)
from app.services import proyeccion as svc_proyeccion
from app.services.auditoria import auditar
from app.services.movimientos import _categoria_valida

log = logging.getLogger(__name__)

MAX_FILAS = 300  # movimientos simulados por escenario, después de expandir cuotas
MAX_COMPARAR = 10
ACTIVOS = (EstadoEscenario.BORRADOR.value, EstadoEscenario.EJECUTADO.value)


def error_datos() -> AppError:
    return AppError(422, "DATOS_INVALIDOS", mensajes.SIMULACION_DATOS_INVALIDOS)  # CU-07 A1


def error_proceso() -> AppError:
    return AppError(503, "SIMULACION_NO_DISPONIBLE", mensajes.SIMULACION_ERROR)  # CU-07 A2


# ------------------------------------------------------------------ proyección base
def base(session: Session, usuario_id: uuid.UUID, moneda: str, ahora: datetime):
    """Proyección base de la moneda (CU-07 paso 5: invoca CU-09)."""
    if moneda not in svc_proyeccion.monedas_proyectables(session, usuario_id):
        raise AppError(422, "SIN_CUENTAS", mensajes.SIMULACION_SIN_CUENTAS.format(moneda))
    try:
        return svc_proyeccion.calcular(session, usuario_id, moneda, ahora)
    except AppError:
        raise
    except Exception:
        log.exception("no se pudo calcular la proyección base para simular")
        raise error_proceso() from None


# ------------------------------------------------------------------ expansión de lo cargado
def _mismo_dia(d: date, meses: int) -> date:
    """La misma fecha n meses después; si el día no existe, el último del mes."""
    primero = modelo._sumar_meses(d, meses)
    return primero.replace(day=min(d.day, modelo._dias_del_mes(primero)))


def _cuotas(total: Decimal, n: int) -> list[Decimal]:
    parte = (total / n).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    partes = [parte] * n
    partes[-1] = total - parte * (n - 1)  # el redondeo queda en la última
    return partes


def expandir(
    session: Session,
    usuario_id: uuid.UUID,
    p: modelo.Proyeccion,
    movimientos: list[MovimientoSimuladoIn],
    modificaciones: list[ModificacionIn],
) -> list[EscenarioMovimiento]:
    """Valida lo cargado y lo convierte en filas de la Tabla 12 (sin guardarlas)."""
    filas: list[EscenarioMovimiento] = []
    for m in movimientos:
        # CU-07: la fecha estimada debe ser posterior a hoy (y dentro del horizonte).
        if not motor.en_horizonte(p, m.fecha):
            raise error_datos()
        if (
            m.categoria_id is not None
            and _categoria_valida(session, usuario_id, m.categoria_id) is None
        ):
            raise error_datos()
        descripcion = (m.descripcion or "").strip() or None
        for k, monto in enumerate(_cuotas(m.monto, m.cuotas)):
            if monto <= 0:
                raise error_datos()
            texto = descripcion
            if m.cuotas > 1:
                texto = f"{descripcion or 'Cuota'} ({k + 1}/{m.cuotas})"
            filas.append(
                EscenarioMovimiento(
                    fecha=_mismo_dia(m.fecha, k),
                    descripcion=texto,
                    monto=monto,
                    tipo=m.tipo,
                    es_modificacion=False,
                    categoria_id=m.categoria_id,
                )
            )
    recurrentes = {r.clave: r for r in p.recurrentes}
    fin = motor.fin_horizonte(p)
    for mod in modificaciones:
        r = recurrentes.get(mod.recurrente)
        if r is None:
            raise AppError(422, "RECURRENTE_INEXISTENTE", mensajes.ESCENARIO_RECURRENTE_INEXISTENTE)
        nuevo = mod.nuevo_monto if r.tipo == "INGRESO" else -mod.nuevo_monto
        delta = (nuevo - Decimal(str(r.monto))).quantize(Decimal("0.01"))
        if delta == 0:
            raise error_datos()
        tipo = motor.INGRESO if delta > 0 else motor.EGRESO
        # Desde la próxima vez que se cobraría hasta el final del horizonte.
        k = 0
        while True:
            primero = modelo._sumar_meses(p.hoy, k)
            fecha = primero.replace(day=min(r.dia, modelo._dias_del_mes(primero)))
            k += 1
            if fecha <= p.hoy:
                continue
            if fecha > fin:
                break
            filas.append(
                EscenarioMovimiento(
                    fecha=fecha,
                    descripcion=f"Cambio en «{r.clave}»"[:255],
                    monto=abs(delta),
                    tipo=tipo,
                    es_modificacion=True,
                )
            )
    if not filas or len(filas) > MAX_FILAS:
        raise error_datos()
    return filas


def simulados(esc: EscenarioSimulacion) -> list[motor.MovimientoSimulado]:
    return [
        motor.MovimientoSimulado(
            fecha=m.fecha,
            monto=m.monto,
            tipo=m.tipo,
            descripcion=m.descripcion or "",
            es_modificacion=m.es_modificacion,
        )
        for m in esc.movimientos
    ]


# ------------------------------------------------------------------ cálculo
def calcular(p: modelo.Proyeccion, esc: EscenarioSimulacion) -> motor.ResultadoEscenario:
    try:
        return motor.aplicar(p, simulados(esc))
    except Exception:
        log.exception("falló la simulación del escenario %s", esc.id)
        raise error_proceso() from None


def foto(r: motor.ResultadoEscenario) -> dict[str, Any]:
    """Resumen que se guarda en el escenario para listarlo sin recalcular."""
    return {
        "saldo_actual": str(r.saldo_actual),
        "mes_referencia": r.mes_referencia,
        "saldo_proyectado": str(r.saldo_referencia),
        "variacion": str(r.variacion),
        "variacion_pct": None if r.variacion_pct is None else str(r.variacion_pct),
        "saldo_minimo": str(r.metricas.saldo_minimo),
        "fecha_minimo": r.metricas.fecha_minimo.isoformat(),
        "fecha_quiebre": r.metricas.fecha_quiebre.isoformat() if r.metricas.fecha_quiebre else None,
        "riesgo": r.metricas.riesgo,
        "total": str(r.total),
    }


def _guardar_resultado(esc: EscenarioSimulacion, r: motor.ResultadoEscenario, ahora: datetime):
    esc.resultado = foto(r)
    esc.fecha_ejecucion = ahora
    esc.estado = EstadoEscenario.EJECUTADO.value


# ------------------------------------------------------------------ casos de uso
def simular(
    session: Session,
    usuario_id: uuid.UUID,
    *,
    nombre: str | None,
    moneda: str,
    movimiento: MovimientoSimuladoIn,
    ahora: datetime,
) -> tuple[EscenarioSimulacion, motor.ResultadoEscenario]:
    """CU-07 curso normal: crea el escenario de un gasto, lo calcula y lo deja EJECUTADO."""
    cuotas_usuario.verificar(session, usuario_id, "escenarios")
    p = base(session, usuario_id, moneda, ahora)
    filas = expandir(session, usuario_id, p, [movimiento], [])
    titulo = (nombre or movimiento.descripcion or "").strip() or "Gasto simulado"
    esc = EscenarioSimulacion(
        usuario_id=usuario_id,
        nombre=titulo[:100],
        moneda=moneda,
        fecha_creacion=ahora,
        estado=EstadoEscenario.BORRADOR.value,
        movimientos=filas,
    )
    r = calcular(p, esc)
    _guardar_resultado(esc, r, ahora)
    session.add(esc)
    session.flush()
    auditar(
        session,
        accion="SIMULACION_EJECUTADA",
        entidad="escenario_simulacion",
        entidad_id=esc.id,
        usuario_id=usuario_id,
        ahora=ahora,
        detalle={"cantidad": len(filas), "estado": esc.estado},
    )
    session.commit()
    return esc, r


def crear(
    session: Session,
    usuario_id: uuid.UUID,
    *,
    nombre: str,
    descripcion: str | None,
    moneda: str,
    movimientos: list[MovimientoSimuladoIn],
    modificaciones: list[ModificacionIn],
    ahora: datetime,
) -> EscenarioSimulacion:
    cuotas_usuario.verificar(session, usuario_id, "escenarios")
    p = base(session, usuario_id, moneda, ahora)
    filas = expandir(session, usuario_id, p, movimientos, modificaciones)
    esc = EscenarioSimulacion(
        usuario_id=usuario_id,
        nombre=nombre.strip()[:100],
        descripcion=(descripcion or "").strip() or None,
        moneda=moneda,
        fecha_creacion=ahora,
        estado=EstadoEscenario.BORRADOR.value,
        movimientos=filas,
    )
    session.add(esc)
    session.flush()
    auditar(
        session,
        accion="ESCENARIO_CREADO",
        entidad="escenario_simulacion",
        entidad_id=esc.id,
        usuario_id=usuario_id,
        ahora=ahora,
        detalle={"cantidad": len(filas)},
    )
    session.commit()
    return esc


def obtener(
    session: Session, usuario_id: uuid.UUID, escenario_id: uuid.UUID
) -> EscenarioSimulacion:
    """Chequeo de propiedad: uno ajeno o eliminado responde igual que uno inexistente."""
    esc = session.scalar(
        select(EscenarioSimulacion).where(
            EscenarioSimulacion.id == escenario_id,
            EscenarioSimulacion.usuario_id == usuario_id,
            EscenarioSimulacion.estado != EstadoEscenario.ELIMINADO.value,
        )
    )
    if esc is None:
        raise AppError(404, "ESCENARIO_NO_ENCONTRADO", mensajes.ESCENARIO_NO_ENCONTRADO)
    return esc


def listar(
    session: Session, usuario_id: uuid.UUID, estado: str | None
) -> list[EscenarioSimulacion]:
    """Por defecto los activos (borrador y ejecutados); `TODOS` incluye los archivados."""
    q = select(EscenarioSimulacion).where(EscenarioSimulacion.usuario_id == usuario_id)
    if estado is None:
        q = q.where(EscenarioSimulacion.estado.in_(ACTIVOS))
    elif estado == "TODOS":
        q = q.where(EscenarioSimulacion.estado != EstadoEscenario.ELIMINADO.value)
    else:
        q = q.where(EscenarioSimulacion.estado == estado)
    return list(session.scalars(q.order_by(EscenarioSimulacion.fecha_creacion.desc()).limit(100)))


def detalle(
    session: Session, usuario_id: uuid.UUID, escenario_id: uuid.UUID, ahora: datetime
) -> tuple[EscenarioSimulacion, motor.ResultadoEscenario]:
    """Se recalcula siempre con los datos de hoy (la foto guardada solo es para el listado)."""
    esc = obtener(session, usuario_id, escenario_id)
    p = base(session, usuario_id, esc.moneda, ahora)
    return esc, calcular(p, esc)


def ejecutar(
    session: Session, usuario_id: uuid.UUID, escenario_id: uuid.UUID, ahora: datetime
) -> tuple[EscenarioSimulacion, motor.ResultadoEscenario]:
    esc, r = detalle(session, usuario_id, escenario_id, ahora)
    _guardar_resultado(esc, r, ahora)
    auditar(
        session,
        accion="SIMULACION_EJECUTADA",
        entidad="escenario_simulacion",
        entidad_id=esc.id,
        usuario_id=usuario_id,
        ahora=ahora,
        detalle={"cantidad": len(esc.movimientos), "estado": esc.estado},
    )
    session.commit()
    return esc, r


def actualizar(
    session: Session,
    usuario_id: uuid.UUID,
    escenario_id: uuid.UUID,
    cambios: dict[str, Any],
    ahora: datetime,
) -> EscenarioSimulacion:
    esc = obtener(session, usuario_id, escenario_id)
    if cambios.get("nombre") is not None:
        esc.nombre = cambios["nombre"].strip()[:100] or esc.nombre
    if "descripcion" in cambios:
        esc.descripcion = (cambios["descripcion"] or "").strip() or None
    moneda = cambios.get("moneda") or esc.moneda
    movs = cambios.get("movimientos")
    mods = cambios.get("modificaciones")
    if moneda != esc.moneda and movs is None and mods is None:
        raise error_datos()  # cambiar la moneda exige volver a cargar los movimientos
    if movs is not None or mods is not None:
        p = base(session, usuario_id, moneda, ahora)
        filas = expandir(session, usuario_id, p, movs or [], mods or [])
        esc.movimientos.clear()
        session.flush()
        esc.movimientos.extend(filas)
        esc.moneda = moneda
        esc.resultado = None
        esc.fecha_ejecucion = None
        esc.estado = EstadoEscenario.BORRADOR.value
    auditar(
        session,
        accion="ESCENARIO_MODIFICADO",
        entidad="escenario_simulacion",
        entidad_id=esc.id,
        usuario_id=usuario_id,
        ahora=ahora,
        detalle={"cantidad": len(esc.movimientos)},
    )
    session.commit()
    return esc


def cambiar_estado(
    session: Session,
    usuario_id: uuid.UUID,
    escenario_id: uuid.UUID,
    estado: EstadoEscenario,
    ahora: datetime,
) -> EscenarioSimulacion:
    """Archivar o eliminar (borrado lógico)."""
    esc = obtener(session, usuario_id, escenario_id)
    esc.estado = estado.value
    auditar(
        session,
        accion=f"ESCENARIO_{estado.value}",
        entidad="escenario_simulacion",
        entidad_id=esc.id,
        usuario_id=usuario_id,
        ahora=ahora,
        detalle={"estado": estado.value},
    )
    session.commit()
    return esc


def comparar(
    session: Session,
    usuario_id: uuid.UUID,
    moneda: str,
    ids: list[uuid.UUID],
    ahora: datetime,
) -> tuple[
    motor.Metricas,
    modelo.Proyeccion,
    list[tuple[EscenarioSimulacion, motor.ResultadoEscenario]],
    uuid.UUID | None,
]:
    """H0015: base contra escenarios y el recomendado (mayor saldo mínimo proyectado)."""
    if ids:
        escenarios = [obtener(session, usuario_id, i) for i in dict.fromkeys(ids)]
        if any(e.moneda != moneda for e in escenarios):
            raise AppError(422, "MONEDAS_DISTINTAS", mensajes.COMPARACION_MONEDAS)
    else:
        escenarios = [e for e in listar(session, usuario_id, None) if e.moneda == moneda]
    escenarios = escenarios[:MAX_COMPARAR]
    p = base(session, usuario_id, moneda, ahora)
    pares = [(e, calcular(p, e)) for e in escenarios]
    if pares:
        m_base = pares[0][1].base
    else:
        r0 = motor.aplicar(p, [])
        m_base = r0.base
    elegido = motor.recomendar([(str(e.id), r) for e, r in pares])
    return m_base, p, pares, uuid.UUID(elegido) if elegido else None
