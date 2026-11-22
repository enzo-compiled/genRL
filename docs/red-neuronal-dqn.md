# Cómo funciona la red neuronal del DQN

Esta guía presenta conceptos básicos de redes neuronales usando como ejemplo
el experimento local de priorización de bifurcaciones con Hi-C simulado.
El modelo es didáctico: todavía no procesa un grafo biológico ni datos Hi-C
reales. Describe un **prototipo anterior**, no la red del entorno actual
`RepeatResolutionEnv`; para el estado actual, ver la
[visión del proyecto](vision-del-proyecto.md).

## 1. ¿Qué es una red neuronal?

Una red neuronal es una función matemática que transforma una **entrada** en
una **salida**. Está compuesta por capas de unidades llamadas neuronas.
Las conexiones tienen números ajustables llamados **pesos**; cada neurona
también puede tener un **sesgo**.

Durante el entrenamiento esos parámetros se ajustan para que las salidas sean
más útiles para la tarea. La red no entiende el significado biológico de los
datos por sí sola: aprende relaciones a partir de los ejemplos y recompensas
que recibe.

```text
Datos de entrada → capas de la red → valores de salida
                        ↑
                 pesos y sesgos
```

## 2. ¿Qué recibe nuestra red?

El entorno [`HiCBranchEnv`](../src/genrl/prototypes/envs/hic_env.py) presenta una
bifurcación sintética con hasta tres ramas. Cada rama se describe con:

1. Si existe.
2. Su soporte de grafo simulado.
3. Si la evidencia Hi-C simulada está disponible.
4. Su soporte Hi-C simulado.

Por ejemplo, una observación inventada podría ser:

```text
Rama 0: [1, 0.8, 1, 0.7]
Rama 1: [1, 0.4, 1, 0.6]
Rama 2: [0, 0.0, 0, 0.0]
```

Las tres filas forman un vector de **12 valores**. El indicador de
disponibilidad distingue una señal ausente de un soporte observado igual a
cero. La validez real de cada rama no se entrega como entrada a la red: el
entorno utiliza esa etiqueta sintética para calcular la recompensa.

## 3. Pesos, sesgos y neuronas

Una neurona combina sus entradas con pesos y un sesgo:

```text
z = peso₁ × entrada₁ + peso₂ × entrada₂ + ... + sesgo
```

Los pesos determinan cómo influyen las entradas en esa combinación. Durante
el aprendizaje, el optimizador ajusta pesos y sesgos. Un peso aislado no
necesariamente tiene una interpretación biológica sencilla: las neuronas
funcionan conjuntamente.

## 4. Capas y función de activación

El modelo inspeccionado del experimento usa esta arquitectura:

```text
12 valores de entrada
        ↓
64 neuronas → ReLU
        ↓
64 neuronas → ReLU
        ↓
4 valores de salida
```

Las dos capas intermedias se llaman **capas ocultas**. `ReLU` es una función
de activación que devuelve cero para valores negativos y conserva los
positivos: `ReLU(z) = max(0, z)`. Añade no linealidad y permite aprender
relaciones que no se reducen a una sola combinación lineal.

El código de [`train.py`](../src/genrl/prototypes/training/train.py) solicita una
`MlpPolicy`; Stable-Baselines3 crea la red. Estas dimensiones corresponden
al modelo del entorno Hi-C inspeccionado: pueden cambiar si se modifican la
configuración, los espacios del entorno o la versión de la biblioteca.

## 5. ¿Qué devuelve la red?

Produce un valor **Q** para cada acción:

| Salida | Acción |
|---|---|
| Q₀ | Explorar primero la rama 0 |
| Q₁ | Explorar primero la rama 1 |
| Q₂ | Explorar primero la rama 2 |
| Q₃ | Abstenerse |

Ejemplo inventado:

```text
Q(rama 0)    =  0.75
Q(rama 1)    =  0.10
Q(rama 2)    = -0.80
Q(abstener)  =  0.20
```

