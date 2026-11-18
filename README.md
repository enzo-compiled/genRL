# genRL: estructura inicial

Proyecto de entrenamiento local para explorar aprendizaje por refuerzo sobre
datos de secuenciacion. El entrenamiento a gran escala se ejecutara en un
cluster. Hay entornos Gymnasium didacticos y entrenamiento DQN local; el
procesamiento de secuencias en C y el uso de datos reales aun no estan implementados.

## Organizacion

```text
configs/                  Configuraciones propuestas para local y cluster
data/                     Ubicaciones opcionales para datos locales
native/                   Procesamiento en C: k-mers y grafo de De Bruijn
src/genrl/
  data/                   Acceso a los resultados del procesamiento en C
  envs/                   Entorno Gymnasium sintetico
  agents/                 Futuro agente DQN
  training/               Entrenamiento y checkpoints
  evaluation/             Evaluacion de experimentos
scripts/local/            Lanzamiento local
scripts/cluster/          Lanzamiento en el gestor del cluster
tests/                    Pruebas Python y datos sinteticos
outputs/                  Resultados locales; no se versionan
```

Los entornos y el entrenamiento son experimentos sinteticos, no un ensamblador.

## Primer entorno: grafo sintetico

`GraphEnv` es un ejercicio para aprender a tomar decisiones en bifurcaciones,
no un ensamblador ni un grafo de De Bruijn real:

```text
       0
     /   \
    1     2
   / \    |
  3   4 <-+
  |
  5
```

El episodio empieza en 0. La observacion es el numero del nodo actual y la
accion 0 o 1 selecciona una arista saliente por su orden: desde 0, por ejemplo,
0 lleva a 1 y 1 lleva a 2. La meta conocida es 5; el nodo 4 es un callejon sin
salida. Las acciones no modifican el grafo ni descartan caminos permanentemente.

Las recompensas son deliberadamente sencillas: +1 al llegar a la meta, -1 al
llegar al callejon, -0.01 por un avance intermedio y -0.2 por intentar una
arista inexistente. En este ultimo caso el agente permanece en el nodo y el
paso cuenta para el limite. El episodio termina al llegar a 4 o 5, o se trunca
despues de `max_steps` pasos (10 por defecto). Estos valores son supuestos
didacticos, no una medida de calidad biologica.

Para instalar y probar el entorno en un entorno virtual:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests
```

Ejemplo de uso:

```python
from genrl.envs.graph_env import GraphEnv

env = GraphEnv()
observacion, info = env.reset(seed=42)
for accion in (0, 0, 0):
    observacion, recompensa, terminado, truncado, info = env.step(accion)
    print(observacion, recompensa, terminado, truncado, info)
    if terminado or truncado:
        break
env.close()
```

## Entrenar y evaluar un DQN (grafo sintetico)

Usa DQN de Stable-Baselines3 sobre `GraphEnv`. El modelo se guarda en disco
y se puede cargar despues; el replay buffer no se guarda.

```bash
python -m genrl.training.train --output outputs/dqn_graph --timesteps 5000
python -m genrl.evaluation.evaluate outputs/dqn_graph.zip
```

La evaluacion compara el agente con acciones al azar. Como el grafo es fijo,
resolverlo comprueba el ciclo entrenar-guardar-evaluar, no que generalice.

## Entorno con grafos variables (`BranchEnv`)

Cada episodio usa un grafo sintetico distinto: una cadena de bifurcaciones con
una rama correcta y ramas falsas que terminan el episodio. En cada bifurcacion
el agente observa, por rama, `[existe, soporte]`, con `soporte` en 0..1. El
soporte de la rama correcta es en promedio mayor pero ruidoso, asi que algunos
casos son ambiguos. El orden de las ramas es aleatorio y la verdad solo se usa
para la recompensa. Es una hipotesis didactica sobre que podria ver el agente,
no una medida biologica.

Los grafos se generan desde semillas separadas en `SPLITS` (`train`, `val`,
`test`), sin solapamiento.

```bash
python -m genrl.training.train --env branch --timesteps 30000 --output outputs/dqn_branch
python -m genrl.evaluation.evaluate outputs/dqn_branch.zip --env branch --split test --episodes 500
```

La evaluacion compara el DQN con acciones al azar y con un oraculo que elige
la rama de mayor soporte. El oraculo es una referencia heuristica, no un
limite teorico.

## Priorizacion con evidencia Hi-C simulada

`HiCBranchEnv` representa una unica decision sintetica: explorar primero
una rama o abstenerse, sin eliminar las demas. Combina una senal sintetica de
grafo con una de Hi-C que puede estar ausente o ser contradictoria. Se compara
el DQN con reglas sencillas en casos separados de los usados para entrenar.

```bash
python -m genrl.training.train --env hic --timesteps 20000 --output outputs/dqn_hic
python -m genrl.evaluation.evaluate outputs/dqn_hic.zip --env hic --split test
```

La evaluacion recorre cada caso del conjunto una vez; no utiliza `--episodes`.
Los detalles, supuestos y limites estan en
[Priorizar bifurcaciones con Hi-C simulado](docs/priorizacion-hic.md).

El DQN todavia no se usa con datos reales. Un grafo real requerira definir observaciones
generalizables, como reconocer buenos caminos y como acceder a los datos en C;
el identificador de nodo usado aqui solo sirve para este ejemplo fijo.

## Flujo previsto

```text
FASTA + metadatos de biblioteca
             |
             v
       native/ (C)
  k-mers y grafo de De Bruijn
             |
             v
  frontera C/Python por definir
             |
             v
 src/genrl/data/ -> entorno Gymnasium -> agente DQN
                                           |
                                           v
                           entrenamiento y evaluacion
```

La frontera podria ser un formato de archivo, un ejecutable o una biblioteca
nativa; no se ha elegido ninguna opcion. El formato y la propiedad de los datos
deben acordarse antes de implementarla. No se presupone que todo el grafo
quepa en memoria ni que Python deba copiarlo entero.

El mismo codigo de entrenamiento deberia servir para las pruebas locales y
el cluster; cambian la configuracion, las rutas y los recursos. Los archivos
en `configs/` son esquemas comentados, no configuraciones ejecutables.

## Datos

Se esperan datos Illumina, Oxford Nanopore y Hi-C de una misma especie en
FASTA. Mantener el origen, la muestra, la biblioteca y cualquier informacion
de emparejamiento disponible en metadatos; un FASTA no garantiza por si solo
que se conserve toda la informacion necesaria para relacionar lecturas Hi-C.
Las asociaciones y su formato deben verificarse con los datos originales.

Usar secuencias sinteticas pequenas para pruebas y un subconjunto autorizado
para pruebas locales. Los datos reales, grafos procesados y resultados no se
versionan. En el cluster, configurar rutas al almacenamiento apropiado sin
codificarlas en los modulos.

## Decisiones pendientes

- Definir el objetivo biologico y la unidad de entrenamiento y evaluacion.
- Definir observaciones, acciones, recompensas, terminacion y truncamiento
  para el entorno biologico y su relacion con el grafo real.
- Definir el papel de cada tecnologia de secuenciacion y la informacion Hi-C.
- Acordar la interfaz C/Python, el formato del grafo y su acceso eficiente.
- Elegir la implementacion DQN, sus dependencias y las versiones compatibles.
- Definir particiones que eviten fugas entre entrenamiento y evaluacion.
- Conocer el gestor de trabajos, almacenamiento y recursos del cluster.

No interpretar el entrenamiento sintetico como validacion del ensamblaje real.
