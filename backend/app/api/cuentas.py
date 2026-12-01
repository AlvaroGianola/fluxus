"""Cuentas (gestión agregada) y categorías."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Request, status
from sqlalchemy import or_, select

from app.api.deps import ClockDep, MailerDep, SessionDep, UsuarioActual, client_ip
from app.core import mensajes
from app.models import Categoria, Cuenta
from app.schemas.auth import MensajeOut
from app.schemas.finanzas import (
    CategoriaOut,
    CuentaIn,
    CuentaOut,
    CuentaPatch,
    CuentaRespuesta,
    SaldoOut,
)
from app.services import alertas as svc_alertas
from app.services import cuentas as svc
from app.services.balances import saldos_de
from app.services.movimientos import parse_monto

router = APIRouter(tags=["cuentas"])


def cuenta_out(cuenta: Cuenta) -> CuentaOut:
    return CuentaOut(
        id=cuenta.id,
        alias=cuenta.alias,
        tipo=cuenta.tipo,
        moneda=cuenta.moneda,
        es_principal=cuenta.es_principal,
        activa=cuenta.activa,
        saldos=[SaldoOut(moneda=s.moneda, saldo=s.saldo) for s in saldos_de(cuenta)],
    )


@router.get("/cuentas", response_model=list[CuentaOut])
def listar(
    usuario: UsuarioActual, session: SessionDep, incluir_archivadas: bool = False
) -> list[CuentaOut]:
    return [
        cuenta_out(c)
        for c in svc.listar(session, usuario.id, incluir_archivadas=incluir_archivadas)
    ]


@router.post("/cuentas", status_code=status.HTTP_201_CREATED, response_model=CuentaRespuesta)
def crear(
    request: Request,
    datos: CuentaIn,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    mailer: MailerDep,
) -> CuentaRespuesta:
    saldo: Decimal | None = None
    if datos.saldo_inicial not in (None, "", 0):
        saldo = parse_monto(datos.saldo_inicial, permitir_negativo=True)
    cuenta = svc.crear(
        session,
        usuario_id=usuario.id,
        alias=datos.alias,
        tipo=datos.tipo.upper(),
        moneda=datos.moneda.upper(),
        es_principal=datos.es_principal,
        saldo_inicial=saldo,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    respuesta = CuentaRespuesta(mensaje=mensajes.CUENTA_CREADA, cuenta=cuenta_out(cuenta))
    svc_alertas.reevaluar_seguro(session, usuario.id, clock.now(), mailer)
    return respuesta


@router.patch("/cuentas/{cuenta_id}", response_model=CuentaRespuesta)
def actualizar(
    request: Request,
    cuenta_id: uuid.UUID,
    datos: CuentaPatch,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
) -> CuentaRespuesta:
    cuenta = svc.actualizar(
        session,
        usuario_id=usuario.id,
        cuenta_id=cuenta_id,
        alias=datos.alias,
        es_principal=datos.es_principal,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    return CuentaRespuesta(mensaje=mensajes.CUENTA_ACTUALIZADA, cuenta=cuenta_out(cuenta))


@router.delete("/cuentas/{cuenta_id}", response_model=MensajeOut)
def eliminar(
    request: Request,
    cuenta_id: uuid.UUID,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    mailer: MailerDep,
) -> MensajeOut:
    mensaje = svc.eliminar(
        session,
        usuario_id=usuario.id,
        cuenta_id=cuenta_id,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    respuesta = MensajeOut(mensaje=mensaje)
    svc_alertas.reevaluar_seguro(session, usuario.id, clock.now(), mailer)
    return respuesta


@router.get("/categorias", response_model=list[CategoriaOut])
def categorias(usuario: UsuarioActual, session: SessionDep) -> list[CategoriaOut]:
    filas = session.scalars(
        select(Categoria)
        .where(or_(Categoria.usuario_id.is_(None), Categoria.usuario_id == usuario.id))
        .order_by(Categoria.nombre == "Otros", Categoria.nombre)
    )
    return [CategoriaOut.model_validate(c) for c in filas]
