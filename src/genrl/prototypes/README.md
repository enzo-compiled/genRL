# Prototipos anteriores

Se conservan los experimentos originales sin mezclarlos con el nuevo entorno
de zonas repetitivas:

- `envs/graph_env.py`: recorrido de un grafo fijo.
- `envs/branch_env.py`: bifurcaciones con soporte simulado.
- `envs/hic_env.py`: elección de una rama o abstención con Hi-C simulado.
- `training/` y `evaluation/`: entrenamiento y evaluación de esos entornos.
- `synthetic/`: generador anterior de genomas y lecturas cortas.
- `agents/` y `data/`: marcadores anteriores.

Por ejemplo, tras instalar el proyecto:

```bash
python -m genrl.prototypes.training.train --env hic --output outputs/dqn_hic
python -m genrl.prototypes.evaluation.evaluate outputs/dqn_hic.zip --env hic
```

Estos modelos no son compatibles con el espacio de observación del nuevo
entorno. Los resultados son didácticos y no validan ensamblaje real.
