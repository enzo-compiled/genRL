# Prototipos anteriores

Se conservan los entornos experimentales originales. Algunos componentes,
en particular los generadores de `synthetic/`, siguen utilizándose:

- `envs/graph_env.py`: recorrido de un grafo fijo.
- `envs/branch_env.py`: bifurcaciones con soporte simulado.
- `envs/hic_env.py`: elección de una rama o abstención con Hi-C simulado.
- `training/` y `evaluation/`: entrenamiento y evaluación de esos entornos.
- `synthetic/`: generadores de genomas y lecturas, utilizados también por
  scripts actuales de simulación.

Por ejemplo, tras instalar el proyecto:

```bash
python -m genrl.prototypes.training.train --env hic --output outputs/dqn_hic
python -m genrl.prototypes.evaluation.evaluate outputs/dqn_hic.zip --env hic
```

Estos modelos no son compatibles con los espacios de observación de los
entornos posteriores. Los resultados son didácticos y no validan ensamblaje
real. El experimento actual de priorización está descrito en
[`data/processed/extension-200k/`](../../../data/processed/extension-200k/README.md).
