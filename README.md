# genRL: priorización de bifurcaciones en grafos

genRL es un prototipo de investigación que explora el uso de aprendizaje por
refuerzo profundo para **ordenar bifurcaciones de un grafo de De Bruijn**.
Actualmente se trabaja con datos sintéticos y entrenamiento local; la
ejecución en clúster y la validación con datos reales quedan pendientes.

> **Alcance:** el DQN no construye un ensamblaje, no selecciona enlaces ni
> modifica o poda el grafo. Reproduce una regla topológica experimental; sus
> resultados no demuestran que una región sea biológicamente fácil de resolver.
> Las lecturas largas se analizan después y no participan en el entrenamiento.

## Contenido

1. [Cómo funciona](#cómo-funciona)
2. [Instalación](#instalación)
3. [Ejemplo completo con datos sintéticos](#ejemplo-completo-con-datos-sintéticos)
4. [Modelos preentrenados y entrenamiento](#modelos-preentrenados-y-entrenamiento)
5. [Inspección de grafos con Bandage](#inspección-de-grafos-con-bandage)
6. [Experimentos y resultados](#experimentos-y-resultados)
7. [Organización del proyecto](#organización-del-proyecto)
8. [Pruebas, Git y solución de problemas](#pruebas-git-y-solución-de-problemas)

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
las informa por separado. El agente elige una candidata pendiente por paso;
la máscara impide elegir una posición vacía o ya procesada.

La recompensa es `2 / (entradas × salidas)`: cuanto menor el producto, mayor
la recompensa. La observación ya incluye ese valor, por lo que el experimento
evalúa si el DQN sigue una regla conocida, no si la descubre ni si mejora un
ensamblaje. Las políticas de comparación son la regla de menor producto y el
azar. Los empates no cuentan como inversiones; `null` indica que no hay
pares comparables.

Hay dos modos:

- **Grafo completo:** todas las candidatas puntuables deben caber en
  `--capacidad`; si no caben, el programa falla en vez de omitirlas.
- **Ventanas:** cada episodio toma hasta `--capacidad` candidatas de un grafo,
  sin reemplazo dentro de esa muestra. Las ventanas pueden solaparse y no
  garantizan ni cobertura total ni un ranking global. La evaluación compara
  las mismas muestras para las tres políticas.

## Instalación

Se requiere Python 3.9 o posterior, `pip`, espacio en disco y acceso a las
dependencias indicadas en [`pyproject.toml`](pyproject.toml). Los comandos
siguientes son para Linux y se ejecutan **desde la raíz del proyecto**:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests
```

Activa el entorno con `source .venv/bin/activate` en cada terminal nueva.
La instalación incluye Gymnasium, Stable-Baselines3, PyTorch, NumPy,
NetworkX y Matplotlib. Por defecto se usa CPU; `--device cuda` requiere una
instalación de PyTorch y una GPU compatibles. Bandage se instala por separado,
como se explica [más abajo](#inspección-de-grafos-con-bandage).

## Ejemplo completo con datos sintéticos

Este ejemplo **entrena desde cero** con un genoma y evalúa en otro. Es una
comprobación pequeña del funcionamiento, no un entrenamiento definitivo ni
evidencia de generalización. Usa rutas nuevas: si ya existen, cambia
`ejemplo-711`, `ejemplo-712`, `ejemplo-modelo`, `ejemplo-ranking.json` y
los nombres de las demás salidas. Las semillas 307 y 308 no se usan.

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

Se toman 4.000 **lecturas individuales** de cada caso; el grafo utiliza ambas
hebras, k=21 y frecuencia mínima 3. Los GFA resultantes son
`data/processed/ejemplo-711/grafo_4000.gfa` y
`data/processed/ejemplo-712/grafo_4000.gfa`. Guarda cada experimento en una
carpeta nueva bajo `data/processed/`, junto con parámetros y procedencia.

Para datos FASTA/FASTQ propios también existe `scripts/construir_grafo.py`.
**Ese comando sobrescribe su archivo de salida**; nunca uses una ruta de
entrada ni una salida que quieras conservar. Su lector FASTQ es básico.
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
comparten lector GFA y definición topológica: la coincidencia no es una
validación biológica independiente. Para agrupar por producto de entradas y
salidas, consulta también `python scripts/medir_simplicidad.py --help`.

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

El entrenamiento crea `modelo.zip` y `entrenamiento.json`; no evalúa
automáticamente. La evaluación guarda órdenes completos, producto medio de las
primeras 20 candidatas e inversiones para DQN, regla y azar. El resumen de
entrenamiento **no es una evaluación**.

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

El alineador usa anclas de k-mers y coordenadas aproximadas, no alineación
base a base. La auditoría compara propuestas locales con el origen simulado:
una coincidencia consistente **no prueba mapeo único ni resolución**. La verdad
sintética no está disponible en datos reales.

## Modelos preentrenados y entrenamiento

Cada directorio de modelo contiene `modelo.zip` y `entrenamiento.json`.
No cargues modelos de fuentes no confiables.

| Modelo | Entrenamiento | Evaluador |
|---|---|---|
| [`prioridad-topologica-01`](checkpoints/prioridad-topologica-01/) | Seis grafos sintéticos con k=31, capacidad 512 y 5.000 pasos; escenario de grafo completo. | `scripts/evaluate_branch_ranking.py` |
| [`prioridad-ventanas-k5-9-11-2500-01`](checkpoints/prioridad-ventanas-k5-9-11-2500-01/) | 18 grafos con k=5, 9 y 11, capacidad 512 y 18.432 pasos; escenario por ventanas. | `scripts/evaluate_branch_ranking_windows.py` |

Estos archivos están presentes en la copia local y son excepciones de
`.gitignore`, pero **no se incorporan a Git automáticamente**: deben
agregarse y confirmarse. Un clon solo los contendrá después de eso.
Los resultados pueden variar con el código y las dependencias utilizados.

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
fracción muestreada: `recorrido_completo` se refiere **a la ventana**, no al
grafo entero. El registro de entrenamiento cuenta ventanas iniciadas y
candidatas distintas muestreadas, no recorridos necesariamente completos.
Usa `--help` en cada script para ver sus opciones.

## Inspección de grafos con Bandage

Los GFA se conservan en `data/processed/` para abrirlos con Bandage. El
lanzador incluido está preparado para **Bandage 0.9.0 en Linux x86-64**; el
programa descargado se mantiene local y está ignorado por Git.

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

`info` imprime estadísticas; `load --draw` necesita escritorio gráfico.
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
prueba `QT_QPA_PLATFORM=xcb`. Las vistas locales no muestran todo el grafo.
Los colores y la disposición son visuales, no coordenadas biológicas ni
cobertura; los GFA de estos experimentos no contienen etiquetas de cobertura.
Bandage no demuestra por sí solo que un enlace sea correcto.

## Experimentos y resultados

Los genomas sintéticos principales tienen 200.000 pb. Las particiones son:

| Uso | Semillas |
|---|---|
| Entrenamiento | 101, 202, 301, 302, 303, 304 |
| Validación y ajustes exploratorios | 305, 306 |
| Prueba final reservada | 307, 308 |

Los pilotos 101 y 202 contienen 20.000 pares de lecturas cortas de 150 pb;
la extensión contiene 15.000 pares por genoma. Los volúmenes del mismo
genoma son anidados, no genomas independientes. No uses las semillas de
prueba para elegir umbrales, modelos o hiperparámetros.

- **Piloto de volúmenes:** k=31 y 10.000, 20.000 y 30.000 lecturas en las
  semillas 101 y 202. Los grafos e informes están en
  [`piloto-200k-semilla-101/`](data/processed/piloto-200k-semilla-101/) y
  [`piloto-200k-semilla-202/`](data/processed/piloto-200k-semilla-202/).
- **k intermedios:** k=21, 25 y 31 con 30.000 lecturas. En las seis
  evaluaciones de las semillas 305 y 306, el DQN y la regla obtuvieron
  producto medio 2 en las primeras 20 y 0 % de inversiones; azar obtuvo
  productos entre 3,000 y 3,205. Los informes detallados están en
  [`sensibilidad-k-intermedio-evaluacion-dqn.json`](data/processed/sensibilidad-k-intermedio-evaluacion-dqn.json).
- **Ventanas con k pequeños:** k=5, 9 y 11 con 2.500 lecturas. Con k=5 todas
  las candidatas evaluadas empataron; con k=9 la cobertura evaluada fue
  aproximadamente 1,8 %. Los resultados detallados están en
  [`preparacion-k-bajo-evaluacion-ventanas.json`](data/processed/preparacion-k-bajo-evaluacion-ventanas.json).
- [`resultados/experimento-200k/`](resultados/experimento-200k/): instantánea
  de CSV e informes, no se actualiza automáticamente. `manifiesto.json`
  registra los orígenes y SHA-256. Los CSV incluyen volúmenes del piloto,
  detector topológico, episodios de ranking y resultados de puentes.
  `python scripts/exportar_resultados_200k.py --salida resultados/OTRO-NOMBRE`
  crea otra instantánea si todos los informes originales están disponibles;
  algunos están en `outputs/` y son locales.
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
(media de diez) en la semilla 305; en la 306 fueron 5, 5 y 7,8,
respectivamente. Son conteos de zonas, **no tasas de resolución**. Una lectura
puede aportar registros a varias zonas y la comparación usa validación, no
una prueba final independiente.

La prueba técnica con semillas nuevas 711 y 712 se guardó en
[`data/processed/verificacion-flujo-limpieza-01/`](data/processed/verificacion-flujo-limpieza-01/).
Entrenó ambos modos durante 400 pasos; no reemplaza los modelos del proyecto.
Los pesos de esa prueba están ignorados por Git.

## Organización del proyecto

```text
configs/                  Plantillas; no configuran aún los scripts
data/raw/                 Datos originales locales, ignorados por Git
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
checkpoints/              Modelos; solo dos seleccionados no están ignorados
outputs/                  Informes locales ignorados por Git
resultados/               Tablas e imágenes seleccionadas
tests/                    Pruebas automáticas con datos sintéticos
tools/bandage/            Lanzador e instalación local opcional de Bandage
native/                   Reserva histórica para C, no usada por el flujo actual
```

## Pruebas, Git y solución de problemas

- **Pruebas:** `python -m unittest discover -s tests`. Para un área concreta,
  por ejemplo: `python -m unittest discover -s tests -p 'test_branch_ranking*.py'`.
- **Salida ya existente:** los comandos de entrenamiento y varios informes
  exigen una ruta nueva; elige otro nombre. El constructor GFA general es una
  excepción y puede sobrescribir: comprueba siempre su ruta.
- **Demasiadas candidatas:** sube `--capacidad` si hay memoria suficiente o
  utiliza `--ventanas`; el segundo caso no produce un ranking global.
- **Bandage no abre:** comprueba la instalación y la sesión gráfica. `minimal`
  sirve para generar imágenes sin ventana, no sustituye un escritorio.
- **Seguridad de datos:** `data/raw/`, `data/subgraphs/`, `outputs/` y los
  checkpoints nuevos están ignorados; `data/synthetic/` y `data/processed/`
  **no** lo están. Revisa `git status` y tamaños antes de agregar archivos.
  No subas secuencias reales por accidente ni datos reales a `tests/fixtures/`.
- **Informe local:** `ciencias_genoma/` no forma parte del flujo y no debe
  subirse. Al no estar necesariamente ignorado, evita incluirlo con `git add .`.
- **Clúster:** `configs/` contiene plantillas, pero no existe aún un flujo
  de ejecución en clúster configurado. No asumas que las rutas locales existen
  allí.

Referencias útiles: [Gymnasium](https://gymnasium.farama.org/),
[DQN en Stable-Baselines3](https://stable-baselines3.readthedocs.io/en/master/modules/dqn.html),
[especificación GFA1](https://gfa-spec.github.io/GFA-spec/GFA1.html) y
[documentación de Bandage](https://github.com/rrwick/Bandage/wiki).
