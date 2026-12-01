"""CU-07 — Simular gasto futuro (H0014) y comparar escenarios (H0015). Funciones puras.

Cómo se calcula (ver ADR-0016):
- La proyección base sale de `app.ml.proyeccion.proyectar()` (CU-07 paso 5: incluye CU-09).
- Los movimientos simulados **no** se mezclan con el historial: eso cambiaría la regresión
  y la detección de recurrentes. Se aplican sobre la serie diaria ya proyectada: cada día
  suma el acumulado de los movimientos simulados hasta esa fecha.
- De la serie resultante salen el saldo al cierre de cada mes, el saldo mínimo, la fecha de
  quiebre y el nivel de riesgo.
- H0015: entre varios escenarios se recomienda el de **mayor saldo mínimo proyectado**; si
  empatan, el de mayor saldo al final del horizonte. La base es la referencia, no compite.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.ml.proyeccion import CENTAVO, MesProyectado, Proyeccion, PuntoDiario, clave_mes

EGRESO = "EGRESO"
INGRESO = "INGRESO"
TIPOS = (EGRESO, INGRESO)

RIESGO_ALTO = "ALTO"
RIESGO_MEDIO = "MEDIO"
RIESGO_BAJO = "BAJO"

FRACCION_COLCHON = Decimal("0.25")  # colchón: ¼ del gasto mensual promedio
FRACCION_COLCHON_SIN_GASTO = Decimal("0.10")  # sin historial de gasto: 10 % del saldo


@dataclass(frozen=True)
class MovimientoSimulado:
    fecha: date
    monto: Decimal  # siempre positivo
    tipo: str  # EGRESO | INGRESO
    descripcion: str = ""
    es_modificacion: bool = False  # cambio de un compromiso recurrente (diferencia mensual)

    @property
    def impacto(self) -> Decimal:
        return self.monto if self.tipo == INGRESO else -self.monto


@dataclass
class ImpactoMes:
    mes: str
    saldo_base: Decimal
    saldo_escenario: Decimal
    movimientos: Decimal  # suma con signo de los movimientos simulados de ese mes

    @property
    def diferencia(self) -> Decimal:
        return self.saldo_escenario - self.saldo_base


@dataclass
class Metricas:
    """Lo que se compara entre escenarios (y contra la base)."""

    saldo_minimo: Decimal
    fecha_minimo: date
    saldo_final: Decimal  # al cierre del horizonte
    fecha_quiebre: date | None
    riesgo: str


@dataclass
class ResultadoEscenario:
    hoy: date
    saldo_actual: Decimal
    mes_referencia: str  # mes del último movimiento simulado (o este mes)
    saldo_base_referencia: Decimal
    saldo_referencia: Decimal  # "saldo proyectado luego del gasto"
    total: Decimal  # suma con signo de los movimientos que entran en el horizonte
    metricas: Metricas
    base: Metricas
    mensaje_riesgo: str
    meses: list[ImpactoMes]
    serie: list[PuntoDiario]
    serie_base: list[PuntoDiario]
    proyeccion: Proyeccion  # la proyección simulada completa
    considerados: int = 0
    fuera_de_horizonte: int = 0
    parcial: bool = False
    avisos: list[str] = field(default_factory=list)

    @property
    def variacion(self) -> Decimal:
        return self.saldo_referencia - self.saldo_base_referencia

    @property
    def variacion_pct(self) -> Decimal | None:
        if self.saldo_base_referencia == 0:
            return None
        return (self.variacion / abs(self.saldo_base_referencia) * 100).quantize(CENTAVO)


def fin_horizonte(base: Proyeccion) -> date:
    return base.serie[-1].fecha if base.serie else base.hoy


def en_horizonte(base: Proyeccion, fecha: date) -> bool:
    """CU-07: la fecha estimada debe ser posterior a hoy (y dentro de lo proyectado)."""
    return base.hoy < fecha <= fin_horizonte(base)


def _colchon(base: Proyeccion) -> Decimal:
    if base.gasto_mensual_promedio > 0:
        return (base.gasto_mensual_promedio * FRACCION_COLCHON).quantize(CENTAVO)
    return (max(base.saldo_actual, Decimal("0")) * FRACCION_COLCHON_SIN_GASTO).quantize(CENTAVO)


def _minimo(p: Proyeccion) -> tuple[Decimal, date]:
    saldo, fecha = p.saldo_actual, p.hoy
    for x in p.serie:
        if x.saldo < saldo:
            saldo, fecha = x.saldo, x.fecha
    return saldo, fecha


def nivel_riesgo(p: Proyeccion, colchon: Decimal, neto_mensual: Decimal) -> str:
    """ALTO si el saldo llega a 0 en el horizonte; MEDIO si baja del colchón o el neto
    mensual es negativo; BAJO en otro caso (mismos criterios que las alertas, ADR-0015)."""
    saldo_min, _ = _minimo(p)
    if saldo_min <= 0:
        return RIESGO_ALTO
    if saldo_min < colchon or (neto_mensual < 0 and p.meses_historial > 0):
        return RIESGO_MEDIO
    return RIESGO_BAJO


def metricas(p: Proyeccion, colchon: Decimal, neto_mensual: Decimal) -> Metricas:
    saldo_min, fecha_min = _minimo(p)
    return Metricas(
        saldo_minimo=saldo_min,
        fecha_minimo=fecha_min,
        saldo_final=p.serie[-1].saldo if p.serie else p.saldo_actual,
        fecha_quiebre=p.fecha_quiebre,
        riesgo=nivel_riesgo(p, colchon, neto_mensual),
    )


def _fmt(valor: Decimal) -> str:
    s = f"{float(valor):,.2f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def _mensaje(riesgo: str, m: Metricas, es_compra: bool, colchon: Decimal) -> str:
    if riesgo == RIESGO_ALTO:
        if m.fecha_quiebre is not None:
            return (
                "Riesgo alto: con este escenario tu saldo llegaría a cero el "
                f"{m.fecha_quiebre:%d/%m/%Y}. Conviene postergarlo o buscar financiación."
            )
        return "Riesgo alto: con este escenario tu saldo quedaría en cero o negativo."
    if riesgo == RIESGO_MEDIO:
        return (
            f"Atención: tu saldo mínimo proyectado sería de $ {_fmt(m.saldo_minimo)} el "
            f"{m.fecha_minimo:%d/%m/%Y}, por debajo del colchón recomendado "
            f"($ {_fmt(colchon)}) o con un neto mensual negativo."
        )
    if es_compra:
        return "Esta compra es segura. Tu flujo de caja permanecerá saludable."
    return "Este escenario es seguro. Tu flujo de caja permanecerá saludable."


def aplicar(base: Proyeccion, movimientos: Iterable[MovimientoSimulado]) -> ResultadoEscenario:
    """Aplica los movimientos simulados sobre la proyección base, sin modificarla.

    Los movimientos con fecha ≤ hoy o posterior al horizonte no se consideran (se cuentan
    en `fuera_de_horizonte`).
    """
    movs = list(movimientos)
    dentro = sorted((m for m in movs if en_horizonte(base, m.fecha)), key=lambda m: m.fecha)
    fuera = len(movs) - len(dentro)

    # --- serie diaria simulada ---
    serie: list[PuntoDiario] = []
    acumulado = Decimal("0")
    i = 0
    for x in base.serie:
        while i < len(dentro) and dentro[i].fecha <= x.fecha:
            acumulado += dentro[i].impacto
            i += 1
        serie.append(
            PuntoDiario(
                x.fecha, x.saldo + acumulado, x.inferior + acumulado, x.superior + acumulado
            )
        )

    def acumulado_hasta(d: date, inclusive: bool = True) -> Decimal:
        return sum(
            (m.impacto for m in dentro if (m.fecha <= d if inclusive else m.fecha < d)),
            Decimal("0"),
        )

    # --- cierre de cada mes ---
    meses: list[MesProyectado] = []
    impacto_mes: list[ImpactoMes] = []
    for m in base.meses:
        anio, mes = int(m.mes[:4]), int(m.mes[5:])
        primero = date(anio, mes, 1)
        delta_ini = acumulado_hasta(primero, inclusive=False)
        en_mes = sum((x.impacto for x in dentro if clave_mes(x.fecha) == m.mes), Decimal("0"))
        delta_fin = delta_ini + en_mes
        meses.append(
            MesProyectado(
                mes=m.mes,
                saldo_inicial=m.saldo_inicial + delta_ini,
                saldo_final=m.saldo_final + delta_fin,
                inferior=m.inferior + delta_fin,
                superior=m.superior + delta_fin,
            )
        )
        impacto_mes.append(ImpactoMes(m.mes, m.saldo_final, m.saldo_final + delta_fin, en_mes))

    quiebre = (
        base.hoy if base.saldo_actual <= 0 else next((p.fecha for p in serie if p.saldo <= 0), None)
    )
    # Cambio persistente del neto mensual: las modificaciones de compromisos recurrentes
    # del último mes del horizonte (las cuotas y los gastos únicos son transitorios).
    ultimo_mes = base.meses[-1].mes if base.meses else clave_mes(base.hoy)
    cambio_mensual = sum(
        (m.impacto for m in dentro if m.es_modificacion and clave_mes(m.fecha) == ultimo_mes),
        Decimal("0"),
    )
    simulada = Proyeccion(
        hoy=base.hoy,
        saldo_actual=base.saldo_actual,
        meses=meses,
        serie=serie,
        recurrentes=base.recurrentes,
        meses_historial=base.meses_historial,
        parcial=base.parcial,
        confianza=base.confianza,
        fecha_quiebre=quiebre,
        neto_variable_mensual=base.neto_variable_mensual,
        neto_recurrente_mensual=base.neto_recurrente_mensual + cambio_mensual,
        pendiente_variable=base.pendiente_variable,
        deficits_consecutivos=base.deficits_consecutivos,
        netos_mensuales=base.netos_mensuales,
        gasto_mensual_promedio=base.gasto_mensual_promedio,
    )

    colchon = _colchon(base)
    neto_base = base.neto_variable_mensual + base.neto_recurrente_mensual
    m_base = metricas(base, colchon, neto_base)
    m_esc = metricas(simulada, colchon, neto_base + cambio_mensual)
    total = sum((m.impacto for m in dentro), Decimal("0"))

    # "Saldo proyectado luego del gasto": cierre del mes del último movimiento simulado.
    ref = clave_mes(dentro[-1].fecha) if dentro else (base.meses[0].mes if base.meses else "")
    idx = next((k for k, x in enumerate(impacto_mes) if x.mes == ref), 0)
    if impacto_mes:
        saldo_base_ref = impacto_mes[idx].saldo_base
        saldo_ref = impacto_mes[idx].saldo_escenario
    else:  # pragma: no cover - la proyección siempre tiene meses
        saldo_base_ref = saldo_ref = base.saldo_actual

    avisos: list[str] = []
    if fuera:
        avisos.append(
            f"{fuera} movimiento(s) quedan fuera del horizonte de la proyección "
            f"(hasta el {fin_horizonte(base):%d/%m/%Y}) y no se consideran."
        )

    return ResultadoEscenario(
        hoy=base.hoy,
        saldo_actual=base.saldo_actual,
        mes_referencia=ref,
        saldo_base_referencia=saldo_base_ref,
        saldo_referencia=saldo_ref,
        total=total,
        metricas=m_esc,
        base=m_base,
        mensaje_riesgo=_mensaje(
            m_esc.riesgo,
            m_esc,
            total < 0 and not any(m.es_modificacion for m in dentro),
            colchon,
        ),
        meses=impacto_mes,
        serie=serie,
        serie_base=base.serie,
        proyeccion=simulada,
        considerados=len(dentro),
        fuera_de_horizonte=fuera,
        parcial=base.parcial,
        avisos=avisos,
    )


def recomendar(resultados: Sequence[tuple[str, ResultadoEscenario]]) -> str | None:
    """H0015: el escenario de mayor saldo mínimo proyectado (desempate: mayor saldo final)."""
    if not resultados:
        return None
    mejor = max(
        resultados, key=lambda par: (par[1].metricas.saldo_minimo, par[1].metricas.saldo_final)
    )
    return mejor[0]
