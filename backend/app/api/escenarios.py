"""CU-07 — Simular gasto futuro (H0014) y comparar escenarios (H0015).

Ningún endpoint de este módulo registra movimientos reales ni modifica saldos.
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.deps import ClockDep, SessionDep, UsuarioActual
from app.core import mensajes
from app.ml import escenarios as motor
from app.models import EscenarioSimulacion, EstadoEscenario
from app.schemas.auth import MensajeOut
from app.schemas.escenarios import (
    ComparacionOut,
    ComparadoOut,
    EscenarioDetalleOut,
    EscenarioIn,
    EscenarioOut,
    EscenarioPatch,
    EscenariosOut,
    ImpactoMesOut,
    MesSaldoOut,
    MetricasOut,
    Moneda,
    MovimientoSimuladoIn,
    MovimientoSimuladoOut,
    PuntoComparadoOut,
    ResultadoOut,
    SimulacionIn,
    SimulacionOut,
)
from app.services import escenarios as svc

router = APIRouter(tags=["simulador"])


def _metricas(m: motor.Metricas) -> MetricasOut:
    return MetricasOut(
        saldo_minimo=m.saldo_minimo,
        fecha_minimo=m.fecha_minimo,
        saldo_final=m.saldo_final,
        fecha_quiebre=m.fecha_quiebre,
        riesgo=m.riesgo,
    )


def resultado_out(moneda: str, r: motor.ResultadoEscenario) -> ResultadoOut:
    return ResultadoOut(
        moneda=moneda,
        saldo_actual=r.saldo_actual,
        mes_referencia=r.mes_referencia,
        saldo_base_referencia=r.saldo_base_referencia,
        saldo_proyectado=r.saldo_referencia,
        variacion=r.variacion,
        variacion_pct=r.variacion_pct,
        total=r.total,
        riesgo=r.metricas.riesgo,
        mensaje_riesgo=r.mensaje_riesgo,
        escenario=_metricas(r.metricas),
        base=_metricas(r.base),
        meses=[
            ImpactoMesOut(
                mes=m.mes,
                saldo_base=m.saldo_base,
                saldo_escenario=m.saldo_escenario,
                diferencia=m.diferencia,
                movimientos=m.movimientos,
            )
            for m in r.meses
        ],
        serie=[
            PuntoComparadoOut(
                fecha=s.fecha,
                base=b.saldo,
                escenario=s.saldo,
                inferior=s.inferior,
                superior=s.superior,
            )
            for b, s in zip(r.serie_base, r.serie, strict=True)
        ],
        considerados=r.considerados,
        fuera_de_horizonte=r.fuera_de_horizonte,
        horizonte_hasta=motor.fin_horizonte(r.proyeccion),
        parcial=r.parcial,
        mensaje=mensajes.SIMULACION_PARCIAL if r.parcial else None,
        avisos=r.avisos,
        aviso=mensajes.SIMULACION_AVISO,
    )


def escenario_out(e: EscenarioSimulacion) -> EscenarioOut:
    return EscenarioOut(
        id=e.id,
        nombre=e.nombre,
        descripcion=e.descripcion,
        moneda=e.moneda,
        estado=e.estado,
        fecha_creacion=e.fecha_creacion,
        fecha_ejecucion=e.fecha_ejecucion,
        resultado=e.resultado,
        movimientos=[
            MovimientoSimuladoOut(
                id=m.id,
                fecha=m.fecha,
                descripcion=m.descripcion,
                monto=m.monto,
                tipo=m.tipo,
                es_modificacion=m.es_modificacion,
                categoria_id=m.categoria_id,
            )
            for m in e.movimientos
        ],
    )


@router.post("/simulaciones", response_model=SimulacionOut, status_code=201)
def simular(
    datos: SimulacionIn, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> SimulacionOut:
    """CU-07: simula un gasto futuro y guarda el escenario (H0014). No toca datos reales."""
    ahora = clock.now()
    mov = MovimientoSimuladoIn(
        fecha=datos.fecha,
        monto=datos.monto,
        tipo=datos.tipo,
        descripcion=datos.nombre,
        categoria_id=datos.categoria_id,
        cuotas=datos.cuotas,
    )
    esc, r = svc.simular(
        session, usuario.id, nombre=datos.nombre, moneda=datos.moneda, movimiento=mov, ahora=ahora
    )
    return SimulacionOut(escenario=escenario_out(esc), resultado=resultado_out(esc.moneda, r))


EstadoFiltro = Literal["BORRADOR", "EJECUTADO", "ARCHIVADO", "TODOS"]


@router.get("/escenarios", response_model=EscenariosOut)
def listar(
    usuario: UsuarioActual, session: SessionDep, estado: EstadoFiltro | None = None
) -> EscenariosOut:
    return EscenariosOut(items=[escenario_out(e) for e in svc.listar(session, usuario.id, estado)])


@router.post("/escenarios", response_model=EscenarioOut, status_code=201)
def crear(
    datos: EscenarioIn, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> EscenarioOut:
    esc = svc.crear(
        session,
        usuario.id,
        nombre=datos.nombre,
        descripcion=datos.descripcion,
        moneda=datos.moneda,
        movimientos=datos.movimientos,
        modificaciones=datos.modificaciones,
        ahora=clock.now(),
    )
    return escenario_out(esc)


@router.get("/escenarios/comparacion", response_model=ComparacionOut)
def comparar(
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    moneda: Moneda = "ARS",
    ids: Annotated[list[uuid.UUID] | None, Query()] = None,
) -> ComparacionOut:
    """H0015: compara contra la proyección base y recomienda el de mayor saldo mínimo."""
    m_base, p, pares, elegido = svc.comparar(session, usuario.id, moneda, ids or [], clock.now())
    escenarios = [
        ComparadoOut(
            id=e.id,
            nombre=e.nombre,
            estado=e.estado,
            metricas=_metricas(r.metricas),
            diferencia_minimo=r.metricas.saldo_minimo - m_base.saldo_minimo,
            diferencia_final=r.metricas.saldo_final - m_base.saldo_final,
            total=r.total,
            meses=[MesSaldoOut(mes=m.mes, saldo=m.saldo_escenario) for m in r.meses],
            recomendado=e.id == elegido,
        )
        for e, r in pares
    ]
    if elegido is None:
        mensaje = mensajes.COMPARACION_VACIA
    else:
        mejor = next(x for x in escenarios if x.recomendado)
        mensaje = mensajes.COMPARACION_RECOMENDADO.format(
            mejor.nombre, motor._fmt(mejor.metricas.saldo_minimo)
        )
    return ComparacionOut(
        moneda=moneda,
        base=_metricas(m_base),
        base_meses=[MesSaldoOut(mes=m.mes, saldo=m.saldo_final) for m in p.meses],
        escenarios=escenarios,
        recomendado_id=elegido,
        mensaje=mensaje,
        aviso=mensajes.SIMULACION_AVISO,
    )


@router.get("/escenarios/{escenario_id}", response_model=EscenarioDetalleOut)
def obtener(
    escenario_id: uuid.UUID, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> EscenarioDetalleOut:
    ahora = clock.now()
    esc, r = svc.detalle(session, usuario.id, escenario_id, ahora)
    return EscenarioDetalleOut(
        **escenario_out(esc).model_dump(), calculo=resultado_out(esc.moneda, r)
    )


@router.patch("/escenarios/{escenario_id}", response_model=EscenarioOut)
def actualizar(
    escenario_id: uuid.UUID,
    datos: EscenarioPatch,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
) -> EscenarioOut:
    cambios = datos.model_dump(exclude_unset=True)
    # Pydantic ya validó: se pasan los objetos, no los dicts.
    if datos.movimientos is not None:
        cambios["movimientos"] = datos.movimientos
    if datos.modificaciones is not None:
        cambios["modificaciones"] = datos.modificaciones
    esc = svc.actualizar(session, usuario.id, escenario_id, cambios, clock.now())
    return escenario_out(esc)


@router.post("/escenarios/{escenario_id}/ejecutar", response_model=EscenarioDetalleOut)
def ejecutar(
    escenario_id: uuid.UUID, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> EscenarioDetalleOut:
    ahora = clock.now()
    esc, r = svc.ejecutar(session, usuario.id, escenario_id, ahora)
    return EscenarioDetalleOut(
        **escenario_out(esc).model_dump(), calculo=resultado_out(esc.moneda, r)
    )


@router.post("/escenarios/{escenario_id}/archivar", response_model=EscenarioOut)
def archivar(
    escenario_id: uuid.UUID, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> EscenarioOut:
    return escenario_out(
        svc.cambiar_estado(
            session, usuario.id, escenario_id, EstadoEscenario.ARCHIVADO, clock.now()
        )
    )


@router.delete("/escenarios/{escenario_id}", response_model=MensajeOut)
def eliminar(
    escenario_id: uuid.UUID, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> MensajeOut:
    svc.cambiar_estado(session, usuario.id, escenario_id, EstadoEscenario.ELIMINADO, clock.now())
    return MensajeOut(mensaje=mensajes.ESCENARIO_ELIMINADO)
