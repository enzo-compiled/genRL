# Priorización de bifurcaciones con evidencia Hi-C simulada

## Objetivo y alcance

Este experimento local estudia una pregunta simplificada: **¿qué rama explorar
primero, o conviene abstenerse?** Elegir una rama no modifica ni elimina las
otras. El experimento no genera una lista ordenada completa y no implementa
retroceso, poda ni ensamblaje.

El entorno [`HiCBranchEnv`](../src/genrl/prototypes/envs/hic_env.py) es un ejemplo
didáctico para Gymnasium y DQN. No lee datos Hi-C, no simula contactos físicos,
no construye grafos de De Bruijn y no evalúa calidad biológica. Sus señales
numéricas son inventadas y sus resultados no se pueden trasladar directamente
a los datos de laurel.

## Un episodio

Cada episodio representa **una sola decisión**, no un recorrido por un grafo.
Hay entre dos y tres ramas candidatas y una verdad sintética oculta. Cada rama
existe en el caso o es una posición vacía. Según el caso, una o más ramas son
válidas: una rama no seleccionada no se considera por ello inexistente.

Por cada una de las tres posiciones la observación contiene:

1. `existe`: si hay una rama en esa posición.
2. `soporte_grafo`: valor sintético entre 0 y 1.
3. `hic_disponible`: indica si hay una señal Hi-C simulada.
4. `soporte_hic`: valor sintético entre 0 y 1; es 0 cuando no hay señal.

Así se distingue un soporte Hi-C observado de valor cero de uno **ausente**.
El orden de las ramas se mezcla. La etiqueta de validez y el tipo de caso no
están en la observación; se usan para la recompensa y las métricas.

Las acciones 0, 1 y 2 eligen una posición de rama; la acción 3 se abstiene.
La acción elegida termina el episodio:

| Resultado | Recompensa |
|---|---:|
| Elegir una rama válida según la verdad sintética | +1 |
| Elegir otra rama o una posición vacía | -1 |
| Abstenerse | +0.2 |

El `+0.2` es un supuesto del experimento, **no una regla biológica** ni una
medida de incertidumbre. Bajo estas recompensas, y si se conociera la
probabilidad de acierto para una rama, elegirla tendría mayor recompensa
esperada que abstenerse solo cuando esa probabilidad supera 0.6. Los valores Q
del DQN no son probabilidades calibradas. Además, como el episodio tiene un
solo paso, esta tarea se parece a un *bandido contextual*: no demuestra que
RL aporte frente a métodos más sencillos de clasificación o puntuación.

## Casos generados

Las semillas de casos están separadas en entrenamiento (0–399), validación
(400–499) y prueba (500–599). Cada caso se reconstruye de forma determinista:

- `single`: una rama válida; ambas señales tienden a favorecerla.
- `multiple`: dos ramas válidas; puede haber dos o tres ramas en total.
- `missing`: una rama válida y señal Hi-C ausente para todas las ramas.
- `conflict`: una rama válida; la señal de grafo tiende a favorecerla y la
  señal Hi-C tiende a favorecer una rama inválida.

Los valores se generan con ruido: las tendencias no garantizan que la señal
observada tenga ese orden en todos los casos. Los tipos se reparten
artificialmente y no representan su frecuencia en datos reales. Las semillas
distintas evitan reutilizar el mismo caso exacto, pero todos proceden del mismo
generador; esto no prueba generalización entre genomas ni independencia
biológica.

## Entrenar y evaluar

Tras instalar el proyecto según el [README](../README.md):

```bash
python -m genrl.prototypes.training.train --env hic --timesteps 20000 --seed 0 --output outputs/dqn_hic
python -m genrl.prototypes.evaluation.evaluate outputs/dqn_hic.zip --env hic --split val
python -m genrl.prototypes.evaluation.evaluate outputs/dqn_hic.zip --env hic --split test
```

Usar validación para elegir diseño e hiperparámetros; reservar prueba para la
evaluación final. Estos comandos crean un modelo nuevo: el modelo anterior
de `branch` no es compatible con los nuevos espacios de observación y acción.
El modelo guardado no incluye automáticamente el búfer de experiencias.

La evaluación recorre cada caso del conjunto una vez para cada política:

- **DQN:** selecciona de forma determinista la acción con mayor valor aprendido.
- **Evidencia:** elige la rama con mayor media de soportes de grafo y Hi-C
  disponibles; si falta Hi-C, usa solo grafo. Es una heurística, no un oráculo.
- **Azar:** elige uniformemente entre ramas existentes; no se abstiene.
- **Abstención:** se abstiene siempre.

Se reportan elecciones válidas, incorrectas, posiciones inexistentes,
abstenciones y recompensa media, también por tipo de caso. El azar y la regla
de evidencia no se abstienen, así que las comparaciones de recompensa dependen
de las recompensas fijadas. Repetir entrenamientos con diferentes semillas y
comparar condiciones de forma controlada antes de sacar conclusiones.

## Límites y pasos siguientes

- Hi-C mide contactos asociados a proximidad espacial, **no garantiza adyacencia
  lineal**. Un conteo real requiere interpretar mapeo, sesgos y repetidos.
- Revisar localmente si se conserva el emparejamiento de lecturas Hi-C; no
  hace falta compartir los datos confidenciales.
- Acordar con el equipo la escala de los candidatos y cómo asociar contactos
  a segmentos o caminos del grafo construido en Python.
- Diseñar ejemplos sintéticos más realistas y evaluación con referencias
  conocidas, evitando fugas entre genomas de entrenamiento y prueba.
- Explorar recompensas, abstención y casos sin solución observable; este
  prototipo no calibra confianza ni mide cuándo abstenerse es apropiado.
- Comparar con clasificadores y heurísticas, y añadir decisiones secuenciales
  solo si existe una tarea que requiera planificar.

Como referencia para el uso conjunto de grafos de ensamblaje y contactos Hi-C,
ver [SALSA2](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1007273).
