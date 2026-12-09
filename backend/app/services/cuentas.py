"""Gestión de cuentas (agregada: el TP exige cuentas en CU-01 pero no tiene un CU de alta)."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import exists, select, update
from sqlalchemy.orm import Session

from app.core import mensajes
from app.core.errors import AppError
from app.models import MONEDAS, Cuenta, Movimiento, TipoCuenta, TipoMovimiento
from app.services import cuotas
from app.services.auditoria import auditar

ENTIDAD = "cuenta"


def obtener_propia(
    session: Session, usuario_id: uuid.UUID, cuenta_id: uuid.UUID, *, para_actualizar: bool = False
) -> Cuenta | None:
    """Cuenta del usuario o None (nunca revela cuentas de otros)."""
    q = select(Cuenta).where(Cuenta.id == cuenta_id, Cuenta.usuario_id == usuario_id)
    if para_actualizar:
        q = q.with_for_update()
    return session.scalar(q)


def listar(session: Session, usuario_id: uuid.UUID, *, incluir_archivadas: bool = False):
    q = select(Cuenta).where(Cuenta.usuario_id == usuario_id)
    if not incluir_archivadas:
        q = q.where(Cuenta.activa.is_(True))
    return list(
        session.scalars(q.order_by(Cuenta.es_principal.desc(), Cuenta.creado, Cuenta.alias))
    )


def _marcar_principal(session: Session, cuenta: Cuenta) -> None:
    # Primero se desmarca la anterior (el índice único parcial no admite dos a la vez).
    session.execute(
        update(Cuenta)
        .where(Cuenta.usuario_id == cuenta.usuario_id, Cuenta.id != cuenta.id)
        .values(es_principal=False)
    )
    session.flush()
    cuenta.es_principal = True


def _reasignar_principal(session: Session, usuario_id: uuid.UUID) -> None:
    """Si el usuario se quedó sin principal, la más antigua activa pasa a serlo."""
    hay = session.scalar(
        select(exists().where(Cuenta.usuario_id == usuario_id, Cuenta.es_principal.is_(True)))
    )
    if hay:
        return
    siguiente = session.scalar(
        select(Cuenta)
        .where(Cuenta.usuario_id == usuario_id, Cuenta.activa.is_(True))
        .order_by(Cuenta.creado)
        .limit(1)
    )
    if siguiente is not None:
        siguiente.es_principal = True


def crear(
    session: Session,
    *,
    usuario_id: uuid.UUID,
    alias: str,
    tipo: str,
    moneda: str,
    es_principal: bool,
    saldo_inicial: Decimal | None,
    ahora: datetime,
    ip: str | None,
) -> Cuenta:
    alias = alias.strip()
    if not alias or len(alias) > 100 or tipo not in TipoCuenta.__members__ or moneda not in MONEDAS:
        raise AppError(422, "DATOS_INVALIDOS", mensajes.CUENTA_DATOS_INVALIDOS)
    cuotas.verificar(session, usuario_id, "cuentas")

    primera = not session.scalar(select(exists().where(Cuenta.usuario_id == usuario_id)))
    cuenta = Cuenta(
        usuario_id=usuario_id,
        alias=alias,
        tipo=tipo,
        moneda=moneda,
        es_principal=False,
        activa=True,
        creado=ahora,
    )
    session.add(cuenta)
    session.flush()
    if es_principal or primera:
        _marcar_principal(session, cuenta)

    auditar(
        session,
        accion="CUENTA_CREADA",
        entidad=ENTIDAD,
        entidad_id=cuenta.id,
        usuario_id=usuario_id,
        ahora=ahora,
        ip=ip,
    )
    if saldo_inicial:
        # Import local: movimientos depende de cuentas.
        from app.services import movimientos

        movimientos.registrar(
            session,
            usuario_id=usuario_id,
            tipo=TipoMovimiento.AJUSTE.value,
            cuenta_id=cuenta.id,
            monto=saldo_inicial,
            moneda=moneda,
            descripcion="Saldo inicial",
            categoria_id=None,
            fecha=None,
            confirmar_retroactivo=False,
            ahora=ahora,
            ip=ip,
            commit=False,
        )
    session.commit()
    session.refresh(cuenta)
    return cuenta


def actualizar(
    session: Session,
    *,
    usuario_id: uuid.UUID,
    cuenta_id: uuid.UUID,
    alias: str | None,
    es_principal: bool | None,
    ahora: datetime,
    ip: str | None,
) -> Cuenta:
    cuenta = obtener_propia(session, usuario_id, cuenta_id, para_actualizar=True)
    if cuenta is None or not cuenta.activa:
        raise AppError(404, "CUENTA_NO_ENCONTRADA", mensajes.CUENTA_NO_ENCONTRADA)
    if alias is not None:
        alias = alias.strip()
        if not alias or len(alias) > 100:
            raise AppError(422, "DATOS_INVALIDOS", mensajes.CUENTA_DATOS_INVALIDOS)
        cuenta.alias = alias
    if es_principal is True:
        _marcar_principal(session, cuenta)
    auditar(
        session,
        accion="CUENTA_MODIFICADA",
        entidad=ENTIDAD,
        entidad_id=cuenta.id,
        usuario_id=usuario_id,
        ahora=ahora,
        ip=ip,
    )
    session.commit()
    session.refresh(cuenta)
    return cuenta


def eliminar(
    session: Session,
    *,
    usuario_id: uuid.UUID,
    cuenta_id: uuid.UUID,
    ahora: datetime,
    ip: str | None,
) -> str:
    """Sin movimientos se borra; con movimientos se archiva (si el saldo está en cero)."""
    cuenta = obtener_propia(session, usuario_id, cuenta_id, para_actualizar=True)
    if cuenta is None or not cuenta.activa:
        raise AppError(404, "CUENTA_NO_ENCONTRADA", mensajes.CUENTA_NO_ENCONTRADA)

    tiene_movimientos = session.scalar(select(exists().where(Movimiento.cuenta_id == cuenta.id)))
    if tiene_movimientos:
        if any(s.saldo != 0 for s in cuenta.saldos):
            raise AppError(409, "CUENTA_CON_SALDO", mensajes.CUENTA_CON_SALDO)
        cuenta.activa = False
        cuenta.es_principal = False
        accion, mensaje = "CUENTA_ARCHIVADA", mensajes.CUENTA_ARCHIVADA
    else:
        session.delete(cuenta)
        accion, mensaje = "CUENTA_ELIMINADA", mensajes.CUENTA_ELIMINADA
    session.flush()
    _reasignar_principal(session, usuario_id)
    auditar(
        session,
        accion=accion,
        entidad=ENTIDAD,
        entidad_id=cuenta_id,
        usuario_id=usuario_id,
        ahora=ahora,
        ip=ip,
    )
    session.commit()
    return mensaje
