"""Movimientos (CU-01/02/03/14 y baja), histórico (CU-11) y balances (CU-10)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status

from app.api.deps import ClockDep, MailerDep, SessionDep, UsuarioActual, client_ip
from app.core import mensajes
from app.core.errors import AppError
from app.core.tiempo import a_local
from app.models import MONEDAS, Movimiento
from app.schemas.auth import MensajeOut
from app.schemas.finanzas import (
    BalanceCuentaOut,
    BalanceOut,
    CategoriaGastoOut,
    FiltrosBase,
    FiltrosQuery,
    HistoricoOut,
    MovimientoIn,
    MovimientoOut,
    MovimientoPatch,
    MovimientoRespuesta,
    PuntoSaldoOut,
    RegistroMovimientoOut,
    ResumenOut,
    SaldoOut,
    TotalesOut,
)
from app.services import alertas as svc_alertas
from app.services import balances as svc_balances
from app.services import movimientos as svc
from app.services import resumen as svc_resumen
from app.services.exportar import generar_csv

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
        categoria_origen=m.categoria_origen,
        categoria_confianza=m.categoria_confianza,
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
    mailer: MailerDep,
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
    respuesta = RegistroMovimientoOut(
        mensaje=r.mensaje,
        advertencia=r.advertencia,
        saldo_resultante=r.saldo_resultante,
        movimiento=movimiento_out(r.movimiento),
    )
    svc_alertas.reevaluar_seguro(session, usuario.id, clock.now(), mailer)
    return respuesta


def _filtros(q: FiltrosBase) -> svc.Filtros:
    return svc.Filtros(
        desde=q.desde,
        hasta=q.hasta,
        tipo=q.tipo.upper() if q.tipo else None,
        cuenta_id=q.cuenta_id,
        categoria_id=q.categoria_id,
        moneda=q.moneda.upper() if q.moneda else None,
        q=q.q,
    )


@router.get("/movimientos", response_model=HistoricoOut)
def historico(
    usuario: UsuarioActual, session: SessionDep, q: Annotated[FiltrosQuery, Query()]
) -> HistoricoOut:
    items, total, totales = svc.historico(
        session, usuario.id, _filtros(q), limite=q.limite, desplazamiento=q.desplazamiento
    )
    return HistoricoOut(
        items=[movimiento_out(m) for m in items],
        total=total,
        limite=q.limite,
        desplazamiento=q.desplazamiento,
        totales=[
            TotalesOut(moneda=t.moneda, ingresos=t.ingresos, gastos=t.gastos, neto=t.neto)
            for t in totales
        ],
        mensaje=None if total else mensajes.HISTORICO_SIN_RESULTADOS,
    )


# Declarada antes de /movimientos/{movimiento_id} para que "exportar" no se tome como id.
@router.get("/movimientos/exportar", response_class=Response)
def exportar(
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    q: Annotated[FiltrosBase, Query()],
) -> Response:
    """Histórico filtrado en CSV (separador ';' y coma decimal, para Excel en es-AR)."""
    contenido = generar_csv(svc.para_exportar(session, usuario.id, _filtros(q)))
    nombre = f"fluxus-movimientos-{a_local(clock.now()):%Y%m%d}.csv"
    return Response(
        content=contenido.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.get("/resumen", response_model=ResumenOut)
def resumen(
    usuario: UsuarioActual, session: SessionDep, clock: ClockDep, moneda: str = "ARS"
) -> ResumenOut:
    """Datos del dashboard en una moneda (CU-10 y parte de CU-08)."""
    moneda = moneda.upper()
    if moneda not in MONEDAS:
        raise AppError(422, "DATOS_INVALIDOS", mensajes.DATOS_INVALIDOS)
    r = svc_resumen.consultar(session, usuario.id, moneda, clock.now())
    return ResumenOut(
        moneda=r.moneda,
        monedas=r.monedas,
        saldo_actual=r.saldo_actual,
        ingresos_mes=r.ingresos_mes,
        gastos_mes=r.gastos_mes,
        neto_mes=r.neto_mes,
        gastos_por_categoria=[
            CategoriaGastoOut(
                categoria_id=c.categoria_id,
                nombre=c.nombre,
                color=c.color,
                total=c.total,
                porcentaje=c.porcentaje,
            )
            for c in r.gastos_por_categoria
        ],
        evolucion=[PuntoSaldoOut(fecha=p.fecha, saldo=p.saldo) for p in r.evolucion],
        recientes=[movimiento_out(m) for m in r.recientes],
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
    mailer: MailerDep,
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
    respuesta = MovimientoRespuesta(mensaje=mensajes.MODIFICAR_OK, movimiento=movimiento_out(mov))
    svc_alertas.reevaluar_seguro(session, usuario.id, clock.now(), mailer)
    return respuesta


@router.delete("/movimientos/{movimiento_id}", response_model=MensajeOut)
def eliminar(
    request: Request,
    movimiento_id: uuid.UUID,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    mailer: MailerDep,
) -> MensajeOut:
    svc.eliminar(
        session,
        usuario_id=usuario.id,
        movimiento_id=movimiento_id,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    respuesta = MensajeOut(mensaje=mensajes.ELIMINAR_OK)
    svc_alertas.reevaluar_seguro(session, usuario.id, clock.now(), mailer)
    return respuesta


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
