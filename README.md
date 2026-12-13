# genRL: priorización de bifurcaciones en grafos

genRL es un prototipo de investigación que explora el uso de aprendizaje por
refuerzo profundo para **ordenar bifurcaciones de un grafo de De Bruijn**.
El agente genera un orden de prioridad sin modificar el grafo ni construir
un ensamblaje. Actualmente se trabaja con datos sintéticos y entrenamiento
local.

## Contenido

1. [Cómo funciona](#cómo-funciona)
2. [Instalación](#instalación)
3. [Ejemplo completo con datos sintéticos](#ejemplo-completo-con-datos-sintéticos)
4. [Modelos preentrenados y entrenamiento](#modelos-preentrenados-y-entrenamiento)
5. [Inspección de grafos con Bandage](#inspección-de-grafos-con-bandage)
6. [Experimentos y resultados](#experimentos-y-resultados)
7. [Organización del proyecto](#organización-del-proyecto)
8. [Pruebas y solución de problemas](#pruebas-y-solución-de-problemas)

## Cómo funciona

```text
Genoma y lecturas sintéticas
         │
         ├─ lecturas cortas ──> k-mers ──> grafo GFA ──> bifurcaciones
         │                                                │
         │                       Gymnasium + DQN ─────────┤
         │                                                ▼
         │                            orden DQN / regla / azar (JSON)
         │                                                │
         └─ lecturas largas ──> alineamiento GAF ──────────┴─> auditoría
                                  con origen sintético conocido
```

Cada bifurcación es un **segmento orientado con al menos dos salidas
distintas**. El entorno excluye del ranking las bifurcaciones sin entradas y
las informa por separado. El agente elige una candidata pendiente por paso.
La máscara limita la selección a las posiciones válidas.

La recompensa es `2 / (entradas × salidas)`: cuanto menor el producto, mayor
la recompensa. La observación incluye esta puntuación y el experimento
compara el orden del DQN con la regla de menor producto y con el azar. Los
empates no cuentan como inversiones. `null` indica que no hay pares
comparables.

Hay dos modos:

- **Grafo completo:** todas las candidatas puntuables deben caber en
  `--capacidad`. Si la capacidad es insuficiente, el programa informa un error.
- **Ventanas:** cada episodio toma hasta `--capacidad` candidatas de un grafo,
  sin reemplazo dentro de esa muestra. Las ventanas pueden solaparse. La
  evaluación compara las mismas muestras para las tres políticas y el orden
  obtenido corresponde a cada ventana, no al grafo completo.

## Instalación

Se requiere Python 3.9 o posterior, `pip` y acceso a las
dependencias indicadas en [`pyproject.toml`](pyproject.toml).

Los requisitos declarados son Gymnasium `>=1.0,<2`, Matplotlib `>=3.5`,
NetworkX `>=2.8`, NumPy `>=1.21`, Stable-Baselines3 `>=2.3,<3` y PyTorch
`>=1.13`.

Los comandos siguientes son para Linux y se ejecutan **desde la raíz del
proyecto**:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests
```

Por defecto se usa CPU. `--device cuda` requiere una instalación de PyTorch y
una GPU compatibles. Bandage se instala por separado, como se explica
[más abajo](#inspección-de-grafos-con-bandage).

## Ejemplo completo con datos sintéticos

Este ejemplo **entrena desde cero** con un genoma y evalúa en otro. Usa rutas
nuevas: si ya existen, cambia
`ejemplo-711`, `ejemplo-712`, `ejemplo-modelo`, `ejemplo-ranking.json` y
los nombres de las demás salidas.

### 1. Simular y construir grafos

Cada simulación genera un genoma de 50.000 bases, lecturas cortas pareadas,
lecturas largas, verdad sintética y un manifiesto de parámetros.

```bash
python scripts/simular_lecturas_realistas.py --semilla 711 --genoma 50000 \
  --repeticion 300 --familias 2 --copias 3 --cobertura-corta 20 \
  --largo-minimo-larga 1200 --largo-medio-larga 2500 --cobertura-larga 4 \
  --salida data/synthetic/ejemplo-711
python scripts/simular_lecturas_realistas.py --semilla 712 --genoma 50000 \
  --repeticion 300 --familias 2 --copias 3 --cobertura-corta 20 \
  --largo-minimo-larga 1200 --largo-medio-larga 2500 --cobertura-larga 4 \
  --salida data/synthetic/ejemplo-712

python scripts/comparar_volumenes.py --datos data/synthetic/ejemplo-711 \
  --salida data/processed/ejemplo-711 --volumenes 4000 --unidad lecturas \
  --k 21 --minimo 3
python scripts/comparar_volumenes.py --datos data/synthetic/ejemplo-712 \
  --salida data/processed/ejemplo-712 --volumenes 4000 --unidad lecturas \
  --k 21 --minimo 3
```

Se toman 4.000 **lecturas individuales** de cada caso. El grafo utiliza ambas
hebras, k=21 y frecuencia mínima 3. Los GFA resultantes son
`data/processed/ejemplo-711/grafo_4000.gfa` y
`data/processed/ejemplo-712/grafo_4000.gfa`. Guarda cada experimento en una
carpeta nueva bajo `data/processed/`, junto con parámetros y procedencia.

Para datos FASTA/FASTQ propios también existe `scripts/construir_grafo.py`.
**Ese comando sobrescribe su archivo de salida**, por lo que debes elegir una
ruta distinta de las entradas y de los archivos que quieras conservar. Su
lector FASTQ es básico.
`python scripts/validar_lecturas.py --help` explica el validador de formato
independiente. Los formatos GFA y GAF admitidos son subconjuntos restringidos.

### 2. Inventariar y comprobar bifurcaciones

```bash
python scripts/inventariar_bifurcaciones.py \
  data/processed/ejemplo-712/grafo_4000.gfa \
  --salida data/processed/ejemplo-712/inventario.json
python scripts/evaluar_inventario_bifurcaciones.py \
  data/processed/ejemplo-712/grafo_4000.gfa \
  --salida data/processed/ejemplo-712/evaluacion_topologica.json
```

El segundo comando contrasta las bifurcaciones con NetworkX. Ambos cálculos
comparten lector GFA y definición topológica. Para agrupar por producto de
entradas y salidas, consulta también `python scripts/medir_simplicidad.py --help`.

### 3. Entrenar y evaluar

```bash
python scripts/train_branch_ranking.py \
  --grafos data/processed/ejemplo-711/grafo_4000.gfa \
  --salida checkpoints/ejemplo-modelo --capacidad 512 --timesteps 400 --seed 42
python scripts/evaluate_branch_ranking.py \
  --entrenamiento checkpoints/ejemplo-modelo \
  --grafos data/processed/ejemplo-712/grafo_4000.gfa \
  --salida outputs/ejemplo-ranking.json --presupuesto 20 \
  --repeticiones-azar 2 --seed 42
```

El entrenamiento crea `modelo.zip` y `entrenamiento.json`. El comando de
evaluación guarda los órdenes completos, el producto medio de las primeras
20 candidatas y las inversiones para DQN, regla y azar.

### 4. Comparar con lecturas largas

```bash
python scripts/alinear_longs.py \
  --gfa data/processed/ejemplo-712/grafo_4000.gfa \
  --largas data/synthetic/ejemplo-712/largas.fasta.gz \
  --salida data/processed/ejemplo-712/largas.gaf
python scripts/comprobar_puentes_largas.py \
  --gfa data/processed/ejemplo-712/grafo_4000.gfa \
  --gaf data/processed/ejemplo-712/largas.gaf \
  --largas data/synthetic/ejemplo-712/largas.fasta.gz \
  --verdad data/synthetic/ejemplo-712/largas_verdad.tsv \
  --genoma data/synthetic/ejemplo-712/genoma.fa \
  --ranking outputs/ejemplo-ranking.json \
  --salida outputs/ejemplo-puentes.json --flanco 20 --presupuesto 20
```

El alineador experimental usa anclas de k-mers y coordenadas aproximadas, no
alineación base a base. Puede incorporar segmentos sin anclas si encuentra un
único camino dentro de sus límites de búsqueda. La auditoría comprueba una
ventana construida a partir del segmento central y sus flancos en el grafo,
buscando coincidencias exactas en el genoma simulado. Una propuesta es
consistente si hay exactamente una coincidencia en el intervalo y la
orientación esperados de la lectura. Esta comprobación local no demuestra
mapeo único ni resolución de la repetición.

## Modelos preentrenados y entrenamiento

Cada directorio de modelo contiene `modelo.zip` y `entrenamiento.json`.
No cargues modelos de fuentes no confiables.

| Modelo | Entrenamiento | Evaluador |
|---|---|---|
| [`prioridad-topologica-01`](checkpoints/prioridad-topologica-01/) | Seis grafos sintéticos con k=31, capacidad 512 y 5.000 pasos. Escenario de grafo completo. | `scripts/evaluate_branch_ranking.py` |
| [`prioridad-ventanas-k5-9-11-2500-01`](checkpoints/prioridad-ventanas-k5-9-11-2500-01/) | 18 grafos con k=5, 9 y 11, capacidad 512 y 18.432 pasos. Escenario por ventanas. | `scripts/evaluate_branch_ranking_windows.py` |

Estos dos modelos y sus resúmenes están versionados en el repositorio.

Para evaluar el primer modelo en un grafo de validación existente:

```bash
python scripts/evaluate_branch_ranking.py \
  --entrenamiento checkpoints/prioridad-topologica-01 \
  --grafos data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa \
  --salida outputs/mi-evaluacion-preentrenado.json \
  --presupuesto 20 --repeticiones-azar 10 --seed 42
```

Para usar ventanas con los grafos del ejemplo anterior:

```bash
python scripts/train_branch_ranking.py --ventanas \
  --grafos data/processed/ejemplo-711/grafo_4000.gfa \
  --salida checkpoints/ejemplo-ventanas --capacidad 32 --timesteps 400 --seed 42
python scripts/evaluate_branch_ranking_windows.py \
  --entrenamiento checkpoints/ejemplo-ventanas \
  --grafos data/processed/ejemplo-712/grafo_4000.gfa \
  --salida outputs/ejemplo-ventanas.json --ventanas 2 \
  --repeticiones-azar 2 --presupuesto 20 --seed 42
```

Para evaluar el modelo preentrenado de ventanas, usa su directorio como
`--entrenamiento` en el segundo comando. El JSON registra candidatas y
fracción muestreada. El campo `recorrido_completo` indica si se procesó toda
la ventana. El registro de entrenamiento cuenta ventanas iniciadas y
candidatas distintas muestreadas.
Usa `--help` en cada script para ver sus opciones.

## Inspección de grafos con Bandage

Los GFA se conservan en `data/processed/` para abrirlos con Bandage. El
lanzador incluido está preparado para **Bandage 0.9.0 en Linux x86-64**.

Si no está instalado, descarga `Bandage_Ubuntu-x86-64_v0.9.0_AppDir.zip`
desde la [versión oficial](https://github.com/rrwick/Bandage/releases/tag/v0.9.0)
y descomprímelo dentro de `tools/bandage/`, de manera que exista
`tools/bandage/Bandage_Ubuntu-x86-64_v0.9.0/usr/bin/bandage`. Luego:

```bash
bash tools/bandage/bandage.sh --version
bash tools/bandage/bandage.sh info \
  data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa
bash tools/bandage/bandage.sh load \
  data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa --draw
```

`info` imprime estadísticas. `load --draw` necesita escritorio gráfico.
Para una vista local en la interfaz, elige **Scope → Around nodes**, escribe
`u0`, distancia `2` y pulsa **Draw graph**. Para representar las orientaciones
por separado utiliza **Double**. `u0` no identifica necesariamente la misma
secuencia en grafos diferentes.

Para generar una imagen sin ventana, elige una salida nueva:

```bash
QT_QPA_PLATFORM=minimal bash tools/bandage/bandage.sh image \
  data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa \
  outputs/ejemplo-bandage.png --scope aroundnodes --nodes u0 --distance 2 \
  --names --height 1000
```

Si las letras aparecen como cuadrados con `minimal` y hay escritorio,
prueba `QT_QPA_PLATFORM=xcb`. Las vistas locales muestran una región del
grafo. Los colores y la disposición son visuales.

## Experimentos y resultados

Los genomas sintéticos principales tienen 200.000 pb. Las particiones son:

| Uso | Semillas |
|---|---|
| Entrenamiento | 101, 202, 301, 302, 303, 304 |
| Validación y ajustes exploratorios | 305, 306 |
| Prueba final reservada | 307, 308 |

Los pilotos 101 y 202 contienen 20.000 pares de lecturas cortas de 150 pb.
La extensión contiene 15.000 pares por genoma. Los volúmenes del mismo
genoma son subconjuntos anidados.

- **Piloto de volúmenes:** k=31 y 10.000, 20.000 y 30.000 lecturas en las
  semillas 101 y 202. Los grafos e informes están en
  [`piloto-200k-semilla-101/`](data/processed/piloto-200k-semilla-101/) y
  [`piloto-200k-semilla-202/`](data/processed/piloto-200k-semilla-202/).
- **k intermedios:** k=21, 25 y 31 con 30.000 lecturas. En las seis
  evaluaciones de las semillas 305 y 306, el DQN y la regla obtuvieron
  producto medio 2 en las primeras 20 y 0 % de inversiones. El azar obtuvo
  productos entre 3,000 y 3,205. Los informes detallados están en
  [`sensibilidad-k-intermedio-evaluacion-dqn.json`](data/processed/sensibilidad-k-intermedio-evaluacion-dqn.json).
- **Ventanas con k pequeños:** k=5, 9 y 11 con 2.500 lecturas. Con k=5 todas
  las candidatas evaluadas empataron. Con k=9 y k=11, DQN y regla priorizaron
  productos mínimos en las ventanas evaluadas. Con k=9 la cobertura evaluada
  fue aproximadamente 1,8 %.
  Los resultados detallados están en
  [`preparacion-k-bajo-evaluacion-ventanas.json`](data/processed/preparacion-k-bajo-evaluacion-ventanas.json).
- [`resultados/experimento-200k/`](resultados/experimento-200k/): instantánea
  de CSV e informes. `manifiesto.json`
  registra los orígenes y SHA-256. Los CSV incluyen volúmenes del piloto,
  detector topológico, episodios de ranking y resultados de puentes.
  `python scripts/exportar_resultados_200k.py --salida resultados/OTRO-NOMBRE`
  crea otra instantánea a partir de los informes en sus rutas originales.
  Algunos se esperan en `outputs/`. Las copias disponibles están en
  `originales/outputs/` y deben situarse en sus rutas originales para exportar.
- [`resultados/grafos/`](resultados/grafos/): nueve imágenes seleccionadas,
  copias estáticas de los originales:

  | Carpeta | Qué muestra |
  |---|---|
  | [`piloto-200k-semilla-101/`](resultados/grafos/piloto-200k-semilla-101/) | Grafo completo para tres volúmenes, k=31. |
  | [`sensibilidad-k-intermedio-semilla-305/`](resultados/grafos/sensibilidad-k-intermedio-semilla-305/) | Grafo completo para k=21, 25 y 31. |
  | [`preparacion-k-bajo-semilla-305/`](resultados/grafos/preparacion-k-bajo-semilla-305/) | Vistas locales de `u0` para k=5, 9 y 11, no regiones biológicamente equivalentes. |

La comprobación topológica del detector en los seis grafos de entrenamiento
con 30.000 lecturas coincidió con NetworkX: 380, 406, 436, 383, 420 y 415
bifurcaciones orientadas para las semillas 101, 202 y 301--304,
respectivamente, sin faltantes ni discrepancias de vecindad.

La auditoría exploratoria posterior con largas produjo:

| Semilla | Lecturas alineadas | Zonas orientadas | Con propuesta | Con propuesta consistente con origen |
|---:|---:|---:|---:|---:|
| 305 | 273/273 | 427 | 205 | 159 |
| 306 | 265/265 | 412 | 178 | 151 |

En las primeras 20 zonas de cada orden, las cantidades con al menos una
propuesta consistente fueron 2 para DQN, 2 para la regla y 7,1 para azar
(media de diez) en la semilla 305. En la 306 fueron 5, 5 y 7,8,
respectivamente. Son conteos de zonas, **no tasas de resolución**. Una lectura
puede aportar registros a varias zonas. La comparación es exploratoria y utiliza
los casos de validación.

La prueba técnica con semillas 711 y 712 se guardó en
[`data/processed/verificacion-flujo-limpieza-01/`](data/processed/verificacion-flujo-limpieza-01/).
En ella se entrenaron ambos modos durante 400 pasos.

## Organización del proyecto

```text
configs/                  Plantillas de configuración
data/raw/                 Datos originales locales
data/synthetic/           Genomas, lecturas y verdad sintética
data/processed/           GFA y productos de cada experimento
data/subgraphs/           Reserva local para subgrafos
src/genrl/bruijn/         k-mers, construcción GFA y alineador aproximado
src/genrl/graph/          Lectores y detección de bifurcaciones
src/genrl/env/            Entornos Gymnasium, incluido el modo ventanas
src/genrl/agent/          Red y DQN con máscaras
src/genrl/reference/      Auditoría con referencia sintética
src/genrl/prototypes/synthetic/  Simulación usada por el flujo actual
scripts/                  Comandos de simulación, entrenamiento y evaluación
checkpoints/              Modelos y resúmenes de entrenamiento
outputs/                  Informes locales
resultados/               Tablas e imágenes seleccionadas
tests/                    Pruebas automáticas con datos sintéticos
tools/bandage/            Lanzador e instalación local opcional de Bandage
```

## Pruebas y solución de problemas

- **Pruebas:** `python -m unittest discover -s tests`. Para un área concreta,
  por ejemplo: `python -m unittest discover -s tests -p 'test_branch_ranking*.py'`.
- **Salida ya existente:** los comandos de entrenamiento y varios informes
  exigen una ruta nueva. El constructor GFA general es una
  excepción y puede sobrescribir: comprueba siempre su ruta.
- **Demasiadas candidatas:** sube `--capacidad` si hay memoria suficiente o
  utiliza `--ventanas`.
- **Bandage no abre:** comprueba la instalación y la sesión gráfica. `minimal`
  sirve para generar imágenes sin ventana, no sustituye un escritorio.
- **Seguridad de datos:** verifica qué archivos compartes y evita incluir
  secuencias reales en `tests/fixtures/`.

Referencias útiles: [Gymnasium](https://gymnasium.farama.org/),
[DQN en Stable-Baselines3](https://stable-baselines3.readthedocs.io/en/master/modules/dqn.html),
[especificación GFA1](https://gfa-spec.github.io/GFA-spec/GFA1.html) y
[documentación de Bandage](https://github.com/rrwick/Bandage/wiki).

---

### Autores:

* Enzo Vásquez C.
* Catalina Lillo C.