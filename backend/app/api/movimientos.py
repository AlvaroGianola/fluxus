"""Movimientos (CU-01/02/03/14 y baja), histórico (CU-11) y balances (CU-10)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from app.api.deps import ClockDep, SessionDep, UsuarioActual, client_ip
from app.core import mensajes
from app.models import Movimiento
from app.schemas.auth import MensajeOut
from app.schemas.finanzas import (
    BalanceCuentaOut,
    BalanceOut,
    FiltrosQuery,
    HistoricoOut,
    MovimientoIn,
    MovimientoOut,
    MovimientoPatch,
    MovimientoRespuesta,
    RegistroMovimientoOut,
    SaldoOut,
)
from app.services import balances as svc_balances
from app.services import movimientos as svc

router = APIRouter(tags=["movimientos"])


def movimiento_out(m: Movimiento) -> MovimientoOut:
    return MovimientoOut(
        id=m.id,
        tipo=m.tipo,
        monto=m.monto,
        moneda=m.moneda,
        fecha=m.fecha,
        descripcion=m.descripcion,
        cuenta_id=m.cuenta_id,
        cuenta_alias=m.cuenta.alias,
        categoria_id=m.categoria_id,
        categoria_nombre=m.categoria.nombre if m.categoria else None,
        origen=m.origen,
        estado=m.estado,
        creado=m.creado,
        actualizado=m.actualizado,
    )


@router.post(
    "/movimientos", status_code=status.HTTP_201_CREATED, response_model=RegistroMovimientoOut
)
def registrar(
    request: Request,
    datos: MovimientoIn,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
) -> RegistroMovimientoOut:
    r = svc.registrar(
        session,
        usuario_id=usuario.id,
        tipo=datos.tipo.upper(),
        cuenta_id=datos.cuenta_id,
        monto=datos.monto,
        moneda=datos.moneda,
        descripcion=datos.descripcion,
        categoria_id=datos.categoria_id,
        fecha=datos.fecha,
        confirmar_retroactivo=datos.confirmar_retroactivo,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    session.refresh(r.movimiento)
    return RegistroMovimientoOut(
        mensaje=r.mensaje,
        advertencia=r.advertencia,
        saldo_resultante=r.saldo_resultante,
        movimiento=movimiento_out(r.movimiento),
    )


@router.get("/movimientos", response_model=HistoricoOut)
def historico(
    usuario: UsuarioActual, session: SessionDep, q: Annotated[FiltrosQuery, Query()]
) -> HistoricoOut:
    items, total = svc.historico(
        session,
        usuario.id,
        svc.Filtros(
            desde=q.desde,
            hasta=q.hasta,
            tipo=q.tipo.upper() if q.tipo else None,
            cuenta_id=q.cuenta_id,
            categoria_id=q.categoria_id,
        ),
        limite=q.limite,
        desplazamiento=q.desplazamiento,
    )
    return HistoricoOut(
        items=[movimiento_out(m) for m in items],
        total=total,
        limite=q.limite,
        desplazamiento=q.desplazamiento,
        mensaje=None if total else mensajes.HISTORICO_SIN_RESULTADOS,
    )


@router.get("/movimientos/{movimiento_id}", response_model=MovimientoOut)
def obtener(movimiento_id: uuid.UUID, usuario: UsuarioActual, session: SessionDep) -> MovimientoOut:
    return movimiento_out(svc.obtener(session, usuario.id, movimiento_id))


@router.patch("/movimientos/{movimiento_id}", response_model=MovimientoRespuesta)
def modificar(
    request: Request,
    movimiento_id: uuid.UUID,
    datos: MovimientoPatch,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
) -> MovimientoRespuesta:
    cambios = datos.model_dump(exclude_unset=True)
    if "tipo" in cambios and cambios["tipo"]:
        cambios["tipo"] = cambios["tipo"].upper()
    mov = svc.modificar(
        session,
        usuario_id=usuario.id,
        movimiento_id=movimiento_id,
        cambios=cambios,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    return MovimientoRespuesta(mensaje=mensajes.MODIFICAR_OK, movimiento=movimiento_out(mov))


@router.delete("/movimientos/{movimiento_id}", response_model=MensajeOut)
def eliminar(
    request: Request,
    movimiento_id: uuid.UUID,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
) -> MensajeOut:
    svc.eliminar(
        session,
        usuario_id=usuario.id,
        movimiento_id=movimiento_id,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    return MensajeOut(mensaje=mensajes.ELIMINAR_OK)


@router.get("/balances", response_model=BalanceOut)
def balances(usuario: UsuarioActual, session: SessionDep) -> BalanceOut:
    b = svc_balances.consultar(session, usuario.id)
    return BalanceOut(
        por_moneda=[SaldoOut(moneda=s.moneda, saldo=s.saldo) for s in b.por_moneda],
        por_cuenta=[
            BalanceCuentaOut(
                cuenta_id=bc.cuenta.id,
                alias=bc.cuenta.alias,
                tipo=bc.cuenta.tipo,
                es_principal=bc.cuenta.es_principal,
                saldos=[SaldoOut(moneda=s.moneda, saldo=s.saldo) for s in bc.saldos],
            )
            for bc in b.por_cuenta
        ],
    )
