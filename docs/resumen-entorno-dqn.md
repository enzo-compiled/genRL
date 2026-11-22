# Entorno Gymnasium y DQN para explorar grafos de ensamblaje

> Nota: este documento describe las primeras etapas y parte de su estado es
> histórico: las afirmaciones sobre estado y pasos pendientes describen ese
> momento, no el proyecto actual. La construcción del grafo se implementó
> posteriormente en Python, no en C. Consultar la
> [visión actual](vision-del-proyecto.md) y, para el experimento posterior
> con Hi-C simulado, [Priorización de bifurcaciones](priorizacion-hic.md).

## Contexto y objetivo

El proyecto busca explorar el uso de aprendizaje por refuerzo para ayudar a
resolver bifurcaciones durante el ensamblaje genómico: ante varios caminos
posibles en un grafo, el agente tendría que aprender a favorecer los caminos
útiles y evitar los que no sirven.

Los datos previstos incluyen lecturas Illumina, Oxford Nanopore y Hi-C de una
misma especie, disponibles en FASTA. Al escribir esta etapa se preveía
construir el grafo en C; posteriormente se implementó en Python. El entorno de
aprendizaje también se desarrolla en Python con Gymnasium.

El desarrollo y las pruebas iniciales se harán localmente; el entrenamiento
a gran escala está previsto para un clúster.

## Estado actual

En esta etapa existía un entorno didáctico en
[`graph_env.py`](../src/genrl/prototypes/envs/graph_env.py). Funciona con un grafo
sintético fijo y permite practicar el ciclo de un entorno Gymnasium. **Todavía
no había un agente DQN conectado ni entrenamiento y guardado de modelos.**

El entorno actual no construye k-mers, no procesa datos reales y no descarta
caminos permanentemente. Sus resultados no son una medida de calidad de
ensamblaje.

## El grafo sintético

```text
        0  ← inicio
      /   \
     1     2
    / \    |
   3   4 ←┘
   |
   5       ← meta
```

El nodo 4 es un callejón sin salida. El nodo 5 es la meta. El camino exitoso
es `0 → 1 → 3 → 5`.

El agente observa el identificador del nodo actual y elige una acción
discreta: `0` o `1`. La acción selecciona una arista saliente por su orden,
no un identificador de nodo. Por ejemplo, desde el nodo 1, la acción 0 lleva
al nodo 3 y la acción 1 lleva al nodo 4.

| Resultado de la acción | Recompensa |
|---|---:|
| Llegar a la meta | +1.0 |
| Llegar a un callejón sin salida | -1.0 |
| Avanzar a un nodo intermedio | -0.01 |
| Intentar una arista inexistente | -0.2 |

Si la arista no existe, el agente permanece en el nodo y el intento cuenta
como un paso. Los valores son **supuestos didácticos**, no puntuaciones
biológicas.

## Cómo funciona el entorno

Un episodio es un intento de recorrer el grafo. Los tres métodos principales
de `GraphEnv` son:

- **`__init__(max_steps=10)`**: crea el entorno, define los espacios de
  observación y acción e inicializa las variables internas. El límite de pasos
  debe ser un entero positivo.
- **`reset(seed=None, options=None)`**: inicia un episodio en el nodo 0,
  reinicia el contador y devuelve la observación inicial junto con un
  diccionario de información. La semilla se pasa a Gymnasium, aunque el
  entorno actual es determinista. `options` aún no se utiliza.
- **`step(action)`**: valida y ejecuta una acción, calcula la recompensa y
  devuelve la nueva observación, recompensa, indicadores de finalización y
  datos adicionales.

La respuesta de `step` tiene esta forma:

```python
observacion, recompensa, terminado, truncado, info = env.step(accion)
```

`terminado` indica que se llegó a la meta o a un callejón sin salida.
`truncado` indica que se alcanzó el límite de pasos sin haber terminado de
forma natural. Después de cualquiera de los dos, debe llamarse a `reset` para
iniciar otro episodio.

## Cómo aprendería un agente DQN

Gymnasium define el entorno; DQN es el algoritmo que aprende a elegir
acciones. Una implementación posible para empezar es la de Stable-Baselines3,
pero aún no está integrada en el proyecto.

El ciclo previsto es:

1. El entorno presenta una observación, por ejemplo, el nodo actual.
2. El agente elige una acción; durante el entrenamiento también explora.
3. El entorno devuelve la observación siguiente y la recompensa.
4. El agente almacena experiencias y utiliza muestras de ellas para ajustar
   una red neuronal.
5. Se repiten pasos y episodios para aprender a estimar qué acciones pueden
   conducir a mayor recompensa acumulada.

En el grafo fijo, el agente podría memorizar qué acción tomar en cada nodo.
Que lo resuelva comprobaría el funcionamiento del ciclo, pero **no
demostraría que generaliza a otros grafos o a datos biológicos**.

## Memoria y persistencia

