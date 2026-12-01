"""Modelo de categorización de gastos (CU-05, D7): TF-IDF + regresión logística.

- Dos representaciones del texto unidas: n-gramas de caracteres (2 a 5, robustos a
  abreviaturas y errores de tipeo) y palabras/bigramas.
- Regresión logística multinomial con clases balanceadas.
- Las etiquetas son NOMBRES de categoría (estables entre bases); el servicio los traduce
  a ids.
El archivo .joblib se genera al construir la imagen (python -m app.ml.entrenar) y no se
versiona en git. Solo se cargan modelos de MODELOS_DIR, nunca archivos subidos por usuarios
(joblib usa pickle).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.pipeline import FeatureUnion, Pipeline

from app.ml.dataset import CATEGORIAS, Dataset
from app.ml.texto import para_modelo

log = logging.getLogger(__name__)

ARCHIVO = "categorizador.joblib"
CATEGORIA_DEFECTO = "Otros"


def _pipeline() -> Pipeline:
    return Pipeline(
        [
            (
                "rasgos",
                FeatureUnion(
                    [
                        (
                            "caracteres",
                            TfidfVectorizer(
                                analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True
                            ),
                        ),
                        (
                            "palabras",
                            TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True),
                        ),
                    ]
                ),
            ),
            ("clasificador", LogisticRegression(max_iter=3000, C=6.0, class_weight="balanced")),
        ]
    )


@dataclass
class Modelo:
    pipeline: Pipeline
    version: str
    entrenado: str
    metricas: dict[str, Any] = field(default_factory=dict)
    sklearn_version: str = sklearn.__version__

    def predecir(self, texto: str | None) -> tuple[str, float]:
        """(categoría, confianza). Sin texto útil devuelve ("Otros", 0.0)."""
        limpio = para_modelo(texto)
        if not limpio:
            return CATEGORIA_DEFECTO, 0.0
        probas = self.pipeline.predict_proba([limpio])[0]
        i = int(probas.argmax())
        return str(self.pipeline.classes_[i]), float(probas[i])

    def guardar(self, directorio: Path) -> Path:
        directorio.mkdir(parents=True, exist_ok=True)
        destino = directorio / ARCHIVO
        joblib.dump(self, destino)
        return destino


def cargar(directorio: Path) -> Modelo | None:
    ruta = directorio / ARCHIVO
    if not ruta.exists():
        log.warning("no hay modelo de categorización en %s: los gastos quedarán en Otros", ruta)
        return None
    modelo = joblib.load(ruta)
    if not isinstance(modelo, Modelo):  # pragma: no cover
        raise TypeError("el archivo de modelo no es un Modelo de Fluxus")
    return modelo


def _evaluar(modelo: Modelo, datos: list[tuple[str, str]], umbral: float) -> dict[str, Any]:
    reales = [c for _, c in datos]
    crudas = []
    con_politica = []
    for texto, _ in datos:
        cat, conf = modelo.predecir(texto)
        crudas.append(cat)
        # Política real del sistema: por debajo del umbral, "Otros" (CU-05 A1).
        con_politica.append(cat if conf >= umbral else CATEGORIA_DEFECTO)
    reporte = classification_report(
        reales, con_politica, labels=list(CATEGORIAS), output_dict=True, zero_division=0
    )
    return {
        "n": len(datos),
        "precision_top1": round(accuracy_score(reales, crudas), 4),
        "precision_con_umbral": round(accuracy_score(reales, con_politica), 4),
        "f1_macro": round(reporte["macro avg"]["f1-score"], 4),
        "por_categoria": {
            c: {
                "precision": round(reporte[c]["precision"], 3),
                "recall": round(reporte[c]["recall"], 3),
                "f1": round(reporte[c]["f1-score"], 3),
                "soporte": int(reporte[c]["support"]),
            }
            for c in CATEGORIAS
        },
        "matriz_confusion": {
            "etiquetas": list(CATEGORIAS),
            "valores": confusion_matrix(reales, con_politica, labels=list(CATEGORIAS)).tolist(),
        },
    }


def entrenar(
    dataset: Dataset,
    *,
    umbral: float = 0.55,
    extra: list[tuple[str, str]] | None = None,
) -> Modelo:
    """Entrena con el dataset (más ejemplos extra, p. ej. etiquetados a mano) y evalúa."""
    entrenamiento = list(dataset.entrenamiento) + list(extra or [])
    textos = [para_modelo(t) for t, _ in entrenamiento]
    etiquetas = [c for _, c in entrenamiento]
    pipeline = _pipeline()
    pipeline.fit(textos, etiquetas)

    huella = dataset.huella()[:10]
    version = f"tfidf-logreg-{huella}{'-extra' if extra else ''}"
    modelo = Modelo(
        pipeline=pipeline,
        version=version,
        entrenado=datetime.now(UTC).isoformat(timespec="seconds"),
    )
    modelo.metricas = {
        "umbral": umbral,
        "dataset_huella": dataset.huella(),
        "n_entrenamiento": len(entrenamiento),
        "n_extra": len(extra or []),
        "prueba_vistos": _evaluar(modelo, dataset.prueba_vistos, umbral),
        "prueba_no_vistos": _evaluar(modelo, dataset.prueba_no_vistos, umbral),
        "prueba_marcas_no_vistas": _evaluar(modelo, dataset.prueba_marcas_no_vistas, umbral),
    }
    return modelo
