# genRL: priorización de zonas repetitivas

Proyecto de investigación para explorar aprendizaje por refuerzo profundo
aplicado a grafos de ensamblaje genómico. Un agente DQN prioriza zonas
repetitivas; una heurística escoge un enlace candidato usando evidencia de
lecturas y, cuando existe, Hi-C. El proyecto trabaja localmente y contempla
una futura ejecución en clúster.

**Estado:** prototipo experimental, no un ensamblador ni una evaluación
biológica validada. Los cambios de cada episodio se registran en memoria:
no se podan ramas ni se modifican los archivos de entrada.

Para una explicación conjunta de la parte biológica, el DQN y su conexión,
consulta la [visión del proyecto](docs/vision-del-proyecto.md).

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

## Construcción inicial de grafos

El conteo de k-mers y la construcción de grafos de De Bruijn se implementaron
en Python. Para generar un GFA a partir de lecturas FASTA o FASTQ:

```bash
python scripts/construir_grafo.py --lecturas /ruta/lecturas.fa --k 31 \
  --minimo 2 --salida outputs/grafo.gfa
```

El lector FASTQ espera cuatro líneas por registro y no valida completamente
el formato. El umbral descarta k-mers menos frecuentes. El comando **sobrescribe la salida**
si existe: elige una ruta diferente de las entradas y de cualquier archivo que
quieras conservar. Este comando no genera por sí mismo un caso de
entrenamiento; para grafos sintéticos se puede usar el adaptador descrito
abajo. La visualización con
`scripts/dibujar_grafo.py` utiliza `matplotlib` y `networkx`, instalados junto
con el proyecto.

### Preparar conjuntos sintéticos locales

Para generar genomas separados por conjunto, lecturas, verdad y grafos:

```bash
python scripts/preparar_grafos_sinteticos.py --salida data/synthetic/experimento-01 \
  --semilla 1 --train 3 --validacion 1 --prueba 1
```

La salida debe ser un directorio **nuevo**: el comando no sobrescribe uno
existente. Ejecuta `python scripts/preparar_grafos_sinteticos.py --help` para
ver los parámetros de repeticiones, lecturas y construcción del grafo.

Cada caso contiene `genoma.fa`, `lecturas.fa`, `verdad_lecturas.tsv`,
`repeticiones.tsv` y `grafo.gfa`. El `manifest.json` registra parámetros,
semillas, cantidades y estadísticas de los grafos. La verdad del genoma y
las coordenadas se reservan para evaluación, no se entregan como observación.
Los conjuntos usan semillas de genoma distintas: es una separación inicial,
no una garantía de independencia o generalización biológica.

Por ahora solo se guardan lecturas simuladas de hebra positiva: el constructor
actual no integra explícitamente ambas orientaciones. `--cobertura` corresponde
a las lecturas simuladas **antes** del filtro; el manifiesto indica la cobertura
nominal posterior. Las lecturas tienen sustituciones, no un modelo completo
de errores de cada tecnología. Los recuentos de bifurcaciones del manifiesto
son topológicos, no etiquetas biológicas. El flujo no garantiza que aparezcan
bifurcaciones. Si no quedan k-mers, el comando informa el error y deja la salida
parcial para su inspección. No entrena el modelo automáticamente.

Para adaptar **un caso** generado, elige una cobertura única de referencia
justificada y un directorio de salida nuevo. El valor 4 siguiente es solo un
ejemplo, no una estimación automática:

```bash
python scripts/adaptar_evidencia_sintetica.py \
  --caso data/synthetic/experimento-01/train/caso-0000 \
  --salida data/synthetic/evidence-01 --cobertura-unica 4
python scripts/train.py --scenario evidence \
  --case-config data/synthetic/evidence-01/case.json \
  --timesteps 5000 --device cpu --output checkpoints/evidence-sintetico.zip
python scripts/evaluate.py checkpoints/evidence-sintetico.zip --scenario evidence \
  --case-config data/synthetic/evidence-01/case.json --device cpu
```

