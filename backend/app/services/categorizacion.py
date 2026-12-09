"""CU-05 — Categorizar gasto (Fase 4).

Orden de decisión (gana el primero que da resultado):
1. Reglas del usuario activas, por prioridad (H0006: "regla manual como alternativa").
2. Historial: el usuario ya categorizó a mano un gasto con la misma descripción.
3. Modelo NLP (TF-IDF + regresión logística) con confianza >= umbral.
4. "Otros" (CU-05 A1).

Una categoría elegida a mano (origen MANUAL) nunca se pisa.
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core import mensajes
from app.core.errors import AppError
from app.ml.categorizador import Modelo, cargar
from app.ml.texto import clave_historial, normalizar
from app.models import (
    Categoria,
    CategorizacionAutomatica,
    Movimiento,
    OrigenCategoria,
    ReglaCategorizacion,
    TipoMovimiento,
)
from app.services import cuotas
from app.services.auditoria import auditar

log = logging.getLogger(__name__)

AUTOMATICOS = (
    OrigenCategoria.REGLA,
    OrigenCategoria.HISTORIAL,
    OrigenCategoria.MODELO,
    OrigenCategoria.OTROS,
)
CONFIANZA_REGLA = Decimal("1.00")
CONFIANZA_HISTORIAL = Decimal("0.95")
MAX_PALABRAS_REGLA = 20


# ------------------------------------------------------------------ modelo
@lru_cache
def get_modelo() -> Modelo | None:
    """Modelo cargado una vez por proceso (None si no hay archivo: todo queda en Otros)."""
    try:
        return cargar(Path(get_settings().modelos_dir))
    except Exception:  # un modelo dañado no debe tirar la API
        log.exception("no se pudo cargar el modelo de categorización")
        return None


def estado_modelo() -> str:
    return "ok" if get_modelo() is not None else "sin_modelo"


# ------------------------------------------------------------------ contexto
@dataclass
class Sugerencia:
    categoria: Categoria
    metodo: OrigenCategoria
    confianza: Decimal
    modelo_utilizado: str


@dataclass
class Contexto:
    """Lo que hace falta para categorizar los gastos de un usuario (se arma una vez)."""

    usuario_id: uuid.UUID
    reglas: list[ReglaCategorizacion]
    historial: dict[str, uuid.UUID]  # clave de descripción -> categoría elegida a mano
    categorias: dict[uuid.UUID, Categoria]
    por_nombre: dict[str, Categoria]
    otros: Categoria
    modelo: Modelo | None = field(default=None)


def armar_contexto(
    session: Session, usuario_id: uuid.UUID, excluir_movimiento: uuid.UUID | None = None
) -> Contexto:
    """`excluir_movimiento`: al recategorizar un gasto, su propia elección anterior no
    cuenta como historial (se está pidiendo una opinión nueva)."""
    categorias = {
        c.id: c
        for c in session.scalars(
            select(Categoria).where(
                or_(Categoria.usuario_id.is_(None), Categoria.usuario_id == usuario_id)
            )
        )
    }
    por_nombre = {c.nombre: c for c in categorias.values() if c.usuario_id is None}
    reglas = list(
        session.scalars(
            select(ReglaCategorizacion)
            .where(ReglaCategorizacion.usuario_id == usuario_id, ReglaCategorizacion.activa)
            .order_by(ReglaCategorizacion.prioridad.desc(), ReglaCategorizacion.creado)
        )
    )
    historial: dict[str, uuid.UUID] = {}
    condiciones = [Movimiento.usuario_id == usuario_id]
    if excluir_movimiento is not None:
        condiciones.append(Movimiento.id != excluir_movimiento)
    # Del más viejo al más nuevo: la corrección más reciente gana.
    for desc, cat_id in session.execute(
        select(Movimiento.descripcion, Movimiento.categoria_id)
        .where(
            *condiciones,
            Movimiento.tipo == TipoMovimiento.GASTO,
            Movimiento.categoria_origen == OrigenCategoria.MANUAL,
            Movimiento.descripcion.is_not(None),
            Movimiento.categoria_id.is_not(None),
        )
        .order_by(Movimiento.actualizado)
    ):
        clave = clave_historial(desc)
        if clave:
            historial[clave] = cat_id
    return Contexto(
        usuario_id=usuario_id,
        reglas=reglas,
        historial=historial,
        categorias=categorias,
        por_nombre=por_nombre,
        otros=por_nombre["Otros"],
        modelo=get_modelo(),
    )


# ------------------------------------------------------------------ reglas
def _cumple(regla: ReglaCategorizacion, texto_normalizado: str, monto: Decimal | None) -> bool:
    c = regla.condiciones or {}
    palabras = [normalizar(p) for p in c.get("palabras", []) if normalizar(p)]
    if not palabras:
        return False
    encontradas = [p in texto_normalizado for p in palabras]
    if not (all(encontradas) if c.get("coincidir") == "todas" else any(encontradas)):
        return False
    if monto is not None:
        if c.get("monto_min") is not None and monto < Decimal(str(c["monto_min"])):
            return False
        if c.get("monto_max") is not None and monto > Decimal(str(c["monto_max"])):
            return False
    return True


# ------------------------------------------------------------------ CU-05
def sugerir(ctx: Contexto, descripcion: str | None, monto: Decimal | None = None) -> Sugerencia:
    """Pasos 2 y 3 del CU-05 (y A1)."""
    texto = normalizar(descripcion)
    if texto:
        for regla in ctx.reglas:
            if _cumple(regla, texto, monto) and regla.categoria_id in ctx.categorias:
                return Sugerencia(
                    ctx.categorias[regla.categoria_id],
                    OrigenCategoria.REGLA,
                    CONFIANZA_REGLA,
                    f"regla:{regla.nombre}"[:100],
                )
        cat_id = ctx.historial.get(clave_historial(descripcion))
        if cat_id in ctx.categorias:
            return Sugerencia(
                ctx.categorias[cat_id],  # type: ignore[index]
                OrigenCategoria.HISTORIAL,
                CONFIANZA_HISTORIAL,
                "historial",
            )
        if ctx.modelo is not None:
            nombre, confianza = ctx.modelo.predecir(descripcion)
            conf = Decimal(str(round(confianza, 2)))
            if confianza >= get_settings().nlp_umbral and nombre in ctx.por_nombre:
                return Sugerencia(
                    ctx.por_nombre[nombre], OrigenCategoria.MODELO, conf, ctx.modelo.version[:100]
                )
            return Sugerencia(ctx.otros, OrigenCategoria.OTROS, conf, ctx.modelo.version[:100])
    return Sugerencia(ctx.otros, OrigenCategoria.OTROS, Decimal("0.00"), "sin-datos")


def aplicar(session: Session, mov: Movimiento, s: Sugerencia, ahora: datetime) -> None:
    """Paso 4: persiste la categoría y registra la sugerencia (Tabla 7)."""
    mov.categoria_id = s.categoria.id
    mov.categoria_origen = s.metodo.value
    mov.categoria_confianza = s.confianza
    session.add(
        CategorizacionAutomatica(
            movimiento_id=mov.id,
            categoria_sugerida_id=s.categoria.id,
            confianza=s.confianza,
            modelo_utilizado=s.modelo_utilizado,
            metodo=s.metodo.value,
            corregida=False,
            fecha=ahora,
        )
    )


def marcar_corregida(session: Session, mov: Movimiento) -> None:
    """El usuario cambió a mano una categoría automática: cuenta para la precisión real."""
    if mov.categoria_origen in AUTOMATICOS:
        session.execute(
            update(CategorizacionAutomatica)
            .where(
                CategorizacionAutomatica.movimiento_id == mov.id,
                CategorizacionAutomatica.categoria_sugerida_id == mov.categoria_id,
            )
            .values(corregida=True)
        )


def recategorizar(session: Session, usuario_id: uuid.UUID, ahora: datetime, ip: str | None) -> int:
    """Vuelve a evaluar los gastos SIN categoría manual. Devuelve cuántos cambiaron."""
    ctx = armar_contexto(session, usuario_id)
    cambiados = 0
    for mov in session.scalars(
        select(Movimiento).where(
            Movimiento.usuario_id == usuario_id,
            Movimiento.tipo == TipoMovimiento.GASTO,
            or_(
                Movimiento.categoria_origen.is_(None),
                Movimiento.categoria_origen != OrigenCategoria.MANUAL,
            ),
        )
    ):
        s = sugerir(ctx, mov.descripcion, mov.monto)
        if s.categoria.id != mov.categoria_id or s.metodo.value != mov.categoria_origen:
            if s.categoria.id != mov.categoria_id:
                cambiados += 1
            aplicar(session, mov, s, ahora)
    auditar(
        session,
        accion="RECATEGORIZACION",
        entidad="categorizacion",
        usuario_id=usuario_id,
        ahora=ahora,
        ip=ip,
        detalle={"cantidad": cambiados},
    )
    session.commit()
    return cambiados


# ------------------------------------------------------------------ reglas (CRUD)
def _validar_condiciones(cond: dict[str, Any]) -> dict[str, Any]:
    error = AppError(422, "DATOS_INVALIDOS", mensajes.REGLA_DATOS_INVALIDOS)
    palabras = [str(p).strip() for p in cond.get("palabras", []) if str(p).strip()]
    if not palabras or len(palabras) > MAX_PALABRAS_REGLA or any(len(p) > 50 for p in palabras):
        raise error
    coincidir = cond.get("coincidir", "alguna")
    if coincidir not in ("alguna", "todas"):
        raise error
    limpio: dict[str, Any] = {"palabras": palabras, "coincidir": coincidir}
    for k in ("monto_min", "monto_max"):
        v = cond.get(k)
        if v in (None, ""):
            limpio[k] = None
            continue
        try:
            d = Decimal(str(v).replace(",", "."))
        except InvalidOperation:
            raise error from None
        if d < 0:
            raise error
        limpio[k] = str(d.quantize(Decimal("0.01")))
    if (
        limpio["monto_min"]
        and limpio["monto_max"]
        and Decimal(limpio["monto_min"]) > Decimal(limpio["monto_max"])
    ):
        raise error
    return limpio


def _categoria_valida(session: Session, usuario_id: uuid.UUID, categoria_id: uuid.UUID) -> None:
    ok = session.scalar(
        select(func.count())
        .select_from(Categoria)
        .where(
            Categoria.id == categoria_id,
            or_(Categoria.usuario_id.is_(None), Categoria.usuario_id == usuario_id),
        )
    )
    if not ok:
        raise AppError(422, "DATOS_INVALIDOS", mensajes.REGLA_DATOS_INVALIDOS)


def listar_reglas(session: Session, usuario_id: uuid.UUID) -> list[ReglaCategorizacion]:
    return list(
        session.scalars(
            select(ReglaCategorizacion)
            .where(ReglaCategorizacion.usuario_id == usuario_id)
            .order_by(ReglaCategorizacion.prioridad.desc(), ReglaCategorizacion.creado)
        )
    )


def _regla_propia(session: Session, usuario_id: uuid.UUID, regla_id: uuid.UUID):
    r = session.scalar(
        select(ReglaCategorizacion).where(
            ReglaCategorizacion.id == regla_id, ReglaCategorizacion.usuario_id == usuario_id
        )
    )
    if r is None:
        raise AppError(404, "REGLA_NO_ENCONTRADA", mensajes.REGLA_NO_ENCONTRADA)
    return r


def crear_regla(
    session: Session,
    *,
    usuario_id: uuid.UUID,
    nombre: str,
    descripcion: str | None,
    condiciones: dict[str, Any],
    categoria_id: uuid.UUID,
    prioridad: int,
    activa: bool,
    ahora: datetime,
    ip: str | None,
) -> ReglaCategorizacion:
    nombre = nombre.strip()
    if not nombre or len(nombre) > 100 or not (0 <= prioridad <= 1000):
        raise AppError(422, "DATOS_INVALIDOS", mensajes.REGLA_DATOS_INVALIDOS)
    _categoria_valida(session, usuario_id, categoria_id)
    cuotas.verificar(session, usuario_id, "reglas")
    regla = ReglaCategorizacion(
        usuario_id=usuario_id,
        nombre=nombre,
        descripcion=(descripcion or "").strip() or None,
        condiciones=_validar_condiciones(condiciones),
        categoria_id=categoria_id,
        prioridad=prioridad,
        activa=activa,
        creado=ahora,
    )
    session.add(regla)
    session.flush()
    auditar(
        session,
        accion="REGLA_CREADA",
        entidad="regla_categorizacion",
        entidad_id=regla.id,
        usuario_id=usuario_id,
        ahora=ahora,
        ip=ip,
    )
    session.commit()
    session.refresh(regla)
    return regla


def actualizar_regla(
    session: Session,
    *,
    usuario_id: uuid.UUID,
    regla_id: uuid.UUID,
    cambios: dict[str, Any],
    ahora: datetime,
    ip: str | None,
) -> ReglaCategorizacion:
    regla = _regla_propia(session, usuario_id, regla_id)
    error = AppError(422, "DATOS_INVALIDOS", mensajes.REGLA_DATOS_INVALIDOS)
    if "nombre" in cambios:
        nombre = (cambios["nombre"] or "").strip()
        if not nombre or len(nombre) > 100:
            raise error
        regla.nombre = nombre
    if "descripcion" in cambios:
        regla.descripcion = (cambios["descripcion"] or "").strip() or None
    if "condiciones" in cambios:
        regla.condiciones = _validar_condiciones(cambios["condiciones"] or {})
    if "categoria_id" in cambios:
        _categoria_valida(session, usuario_id, cambios["categoria_id"])
        regla.categoria_id = cambios["categoria_id"]
    if "prioridad" in cambios:
        if not (0 <= int(cambios["prioridad"]) <= 1000):
            raise error
        regla.prioridad = int(cambios["prioridad"])
    if "activa" in cambios:
        regla.activa = bool(cambios["activa"])
    auditar(
        session,
        accion="REGLA_MODIFICADA",
        entidad="regla_categorizacion",
        entidad_id=regla.id,
        usuario_id=usuario_id,
        ahora=ahora,
        ip=ip,
    )
    session.commit()
    session.refresh(regla)
    return regla


def eliminar_regla(
    session: Session, *, usuario_id: uuid.UUID, regla_id: uuid.UUID, ahora: datetime, ip: str | None
) -> None:
    regla = _regla_propia(session, usuario_id, regla_id)
    session.delete(regla)
    auditar(
        session,
        accion="REGLA_ELIMINADA",
        entidad="regla_categorizacion",
        entidad_id=regla_id,
        usuario_id=usuario_id,
        ahora=ahora,
        ip=ip,
    )
    session.commit()


# ------------------------------------------------------------------ métricas (H0008)
def metricas(session: Session, usuario_id: uuid.UUID) -> dict[str, Any]:
    modelo = get_modelo()
    por_origen = dict(
        session.execute(
            select(Movimiento.categoria_origen, func.count())
            .where(Movimiento.usuario_id == usuario_id, Movimiento.tipo == TipoMovimiento.GASTO)
            .group_by(Movimiento.categoria_origen)
        ).all()
    )
    total_gastos = sum(por_origen.values())
    automaticos = sum(por_origen.get(o.value, 0) for o in AUTOMATICOS if o != OrigenCategoria.OTROS)

    # Precisión observada: sugerencias del modelo (o reglas/historial) que el usuario NO
    # corrigió, sobre las que llegaron a mostrarse (última sugerencia de cada gasto vigente).
    evaluadas, corregidas = session.execute(
        select(
            func.count(),
            func.count().filter(CategorizacionAutomatica.corregida.is_(True)),
        )
        .select_from(CategorizacionAutomatica)
        .join(Movimiento, Movimiento.id == CategorizacionAutomatica.movimiento_id)
        .where(
            Movimiento.usuario_id == usuario_id,
            CategorizacionAutomatica.metodo != OrigenCategoria.OTROS,
        )
    ).one()
    return {
        "modelo": {
            "estado": "ok" if modelo else "sin_modelo",
            "version": modelo.version if modelo else None,
            "entrenado": modelo.entrenado if modelo else None,
            "umbral": get_settings().nlp_umbral,
            "precision_no_vistos": (
                modelo.metricas["prueba_no_vistos"]["precision_con_umbral"] if modelo else None
            ),
            "precision_vistos": (
                modelo.metricas["prueba_vistos"]["precision_con_umbral"] if modelo else None
            ),
        },
        "uso": {
            "gastos": total_gastos,
            "por_origen": {o.value: por_origen.get(o.value, 0) for o in OrigenCategoria},
            "automaticos": automaticos,
            "sugerencias_evaluadas": evaluadas,
            "sugerencias_corregidas": corregidas,
            "precision_observada": (round(1 - corregidas / evaluadas, 4) if evaluadas else None),
        },
    }