Durante el entrenamiento, los pesos de la red y el búfer de experiencias
estarían en memoria. Si el programa termina, se pierden salvo que se guarden:

| Información | Para conservarla entre ejecuciones |
|---|---|
| Pesos del modelo | Guardar el modelo en disco y cargarlo después. |
| Búfer de experiencias | Guardarlo y cargarlo por separado si se desea conservarlo. |
| Estado del episodio | No se conserva automáticamente. |
| Métricas y configuración | Guardarlas explícitamente en archivos. |

En Stable-Baselines3, guardar el modelo no guarda automáticamente el búfer de
experiencias. Para retomar entrenamientos largos también habrá que decidir qué
progreso y otros estados conservar; no debe asumirse que una ejecución
reanudada será idéntica a una ejecución ininterrumpida.

Se podría usar [`outputs/`](../outputs/) para resultados locales. Actualmente
estos mecanismos todavía no están implementados.

## Experimentar con grafos sintéticos

Una secuencia razonable de experimentos sería:

1. **Un grafo fijo:** verificar que el agente aprende el ciclo básico, que
   llega a la meta y que el modelo se puede guardar y cargar.
2. **Decenas de grafos pequeños y variados:** como primera prueba de concepto,
   se podría empezar con 50 para entrenamiento, 10 para validación y 10 para
   prueba. Son cantidades orientativas, no un mínimo ni una garantía.
3. **Más variedad y complejidad:** aumentar la cantidad y probar distintas
   bifurcaciones, longitudes, errores y repeticiones según los resultados.

Los grafos de prueba deben permanecer separados del entrenamiento y de la
elección de parámetros. Si se generan a partir de secuencias, conviene separar
las secuencias originales antes de generar fragmentos o grafos, para reducir
fugas entre conjuntos. Una forma de evaluar es generar lecturas a partir de
una secuencia conocida y conservar la información de origen; aun así, algunas
bifurcaciones pueden ser ambiguas con la evidencia disponible.

Conviene registrar, entre otras métricas, cuántos episodios llegan a la meta,
cuántos terminan en callejón y cuántos se truncan; comparar con una estrategia
aleatoria y repetir entrenamientos con distintas semillas.

## Generalización y cantidad de estados

No se puede garantizar que el agente funcione para **cualquier lectura o
grafo**. La generalización dependerá de la representación, la evidencia
disponible y la diversidad de situaciones utilizadas para entrenar y evaluar.
Las repeticiones, errores, cobertura y diferencias entre datos sintéticos y
reales pueden dificultarla.

El identificador del nodo usado ahora no describe una bifurcación y puede no
significar lo mismo en otro grafo. Para experimentar con generalización se
podrían estudiar observaciones con características locales, como conexiones
salientes, cobertura o soporte de lecturas para cada camino candidato. Son
ideas por validar, no un diseño biológico definitivo.

Más grafos y nodos pueden producir más estados y situaciones distintas. Sin
embargo, el tamaño de la entrada de la red no tiene por qué crecer con el
tamaño total del grafo: podría utilizarse una representación local de tamaño
fijo. Esto no resuelve por sí solo el aprendizaje: puede requerir más
experiencias y recursos, y la información local puede ser insuficiente.

## Próximos pasos y decisiones pendientes

1. Conectar un DQN al entorno sintético, guardar el modelo y evaluar sus
   recorridos frente a una estrategia sencilla.
2. Diseñar grafos sintéticos variados con una forma comprobable de evaluar
   las decisiones, y separar entrenamiento, validación y prueba.
3. Definir qué significa biológicamente que un camino «no sirve»: observaciones,
   acciones, recompensa, posibilidad de retroceder o descartar ramas y
   condiciones de finalización.
4. Acordar qué evidencia aportará cada tecnología de secuenciación y verificar
   los metadatos y el emparejamiento disponibles para Hi-C.
5. Definir con el equipo el acceso eficiente al grafo sin asumir que puede
   cargarse o copiarse entero en memoria.
6. Diseñar la ejecución y los checkpoints para los recursos y el almacenamiento
   del clúster.

## Recursos recomendados

- [Tutorial de DQN con PyTorch y Gymnasium](https://docs.pytorch.org/tutorials/intermediate/reinforcement_q_learning.html).
- [Documentación de DQN en Stable-Baselines3](https://stable-baselines3.readthedocs.io/en/master/modules/dqn.html).
- [Crear un entorno Gymnasium](https://gymnasium.farama.org/tutorials/gymnasium_basics/environment_creation/).
- [Entornos personalizados con Stable-Baselines3](https://stable-baselines3.readthedocs.io/en/master/guide/custom_env.html).
- [Análisis de un ensamblador basado en Q-learning](https://www.frontiersin.org/journals/bioinformatics/articles/10.3389/fbinf.2025.1633623/full):
  estudio sobre las limitaciones de los enfoques evaluados; no demuestra que
  DQN falle en todos los casos.