El adaptador no modifica los archivos del caso. Identifica bifurcaciones
salientes, calcula una señal de k-mers y alinea lecturas exactas con una
regla limitada; no usa Hi-C. La referencia solo aporta ubicaciones para
evaluación. Sus limitaciones, incluido el nuevo modo optativo de soporte
parcial y la falta de generalización al entrenar un caso fijo, se detallan en
[integración de evidencias](docs/integracion-evidencias.md#adaptador-sintético-local).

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

### Comparar políticas

Para comparar el modelo con azar y reglas sencillas sobre los mismos casos:

```bash
python scripts/comparar_politicas.py checkpoints/coupled.zip \
  --scenario coupled --seed 42 --random-repeats 100
python scripts/comparar_politicas.py checkpoints/independent.zip \
  --scenario independent --seed 42 --random-repeats 20
python scripts/comparar_politicas.py checkpoints/evidence-sintetico.zip \
  --scenario evidence --case-config /ruta/case.json --seed 42 --random-repeats 20
```

La última línea de salida es JSON; se puede guardar en un archivo nuevo sin
sobrescribir entradas. Las políticas reciben la misma observación y máscara:

- `dqn`: acción válida con mayor Q, sin exploración.
- `azar`: elige uniformemente entre zonas visibles válidas; la semilla y las
  repeticiones son configurables.
- `mayor_ambiguedad`: elige la primera fila, ordenada por ambigüedad
  descendente por el entorno.
- `mayor_margen_lecturas`: elige la fila con mayor margen de soporte de
  lecturas (columna 4); los empates se resuelven por orden de fila.

El informe incluye número de casos distintos y episodios, recompensa media
**sin descuento**, resultados, primera decisión y detalle de cada transición.
En `evidence` se reportan estados de unión y continuidad, sin convertir
`indeterminada` en acierto o error. La recompensa no es calidad biológica ni
equivale necesariamente al objetivo descontado del DQN. Los conteos de azar
acumulan todas sus repeticiones: comparar tasas o medias, no conteos brutos con
los de políticas deterministas. `coupled` y `evidence` son un único caso fijo;
repetir azar no crea casos independientes. `independent` evalúa 100 semillas,
pero al procesar todas las zonas su conteo total no mide calidad del orden.
En ese escenario las características son simuladas: la columna de margen no
proviene de lecturas reales. La comparación de `evidence` todavía acepta un
solo caso y no demuestra generalización.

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
native/               Reserva histórica para C; no usada por el flujo actual
src/genrl/bruijn/     Conteo de k-mers y construcción de grafos en Python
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

- Los lectores soportan subconjuntos restringidos; no extraen zonas ni alinean
  lecturas por sí solos. El adaptador sintético usa reglas limitadas y no
  comprueba la calidad biológica del mapeo.
- Hi-C mide proximidad y no implica adyacencia directa; la normalización es
  experimental y no corrige sesgos.
- Faltan integración automática de grafos y evidencias, validación con datos
  reales, métricas biológicas, checkpoints periódicos y ejecución en clúster.
- Entrenar repetidamente sobre un solo caso fijo no evalúa generalización.
  Los casos de evaluación deben separarse de los de entrenamiento.

## Recursos externos

### Bibliotecas y aprendizaje por refuerzo

- [Gymnasium](https://gymnasium.farama.org/)
- [DQN en Stable-Baselines3](https://stable-baselines3.readthedocs.io/en/master/modules/dqn.html)
- [PyTorch](https://docs.pytorch.org/docs/stable/),
  [NumPy](https://numpy.org/doc/stable/),
  [NetworkX](https://networkx.org/documentation/stable/) y
  [Matplotlib](https://matplotlib.org/stable/contents.html): cálculo, redes,
  grafos y visualización.

### Formatos y ensamblaje

- [Especificación GFA1](https://gfa-spec.github.io/GFA-spec/GFA1.html):
  segmentos `S`, enlaces `L` y otros registros de grafos de secuencias.
- [Descripción de GAF](https://github.com/lh3/gfatools/blob/master/doc/rGFA.md):
  representación de alineamientos a recorridos de un grafo.
- [Bankevich et al., SPAdes (2012)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3342519/):
  ensamblaje con grafos de De Bruijn de distintos tamaños de k-mer.
- [Ghurye et al., SALSA2 (2019)](https://doi.org/10.1371/journal.pcbi.1007273):
  integración de enlaces Hi-C y grafos de ensamblaje.
- [Cheng et al., hifiasm (2021)](https://doi.org/10.1038/s41592-020-01056-5):
  ensamblaje con lecturas HiFi y grafos que preservan información de haplotipos;
  contexto para pensar en alternativas biológicas, no una descripción de
  nuestro constructor.
- [Padovani et al., análisis de un ensamblador con Q-learning (2025)](https://doi.org/10.3389/fbinf.2025.1633623):
  examina recompensas, exploración y límites de calidad y escalabilidad de los
  enfoques estudiados. Sus resultados no prueban que todo DQN falle en esta
  tarea, pero justifican compararlo con métodos más simples.

Nuestros lectores implementan solo subconjuntos de GFA y GAF; consulta
[interfaces de datos](docs/interfaces-datos.md) antes de usar archivos de
otras herramientas. Estos recursos proporcionan contexto, no validan por sí
solos el prototipo.
