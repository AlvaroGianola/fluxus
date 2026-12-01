"""Modelo de proyección de saldo (CU-09, H0009–H0011). Funciones puras, sin base de datos.

Idea: el saldo futuro = saldo actual + compromisos recurrentes + flujo variable.

1. **Compromisos recurrentes**: ingresos o gastos con la misma descripción normalizada que
   aparecen una vez por mes en al menos el 75 % de los últimos meses completos (y en 3 como
   mínimo, o en todos si hay menos), con un monto estable. Se proyectan con su último monto
   mensual en su día habitual del mes.
2. **Flujo variable**: el resto del neto mensual, con los meses atípicos recortados. Se
   ajusta una regresión lineal (scikit-learn) sobre los últimos 6 meses completos y su
   valor en el último mes es el nivel esperado para los meses siguientes. La pendiente no
   se extrapola: en el backtest sintético, extrapolarla 1 o 3 meses empeoró el error
   (ver ml/reportes/proyeccion.md). La pendiente se usa para detectar tendencias (CU-06).
3. **Banda**: ±z·σ·√meses, con σ el desvío de los residuos de la regresión (80 %).

Con menos de 3 meses completos la proyección es **parcial** (CU-09 A1): se usa lo que hay
y se informa la baja precisión. Los ajustes (saldos iniciales, correcciones) mueven el saldo
pero no son flujo: no entran al modelo.
"""

import calendar
import math
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
from sklearn.linear_model import LinearRegression

NOMBRE = "proyeccion-saldo"
VERSION = "1.0.0"
ALGORITMO = "recurrentes + LinearRegression (scikit-learn) sobre flujo variable mensual"

MIN_MESES = 3  # CU-09: tendencias de al menos los últimos 3 meses
VENTANA_MESES = 6  # meses completos que mira la regresión y la detección de recurrentes
MAX_MESES_HISTORIA = 12
MAX_MESES_TENDENCIA = 0  # meses que se extrapola la pendiente (0: nivel del último mes)
CV_RECURRENTE = 0.35  # variación máxima del monto mensual de un compromiso recurrente
PRESENCIA_RECURRENTE = 0.75  # fracción mínima de meses de la ventana en que aparece
DIA_INICIO_MES_COMPLETO = 7  # el primer mes cuenta si arranca antes del día 7
Z_80 = 1.2816
CENTAVO = Decimal("0.01")


@dataclass(frozen=True)
class Flujo:
    """Un movimiento reducido a lo que necesita el modelo."""

    fecha: date  # fecha local
    impacto: Decimal  # con signo: + ingreso, - gasto, ± ajuste
    tipo: str  # INGRESO | GASTO | AJUSTE
    clave: str = ""  # descripción normalizada (app.ml.texto.clave_historial)


@dataclass
class Recurrente:
    clave: str
    tipo: str
    monto: float  # con signo, por mes
    dia: int
    meses: int


@dataclass
class MesProyectado:
    mes: str  # YYYY-MM
    saldo_inicial: Decimal
    saldo_final: Decimal
    inferior: Decimal
    superior: Decimal


@dataclass
class PuntoDiario:
    fecha: date
    saldo: Decimal
    inferior: Decimal
    superior: Decimal


@dataclass
class Proyeccion:
    hoy: date
    saldo_actual: Decimal
    meses: list[MesProyectado]
    serie: list[PuntoDiario]
    recurrentes: list[Recurrente] = field(default_factory=list)
    meses_historial: int = 0
    parcial: bool = True
    confianza: Decimal = Decimal("0.30")
    fecha_quiebre: date | None = None
    neto_variable_mensual: Decimal = Decimal("0")
    neto_recurrente_mensual: Decimal = Decimal("0")
    pendiente_variable: Decimal = Decimal("0")  # cambio mensual del flujo variable
    deficits_consecutivos: int = 0  # meses completos seguidos con neto negativo
    netos_mensuales: dict[str, Decimal] = field(default_factory=dict)
    gasto_mensual_promedio: Decimal = Decimal("0")

    @property
    def cierre_mes(self) -> MesProyectado:
        return self.meses[0]

    def a_meses(self, n: int) -> MesProyectado:
        """Saldo al cierre de dentro de n meses (0 = este mes)."""
        return self.meses[min(n, len(self.meses) - 1)]


