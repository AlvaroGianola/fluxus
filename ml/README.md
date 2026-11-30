# ML

Entrenamiento y evaluación de los modelos de Fluxus (Fases 4 y 5).

- `data/`: datasets. **Solo sintéticos en el repo.** `data/raw/` y `data/private/` están ignorados por git: ahí van los movimientos reales etiquetados a mano, que nunca se commitean.
- `models/`: modelos entrenados (`.joblib`), ignorados por git; se versionan por nombre y fecha.
- `train_*.py` / `evaluate_*.py`: se agregan en las fases correspondientes.