En evaluación, el agente elige la acción con mayor Q: la rama 0. Estos
valores son **estimaciones de recompensa**, no probabilidades calibradas:
`0.75` no equivale a «75 % de probabilidad de ser correcta».

La red puede elegir una posición vacía, porque este DQN no tiene máscara de
acciones. El entorno penaliza esa elección.

## 6. ¿Cómo aprende?

Un episodio de este experimento contiene una sola decisión:

1. El entorno entrega una observación.
2. El agente elige una acción; durante el entrenamiento a veces explora
   mediante acciones aleatorias.
3. El entorno usa la verdad sintética para asignar una recompensa.
4. La experiencia se almacena temporalmente.
5. Se usan lotes de experiencias para ajustar la red.

Las recompensas actuales son +1 por elegir una rama válida, -1 por elegir
una inválida o una posición vacía y +0.2 por abstenerse. Son decisiones de
diseño didácticas, no puntuaciones biológicas.

### Memoria de experiencias

El **replay buffer** guarda transiciones como:

```text
observación, acción, recompensa, observación siguiente, fin del episodio
```

El DQN selecciona lotes de transiciones de esta memoria para aprender de ellas
más de una vez y reducir la dependencia entre experiencias consecutivas. En
el modelo inspeccionado, el tamaño del lote es 32. Este valor es configurable.

### Error, retropropagación y optimizador

Para cada experiencia, el algoritmo construye un **valor objetivo** y compara
ese objetivo con el Q que la red asignó a la acción realizada. La
**función de pérdida** resume la diferencia para un lote.

La **retropropagación** calcula cómo contribuyen los parámetros a esa
pérdida. Luego un **optimizador** ajusta los pesos y sesgos para reducirla.
La tasa de aprendizaje controla el tamaño de esos ajustes; si es demasiado
alta el aprendizaje puede ser inestable, y si es demasiado baja puede ser
lento.

### Red objetivo

DQN utiliza además una segunda red, la **red objetivo**, para calcular
objetivos de aprendizaje más estables en problemas con decisiones sucesivas.
Sus parámetros se actualizan periódicamente a partir de la red principal.
En la configuración actual del proyecto, el intervalo de actualización es
de 250 pasos.

En este entorno concreto el episodio termina tras una sola decisión, así
que el objetivo de cada transición terminal es la recompensa inmediata: no
hay una recompensa futura dentro del mismo episodio. En un entorno
secuencial, el objetivo también puede considerar el valor del estado
siguiente cuando corresponda.

## 7. Entrenar, evaluar y guardar

**Entrenar** ajusta los pesos usando los casos de entrenamiento. **Evaluar**
aplica el modelo a casos separados para observar sus decisiones sin ajustar
sus pesos. Una evaluación sobre casos nuevos del mismo generador ayuda a
medir el comportamiento en esos casos, pero no demuestra generalización
biológica.

El modelo puede guardarse en disco y cargarse en otra ejecución. Guardarlo no
conserva automáticamente el replay buffer ni todos los estados de una sesión.
Los comandos y la comparación con políticas sencillas están en
[Priorización de bifurcaciones con Hi-C simulado](priorizacion-hic.md).

## 8. Conceptos para recordar

| Concepto | Papel en este experimento |
|---|---|
| Observación | Las características simuladas de hasta tres ramas. |
| Parámetros | Pesos y sesgos que la red aprende. |
| Hiperparámetros | Configuraciones elegidas, como tamaño de lote o tasa de aprendizaje. |
| Acción | Elegir una rama para explorar primero o abstenerse. |
| Recompensa | Señal que entrega el entorno después de la acción. |
| Valor Q | Estimación de recompensa para una acción; no es una probabilidad. |
| Pérdida | Medida utilizada para ajustar las estimaciones de la red. |
| Generalización | Comportamiento ante situaciones no vistas; debe evaluarse. |

Elegir una rama en este prototipo **no borra las demás**. Antes de trabajar
con evidencia real habrá que definir cómo obtener y validar las
características biológicas y cómo medir la calidad de las decisiones.
