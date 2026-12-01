"""Entrenamiento reproducible del categorizador (H0007).

Uso:
    python -m app.ml.entrenar --salida /opt/fluxus/modelos [--reporte DIR]
                              [--csv ml/data/private/etiquetado.csv]

Sin --csv entrena solo con el dataset sintético (determinista): es lo que corre al
construir la imagen. Con --csv suma ejemplos reales etiquetados a mano (columnas
"descripcion" y "categoria"); ese modelo queda en el volumen local y nunca se sube al repo.
No depende de la base ni de los settings de la app (corre durante el `docker build`).
"""

import argparse
import csv
import json
import sys
from pathlib import Path

from app.ml.categorizador import entrenar
from app.ml.dataset import CATEGORIAS, generar
from app.ml.texto import normalizar

UMBRAL_ACEPTACION = 0.85  # H0008


def leer_etiquetado(ruta: Path) -> list[tuple[str, str]]:
    por_nombre = {normalizar(c): c for c in CATEGORIAS}
    ejemplos: list[tuple[str, str]] = []
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        muestra = f.read(2048)
        f.seek(0)
        dialecto = csv.Sniffer().sniff(muestra, delimiters=";,\t")
        for fila in csv.DictReader(f, dialect=dialecto):
            fila = {normalizar(k): v for k, v in fila.items()}
            cat = por_nombre.get(normalizar(fila.get("categoria")))
            desc = (fila.get("descripcion") or "").strip()
            if cat and desc:
                ejemplos.append((desc, cat))
    return ejemplos


def _markdown(m: dict) -> str:
    def tabla(ev: dict) -> str:
        filas = "\n".join(
            f"| {c} | {v['precision']:.2f} | {v['recall']:.2f} | {v['f1']:.2f} | {v['soporte']} |"
            for c, v in ev["por_categoria"].items()
        )
        return "| Categoría | Precisión | Recall | F1 | Soporte |\n|---|---|---|---|---|\n" + filas

    pv, pn, pm = m["prueba_vistos"], m["prueba_no_vistos"], m["prueba_marcas_no_vistas"]
    return f"""# Informe del categorizador — {m["version"]}

- Entrenado: {m["entrenado"]} · scikit-learn {m["sklearn"]}
- Ejemplos de entrenamiento: {m["n_entrenamiento"]} (extra etiquetados a mano: {m["n_extra"]})
- Umbral de confianza: {m["umbral"]} (por debajo, el gasto queda en "Otros", CU-05 A1)
- Huella del dataset: `{m["dataset_huella"][:16]}…`

## Resultado

| Conjunto | n | Precisión top-1 | Precisión con umbral | F1 macro |
|---|---|---|---|---|
| Comercios vistos | {pv["n"]} | {pv["precision_top1"]:.1%} | {pv["precision_con_umbral"]:.1%} | {pv["f1_macro"]:.3f} |
| **Comercios no vistos** (aceptación H0008) | {pn["n"]} | {pn["precision_top1"]:.1%} | **{pn["precision_con_umbral"]:.1%}** | {pn["f1_macro"]:.3f} |
| Marcas no vistas, sin rubro (informativo) | {pm["n"]} | {pm["precision_top1"]:.1%} | {pm["precision_con_umbral"]:.1%} | {pm["f1_macro"]:.3f} |

"Comercios no vistos" son nombres nuevos que incluyen el rubro ("Farmacia La Colonia").
"Marcas no vistas" son cadenas que el modelo nunca vio y que no dicen qué venden: ahí el
modelo no tiene de dónde inferir, y en la app lo cubren las **reglas** del usuario y el
**historial de correcciones** (después de corregir una vez, se aprende).

Criterio H0008: precisión con umbral ≥ {UMBRAL_ACEPTACION:.0%} sobre comercios no vistos →
**{"CUMPLE" if pn["precision_con_umbral"] >= UMBRAL_ACEPTACION else "NO CUMPLE"}**.

## Por categoría (comercios no vistos)

{tabla(pn)}

> Datos sintéticos. La precisión sobre datos reales se mide con
> `python -m app.ml.entrenar --csv <etiquetado.csv>` y con la "precisión observada" de la app.
"""


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--salida", type=Path, required=True, help="directorio del modelo")
    p.add_argument("--reporte", type=Path, help="directorio para el informe (json y md)")
    p.add_argument("--csv", type=Path, help="ejemplos reales etiquetados (no se versionan)")
    p.add_argument("--n", type=int, default=1200, help="ejemplos por categoría")
    p.add_argument("--umbral", type=float, default=0.55)
    a = p.parse_args(argv)

    dataset = generar(n_por_categoria=a.n)
    extra = leer_etiquetado(a.csv) if a.csv else None
    modelo = entrenar(dataset, umbral=a.umbral, extra=extra)
    ruta = modelo.guardar(a.salida)

    resumen = {
        "version": modelo.version,
        "entrenado": modelo.entrenado,
        "sklearn": modelo.sklearn_version,
        **modelo.metricas,
    }
    pn = modelo.metricas["prueba_no_vistos"]["precision_con_umbral"]
    print(f"modelo {modelo.version} guardado en {ruta}")
    pm = modelo.metricas["prueba_marcas_no_vistas"]["precision_con_umbral"]
    pv = modelo.metricas["prueba_vistos"]["precision_con_umbral"]
    print(
        f"precisión con umbral — vistos {pv:.1%} · no vistos {pn:.1%} · marcas no vistas {pm:.1%}"
    )
    if a.reporte:
        a.reporte.mkdir(parents=True, exist_ok=True)
        base = a.reporte / "categorizador"
        base.with_suffix(".json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2))
        base.with_suffix(".md").write_text(_markdown(resumen), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
