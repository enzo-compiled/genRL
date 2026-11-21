# genRL: priorización de zonas repetitivas

Proyecto de investigación local para explorar DQN sobre zonas repetitivas
de grafos de ensamblaje. La primera implementación funciona únicamente con
casos sintéticos: **no es un ensamblador ni procesa datos reales**.

## Estructura

```text
configs/                  Plantillas local y clúster (aún no conectadas)
data/synthetic/           Espacio reservado para casos sintéticos
data/subgraphs/           Espacio reservado para subgrafos reales
native/                   Procesamiento en C, pendiente de integración
src/genrl/graph/          Generador sintético y características Top-K
src/genrl/env/            Entorno Gymnasium y recompensa
src/genrl/agent/          Red compartida y DQN con máscaras
src/genrl/prototypes/     Prototipos previos, conservados aparte
scripts/train.py          Entrenamiento local sintético
scripts/evaluate.py       Evaluación sobre casos sintéticos reservados
checkpoints/              Modelos locales ignorados por Git
tests/                    Pruebas de ambas generaciones de experimentos
```

Los detalles de los prototipos anteriores están en
[su documentación](src/genrl/prototypes/README.md).

## Uso local

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests
python scripts/train.py --timesteps 5000 --output checkpoints/dqn_base_local.zip
python scripts/evaluate.py checkpoints/dqn_base_local.zip
```

Para continuar un modelo guardado se puede pasar `--pretrained ruta.zip` a
`scripts/train.py`. Se cargan pesos y optimizador, pero no se conserva el
replay buffer ni el estado de los generadores; no es una continuación exacta.
Los modelos anteriores tienen espacios incompatibles.

## Qué hace la implementación

El entorno genera zonas ficticias con siete características numéricas y una
etiqueta de corrección sintética. Ordena un máximo de ocho zonas por
ambigüedad, rellena con ceros y entrega una matriz `(8, 8)`. El agente elige
una zona válida, registra una transición en memoria y la marca como procesada;
no elimina ramas ni modifica archivos. `reset()` reconstruye el caso.

La corrección y la ganancia de continuidad son datos artificiales, no se
calculan desde una referencia. Por defecto las zonas son independientes.
El escenario opcional `coupled` contiene dos zonas conectadas: resolver A
primero aporta evidencia sintética a B y cambia su decisión posterior. El
caso base es inmutable; solo cambia el estado en memoria del episodio.
No se eliminan alternativas.

```bash
python scripts/train.py --scenario coupled --timesteps 5000 --output checkpoints/dqn_coupled.zip
python scripts/evaluate.py checkpoints/dqn_coupled.zip --scenario coupled
```

El caso acoplado es fijo para todas las semillas y sirve para verificar la
dependencia, no la generalización. El DQN no elige directamente un camino:
selecciona la zona y una regla determinista elige el camino de mayor soporte.
El modelo anterior puede cargar por su forma, pero no se ha validado su
compatibilidad semántica con el nuevo escenario; se recomienda reentrenar.

El DQN aplica la máscara en exploración, predicción y objetivos Bellman. No
hay acción STOP. Se usan semillas 0–399 para entrenar y 500–599 para
evaluar, todos procedentes del mismo generador.

El [diseño del escenario acoplado](docs/escenario-acoplado.md) precisa las
columnas, la interacción y la regla propuesta para N50 sin doble conteo.

También existe un escenario `evidence` mediante la API Python para integrar
subgrafos y zonas explícitas; sus contratos y limitaciones están en
[integración de evidencias](docs/integracion-evidencias.md). No se ha
validado para ensamblajes reales ni agregado al CLI.

## Pendiente antes de usar datos reales o el clúster

- Los lectores GFA/GAF, Hi-C, FASTA y el verificador se conectan al entorno
  solo mediante zonas explícitas y las restricciones documentadas. La
  integración con el procesamiento en C sigue pendiente.
- Validar las ubicaciones de referencia y criterios de uniones con datos
  reales; la comprobación geométrica aislada no establece por sí sola
  misassemblies biológicos.
- Simplificación y extracción de subgrafos, con criterios seguros acordados;
  ninguna operación destructiva está habilitada.
- Características derivadas de evidencias reales, transiciones topológicas,
  N50 real y métricas biológicas.
- Configuración YAML ejecutable, TensorBoard, checkpoints periódicos y
  persistencia opcional del replay buffer; paralelismo y ejecución en clúster.

Las señales Hi-C son relaciones de proximidad, no pruebas directas de
adyacencia. Los datos reales permanecen fuera del repositorio. La
configuración de clúster y los valores del plan son objetivos pendientes, no
capacidades ya verificadas.
