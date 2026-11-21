# genRL: priorización de zonas repetitivas

Proyecto de investigación para explorar aprendizaje por refuerzo profundo
aplicado a grafos de ensamblaje genómico. Un agente DQN prioriza zonas
repetitivas; una heurística escoge un enlace candidato usando evidencia de
lecturas y, cuando existe, Hi-C. El proyecto trabaja localmente y contempla
una futura ejecución en clúster.

**Estado:** prototipo experimental, no un ensamblador ni una evaluación
biológica validada. Los cambios de cada episodio se registran en memoria:
no se podan ramas ni se modifican los archivos de entrada.

## Instalación y pruebas

Desde la raíz del proyecto:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests
```

Los comandos siguientes se ejecutan desde la raíz con el entorno virtual
activado. Los checkpoints y datos locales están excluidos de Git.

## Escenarios y uso

El entorno entrega hasta ocho zonas como una matriz `(8, 8)`, con la primera
columna indicando acciones válidas. El DQN utiliza esa máscara al explorar,
predecir y calcular objetivos de entrenamiento. El agente elige una zona,
no directamente un camino; no hay acción STOP.

### Sintéticos

`independent` genera zonas independientes; `coupled` es un caso fijo donde
el orden de dos decisiones cambia la evidencia. Ambos sirven para probar el
entorno, no para demostrar generalización biológica.

```bash
python scripts/train.py --scenario independent --timesteps 5000 --output checkpoints/independent.zip
python scripts/evaluate.py checkpoints/independent.zip --scenario independent

python scripts/train.py --scenario coupled --timesteps 5000 --output checkpoints/coupled.zip
python scripts/evaluate.py checkpoints/coupled.zip --scenario coupled
```

Los detalles del caso acoplado y las columnas están en
[escenario acoplado](docs/escenario-acoplado.md).

### Evidencias GFA/GAF/Hi-C

`evidence` recibe un **caso explícito**, sus zonas y candidatos, cobertura,
ubicaciones de referencia y parámetros de normalización mediante un JSON.
El formato completo y los subconjuntos de GFA/GAF admitidos están en
[integración de evidencias](docs/integracion-evidencias.md).

```bash
python scripts/train.py --scenario evidence --case-config /ruta/case.json \
  --timesteps 5000 --device cpu --output checkpoints/evidence.zip
python scripts/evaluate.py checkpoints/evidence.zip --scenario evidence \
  --case-config /ruta/case.json --device cpu
python scripts/train.py --scenario evidence --case-config /ruta/case_cluster.json \
  --pretrained checkpoints/evidence.zip --timesteps 5000 --device cpu \
  --output checkpoints/evidence_continuado.zip
```

El último comando muestra cómo continuar con un caso diferente; úsalo en el
destino con rutas y recursos disponibles allí. Para GPU, `--device cuda`
requiere una instalación y dispositivo compatibles. La evaluación `evidence`
procesa el caso una vez y reporta `join_status` y continuidad en JSON.
Las comparaciones de uniones son geométricas y dependen de la referencia y
mapeos proporcionados: no prueban por sí solas un *misassembly* biológico.

El checkpoint puede cargarse en otro entorno si coinciden el código,
dependencias compatibles y la **semántica y normalización** de las columnas,
además de la forma `(8, 8)` y la máscara. El CLI no guarda ni carga el replay
buffer o el estado aleatorio; la continuación no es idéntica a una ejecución
ininterrumpida. Consulta las condiciones y limitaciones en
[guardado y continuación](docs/integracion-evidencias.md#guardado-evaluación-y-continuación).

## Organización

```text
configs/              Plantillas para local y clúster, no conectadas al CLI
data/synthetic/       Espacio para datos sintéticos locales
data/subgraphs/       Espacio para subgrafos; no se versionan
native/               Procesamiento en C, pendiente de integración
src/genrl/graph/      Lectores, evidencias y características
src/genrl/reference/  Referencia y verificación de uniones y continuidad
src/genrl/env/        Entorno Gymnasium y recompensa
src/genrl/agent/      Red y DQN con máscaras
src/genrl/prototypes/ Prototipos anteriores
scripts/              Entrenamiento y evaluación
checkpoints/          Modelos locales, ignorados por Git
tests/                Pruebas sintéticas y de integración
docs/                 Diseño y límites de las interfaces
```

Los experimentos previos se describen en
[prototipos](src/genrl/prototypes/README.md).

## Limitaciones y trabajo pendiente

- Los lectores soportan subconjuntos restringidos; no extraen automáticamente
  zonas, no alinean lecturas ni comprueban la calidad biológica del mapeo.
- Hi-C mide proximidad y no implica adyacencia directa; la normalización es
  experimental y no corrige sesgos.
- Faltan integración con C, validación con datos reales, métricas biológicas,
  checkpoints periódicos y configuración de ejecución en clúster.
- Entrenar repetidamente sobre un solo caso fijo no evalúa generalización.
  Los casos de evaluación deben separarse de los de entrenamiento.
