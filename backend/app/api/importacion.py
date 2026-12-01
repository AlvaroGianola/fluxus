"""CU-19 (agregado): importar movimientos desde CSV o Excel, en dos pasos y sin estado."""

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, Request, Response, UploadFile

from app.api.deps import ClockDep, MailerDep, SessionDep, UsuarioActual, client_ip
from app.core import mensajes
from app.core.errors import AppError
from app.core.rate_limit import LIMITE_IMPORTAR, limiter
from app.schemas.auth import MensajeOut
from app.schemas.finanzas import FilaImportOut, ImportarOut, LoteOut, VistaImportOut
from app.services import alertas as svc_alertas
from app.services import importacion as svc
from app.services.lectura_archivos import MAX_BYTES

router = APIRouter(tags=["importación"])

ArchivoDep = Annotated[UploadFile, File(description="Planilla .csv o .xlsx")]
CuentaForm = Annotated[uuid.UUID | None, Form()]


def _leer(archivo: UploadFile) -> tuple[str, bytes]:
    # Se lee un byte de más para detectar archivos que superan el límite sin cargarlos enteros.
    contenido = archivo.file.read(MAX_BYTES + 1)
    return archivo.filename or "", contenido


def _vista_out(v: svc.Vista) -> VistaImportOut:
    return VistaImportOut(
        columnas=v.columnas,
        total=len(v.filas),
        validas=v.validas,
        con_error=v.con_error,
        duplicadas=v.duplicadas,
        filas=[
            FilaImportOut(
                numero=f.numero,
                estado=f.estado,
                fecha=f.fecha,
                tipo=str(f.tipo) if f.tipo else None,
                monto=f.monto,
                moneda=f.moneda,
                descripcion=f.descripcion,
                cuenta_alias=f.cuenta.alias if f.cuenta else None,
                categoria_nombre=f.categoria.nombre if f.categoria else None,
                categoria_metodo=f.categoria_metodo,
                errores=f.errores,
                avisos=f.avisos,
            )
            for f in v.filas
        ],
    )


@router.post("/movimientos/importar/previsualizar", response_model=VistaImportOut)
@limiter.limit(LIMITE_IMPORTAR)
def previsualizar(
    request: Request,
    archivo: ArchivoDep,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    cuenta_id: CuentaForm = None,
) -> VistaImportOut:
    nombre, contenido = _leer(archivo)
    vista = svc.previsualizar(
        session,
        usuario_id=usuario.id,
        nombre=nombre,
        contenido=contenido,
        cuenta_defecto_id=cuenta_id,
        ahora=clock.now(),
    )
    return _vista_out(vista)


@router.post("/movimientos/importar", response_model=ImportarOut, status_code=201)
@limiter.limit(LIMITE_IMPORTAR)
def importar(
    request: Request,
    archivo: ArchivoDep,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    mailer: MailerDep,
    filas: Annotated[str, Form(description="Números de fila separados por coma")] = "",
    cuenta_id: CuentaForm = None,
) -> ImportarOut:
    try:
        elegidas = [int(x) for x in filas.split(",") if x.strip()]
    except ValueError as e:
        raise AppError(422, "DATOS_INVALIDOS", mensajes.DATOS_INVALIDOS) from e
    nombre, contenido = _leer(archivo)
    r = svc.importar(
        session,
        usuario_id=usuario.id,
        nombre=nombre,
        contenido=contenido,
        cuenta_defecto_id=cuenta_id,
        filas_elegidas=elegidas,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    respuesta = ImportarOut(
        mensaje=mensajes.IMPORTAR_OK.format(r.cantidad), lote=r.lote, cantidad=r.cantidad
    )
    svc_alertas.reevaluar_seguro(session, usuario.id, clock.now(), mailer)
    return respuesta


@router.get("/movimientos/plantilla", response_class=Response)
def plantilla(usuario: UsuarioActual) -> Response:
    """Planilla de ejemplo (datos ficticios), con el mismo formato que la exportación."""
    return Response(
        content=("﻿" + svc.PLANTILLA).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="fluxus-plantilla-importacion.csv"'},
    )


@router.get("/importaciones", response_model=list[LoteOut])
def lotes(usuario: UsuarioActual, session: SessionDep) -> list[LoteOut]:
    return [
        LoteOut(lote=lt.lote, cantidad=lt.cantidad, creado=lt.creado)
        for lt in svc.listar_lotes(session, usuario.id)
    ]


@router.delete("/importaciones/{lote}", response_model=MensajeOut)
def deshacer(
    request: Request,
    lote: uuid.UUID,
    usuario: UsuarioActual,
    session: SessionDep,
    clock: ClockDep,
    mailer: MailerDep,
) -> MensajeOut:
    n = svc.deshacer(
        session, usuario_id=usuario.id, lote=lote, ahora=clock.now(), ip=client_ip(request)
    )
    respuesta = MensajeOut(mensaje=mensajes.IMPORTAR_DESHECHA.format(n))

    svc_alertas.reevaluar_seguro(session, usuario.id, clock.now(), mailer)
    return respuesta