# ------------------------------------------------------------------ utilidades de fechas
def clave_mes(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _sumar_meses(d: date, n: int) -> date:
    """Primer día del mes que está n meses después del de d."""
    total = d.year * 12 + (d.month - 1) + n
    return date(total // 12, total % 12 + 1, 1)


def _dias_del_mes(d: date) -> int:
    return calendar.monthrange(d.year, d.month)[1]


def _fin_de_mes(d: date) -> date:
    return d.replace(day=_dias_del_mes(d))


def _q(x: float | Decimal) -> Decimal:
    return Decimal(str(round(float(x), 2))).quantize(CENTAVO)


# ------------------------------------------------------------------ historia mensual
def meses_completos(flujos: list[Flujo], hoy: date) -> list[str]:
    """Meses cerrados con historia, del más viejo al más nuevo (como mucho 12).

    Un mes está cerrado si terminó antes de hoy o si hoy es su último día. El primer mes
    con movimientos solo cuenta si arranca en los primeros días (si no, está incompleto).
    """
    if not flujos:
        return []
    primero = min(f.fecha for f in flujos)
    ultimo_cerrado = hoy if hoy == _fin_de_mes(hoy) else hoy.replace(day=1) - timedelta(days=1)
    inicio = primero.replace(day=1)
    if primero.day > DIA_INICIO_MES_COMPLETO:
        inicio = _sumar_meses(inicio, 1)
    meses = []
    m = inicio
    while m <= ultimo_cerrado:
        meses.append(clave_mes(m))
        m = _sumar_meses(m, 1)
    return meses[-MAX_MESES_HISTORIA:]


def _detectar_recurrentes(
    por_mes_clave: dict[tuple[str, str], dict[str, list[Flujo]]], ventana: list[str]
) -> list[Recurrente]:
    if len(ventana) < 2:
        return []
    # Presente en al menos 3 meses (o en todos, si hay menos) y en el 75 % de la ventana.
    minimo = max(min(MIN_MESES, len(ventana)), math.ceil(PRESENCIA_RECURRENTE * len(ventana)))
    recientes = set(ventana[-2:])
    recurrentes = []
    for (tipo, clave), meses in por_mes_clave.items():
        presentes = [m for m in ventana if m in meses]
        if len(presentes) < minimo or not recientes & set(presentes):
            continue
        # Un compromiso se cobra una vez por mes (el súper o la nafta, varias: son variables).
        if statistics.median(len(meses[m]) for m in presentes) > 1:
            continue
        montos = [float(sum(f.impacto for f in meses[m])) for m in presentes]
        media = statistics.fmean(montos)
        if media == 0:
            continue
        cv = statistics.pstdev(montos) / abs(media)
        if cv > CV_RECURRENTE:
            continue
        dias = [f.fecha.day for m in presentes for f in meses[m]]
        recurrentes.append(
            Recurrente(
                clave=clave,
                tipo=tipo,
                monto=montos[-1],  # el último monto (un sueldo con aumento, una suba)
                dia=int(statistics.median(dias)),
                meses=len(presentes),
            )
        )
    return sorted(recurrentes, key=lambda r: -abs(r.monto))


def _recortar_atipicos(valores: list[float]) -> list[float]:
    """Recorta los meses atípicos (un gasto imprevisto, un ingreso extra) a mediana ± 2,5
    desvíos robustos (MAD), para que un solo mes no tuerza la regresión."""
    if len(valores) < MIN_MESES:
        return valores
    med = statistics.median(valores)
    mad = statistics.median(abs(v - med) for v in valores) * 1.4826
    mad = max(mad, 0.05 * abs(med), 1.0)  # meses idénticos: MAD 0, igual se recorta
    lo, hi = med - 2.5 * mad, med + 2.5 * mad
    return [min(max(v, lo), hi) for v in valores]


# ------------------------------------------------------------------ proyección
def proyectar(
    flujos: list[Flujo], saldo_actual: Decimal, hoy: date, horizonte_meses: int = 6
) -> Proyeccion:
    """Proyecta el saldo diario desde mañana hasta el cierre de dentro de N meses.

    `flujos` son los movimientos hasta hoy inclusive; `saldo_actual`, el saldo al final de
    hoy (ya incluye esos movimientos).
    """
    flujos = [f for f in flujos if f.fecha <= hoy]
    operativos = [f for f in flujos if f.tipo in ("INGRESO", "GASTO")]
    cerrados = meses_completos(operativos, hoy)
    ventana = cerrados[-VENTANA_MESES:]
    mes_actual = clave_mes(hoy)

    # --- agrupar por mes y por (tipo, clave) ---
    neto_mes: dict[str, float] = defaultdict(float)
    gasto_mes: dict[str, float] = defaultdict(float)
    por_mes_clave: dict[tuple[str, str], dict[str, list[Flujo]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for f in operativos:
        m = clave_mes(f.fecha)
        neto_mes[m] += float(f.impacto)
        if f.tipo == "GASTO":
            gasto_mes[m] += -float(f.impacto)
        if f.clave:
            por_mes_clave[(f.tipo, f.clave)][m].append(f)

    recurrentes = _detectar_recurrentes(por_mes_clave, ventana)
    claves_rec = {(r.tipo, r.clave) for r in recurrentes}

    def neto_recurrente_en(m: str) -> float:
        return sum(float(sum(x.impacto for x in por_mes_clave[k].get(m, []))) for k in claves_rec)

    variable = _recortar_atipicos([neto_mes[m] - neto_recurrente_en(m) for m in ventana])
    n = len(variable)
    parcial = len(cerrados) < MIN_MESES

    # --- flujo variable: regresión lineal o promedio ---
    pendiente = 0.0
    if n >= MIN_MESES:
        x = np.arange(n, dtype=float).reshape(-1, 1)
        y = np.array(variable)
        reg = LinearRegression().fit(x, y)
        pendiente = float(reg.coef_[0])
        residuos = y - reg.predict(x)
        sigma = float(np.sqrt((residuos**2).sum() / max(n - 2, 1)))

        def var_mes(h: int) -> float:  # h = 0 es el mes actual (índice n)
            xh = min(n + h, n - 1 + MAX_MESES_TENDENCIA)
            return float(reg.predict(np.array([[xh]], dtype=float))[0])

    elif n > 0:
        media = statistics.fmean(variable)
        sigma = statistics.pstdev(variable) if n > 1 else 0.0
        sigma = max(sigma, 0.25 * abs(media))

        def var_mes(h: int) -> float:
            return media

    else:
        # Sin meses cerrados: se extrapola el mes en curso (o nada, si no hay movimientos).
        dias = hoy.day
        hasta_hoy = neto_mes.get(mes_actual, 0.0)
        media = hasta_hoy * _dias_del_mes(hoy) / dias if operativos else 0.0
        sigma = 0.5 * abs(media)

        def var_mes(h: int) -> float:
            return media

    if parcial:
        sigma *= 1.5

    # --- simulación diaria ---
    vistos_este_mes = {
        k for k in claves_rec if por_mes_clave[k].get(mes_actual)
    }  # compromisos que ya ocurrieron este mes
    fin = _fin_de_mes(_sumar_meses(hoy, horizonte_meses))
    saldo = float(saldo_actual)
    # Saldo real al empezar este mes (los ajustes también cuentan).
    inicio_real = float(saldo_actual) - sum(
        float(f.impacto) for f in flujos if clave_mes(f.fecha) == mes_actual
    )
    serie: list[PuntoDiario] = []
    meses: list[MesProyectado] = []
    inicio_mes_saldo = saldo
    d = hoy
    sigma_dia = sigma / 30.44
    while d < fin:
        d += timedelta(days=1)
        if d.day == 1:
            inicio_mes_saldo = saldo
        h = (d.year - hoy.year) * 12 + d.month - hoy.month
        dim = _dias_del_mes(d)
        saldo += var_mes(h) / dim
        for r in recurrentes:
            dia = min(r.dia, dim)
            if h == 0:
                if (r.tipo, r.clave) in vistos_este_mes:
                    continue
                # Si su día ya pasó y no apareció, se espera para mañana.
                dia = max(dia, hoy.day + 1)
                dia = min(dia, dim)
            if d.day == dia:
                saldo += r.monto
        dias_adelante = (d - hoy).days
        margen = Z_80 * sigma_dia * math.sqrt(dias_adelante * 30.44)
        serie.append(PuntoDiario(d, _q(saldo), _q(saldo - margen), _q(saldo + margen)))
        if d.day == dim:
            meses.append(
                MesProyectado(
                    mes=clave_mes(d),
                    saldo_inicial=_q(inicio_mes_saldo if h > 0 else inicio_real),
                    saldo_final=_q(saldo),
                    inferior=_q(saldo - margen),
                    superior=_q(saldo + margen),
                )
            )
    if hoy == _fin_de_mes(hoy):
        # Hoy cierra el mes: su "proyección" es el saldo actual.
        s = _q(saldo_actual)
        meses.insert(0, MesProyectado(mes_actual, _q(inicio_real), s, s, s))

    quiebre = None
    quiebre = hoy if saldo_actual <= 0 else next((p.fecha for p in serie if p.saldo <= 0), None)

    # Déficits recurrentes (CU-06): meses cerrados seguidos en los que el saldo bajó.
    deficits = 0
    for m in reversed(cerrados):
        if neto_mes.get(m, 0.0) < 0:
            deficits += 1
        else:
            break

    gasto_prom = statistics.fmean([gasto_mes.get(m, 0.0) for m in ventana]) if ventana else 0.0
    confianza = _confianza(len(cerrados), sigma, gasto_prom)

    return Proyeccion(
        hoy=hoy,
        saldo_actual=_q(saldo_actual),
        meses=meses,
        serie=serie,
        recurrentes=recurrentes,
        meses_historial=len(cerrados),
        parcial=parcial,
        confianza=confianza,
        fecha_quiebre=quiebre,
        neto_variable_mensual=_q(var_mes(0)),
        neto_recurrente_mensual=_q(sum(r.monto for r in recurrentes)),
        pendiente_variable=_q(pendiente),
        deficits_consecutivos=deficits,
        netos_mensuales={m: _q(neto_mes.get(m, 0.0)) for m in cerrados},
        gasto_mensual_promedio=_q(gasto_prom),
    )


def _confianza(meses_historial: int, sigma: float, gasto_prom: float) -> Decimal:
    """Heurística 0–1: más historia y menos ruido relativo al gasto, más confianza."""
    if meses_historial == 0:
        return Decimal("0.20")
    ruido = sigma / max(gasto_prom, 1.0)
    base = 0.95 - min(ruido, 0.55)
    if meses_historial < MIN_MESES:
        base = min(base, 0.50)
    return Decimal(str(round(max(0.2, base), 2)))


# ------------------------------------------------------------------ validación (H0011)
@dataclass
class ErrorMes:
    mes: str
    proyectado: Decimal
    real: Decimal
    meses_historial: int

    @property
    def error(self) -> Decimal:
        return self.proyectado - self.real


@dataclass
class Validacion:
    detalle: list[ErrorMes]
    # Saldos reales por debajo de este valor no entran al MAPE (D5): un cuarto del gasto
    # mensual promedio. Cerca de 0 el error porcentual pierde sentido.
    umbral_mape: Decimal = Decimal("1")

    @property
    def mae(self) -> Decimal | None:
        if not self.detalle:
            return None
        return _q(statistics.fmean(abs(float(e.error)) for e in self.detalle))

    def _mape(self, umbral: Decimal) -> Decimal | None:
        validos = [e for e in self.detalle if abs(e.real) >= max(umbral, Decimal("1"))]
        if not validos:
            return None
        return _q(100 * statistics.fmean(abs(float(e.error / e.real)) for e in validos))

    @property
    def mape(self) -> Decimal | None:
        """Error porcentual medio sin los meses con saldo real cercano a 0 (D5)."""
        return self._mape(self.umbral_mape)

    @property
    def mape_bruto(self) -> Decimal | None:
        """MAPE sobre todos los meses (informativo: se dispara cerca de 0)."""
        return self._mape(Decimal("1"))

    @property
    def wape(self) -> Decimal | None:
        """Suma de errores sobre suma de saldos: robusto a saldos chicos."""
        total = sum(abs(e.real) for e in self.detalle)
        if not self.detalle or total == 0:
            return None
        return _q(100 * sum(abs(e.error) for e in self.detalle) / total)


def saldo_al(flujos: list[Flujo], saldo_actual: Decimal, dia: date) -> Decimal:
    """Saldo al final de `dia`, reconstruido hacia atrás desde el saldo actual."""
    posteriores = sum((f.impacto for f in flujos if f.fecha > dia), Decimal("0"))
    return saldo_actual - posteriores


def validar(flujos: list[Flujo], saldo_actual: Decimal, hoy: date, meses: int = 6) -> Validacion:
    """Backtest: para cada uno de los últimos `meses` cerrados, proyecta su cierre con los
    datos disponibles al empezar ese mes y lo compara con el saldo real.

    Solo se evalúan los meses que tenían al menos un mes cerrado de historia antes.
    """
    operativos = [f for f in flujos if f.tipo in ("INGRESO", "GASTO")]
    cerrados = meses_completos(operativos, hoy)
    detalle: list[ErrorMes] = []
    for m in cerrados[-meses:]:
        anio, mes = int(m[:4]), int(m[5:])
        corte = date(anio, mes, 1) - timedelta(days=1)
        previos = [f for f in flujos if f.fecha <= corte]
        historia = meses_completos([f for f in previos if f.tipo != "AJUSTE"], corte)
        if not historia:
            continue
        p = proyectar(previos, saldo_al(flujos, saldo_actual, corte), corte, horizonte_meses=1)
        proyectado = next(x.saldo_final for x in p.meses if x.mes == m)
        real = saldo_al(flujos, saldo_actual, _fin_de_mes(date(anio, mes, 1)))
        detalle.append(ErrorMes(m, proyectado, real, len(historia)))
    gastos = [
        -f.impacto for f in operativos if f.tipo == "GASTO" and clave_mes(f.fecha) in cerrados
    ]
    gasto_mensual = sum(gastos, Decimal("0")) / len(cerrados) if cerrados else Decimal("0")
    return Validacion(detalle, umbral_mape=_q(gasto_mensual / 4))
