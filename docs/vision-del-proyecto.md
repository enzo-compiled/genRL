# Visión del proyecto: biología y aprendizaje por refuerzo

## Objetivo

genRL explora si un agente de aprendizaje por refuerzo puede ayudar a
**priorizar zonas ambiguas** de un grafo de ensamblaje genómico. Es un
prototipo de investigación, no un ensamblador completo ni una solución
validada biológicamente. El desarrollo inicial se hace en local; más adelante
se considera un clúster para cargas mayores.

El alcance prioritario actual es estudiar el **orden de atención de las
zonas**, no recorrer el grafo para producir un ensamblaje completo. Un agente
que elija aristas sucesivas y construya contigs queda como posible trabajo
futuro; no se presupone que la priorización actual lo resuelva.

El experimento actual usa genomas sintéticos, seis grafos de entrenamiento y
dos de validación. El DQN aprende a priorizar bifurcaciones por un producto
topológico; las largas se utilizan después en una comprobación exploratoria,
no en el entrenamiento. Resultados y límites:
[experimento 200k](../data/processed/extension-200k/README.md).

## Parte biológica: del ADN a un grafo

Los datos previstos incluyen lecturas Illumina, Oxford Nanopore (ONT) y Hi-C
de una misma especie. Las lecturas aportan secuencia y posibles conexiones;
Hi-C aporta información sobre proximidad física. Un contacto Hi-C **no
demuestra por sí solo adyacencia lineal** en el genoma y puede tener sesgos.

Las regiones repetitivas pueden generar bifurcaciones en el grafo: varias
conexiones son posibles y la evidencia puede no bastar para distinguirlas.
Una rama alternativa no es necesariamente falsa; podría corresponder a una
copia real, una variante o un haplotipo. La selección de un candidato en un
episodio no debe confundirse con eliminar las demás posibilidades.

### Construcción inicial del grafo

El procesamiento inicialmente planeado en C se implementó en **Python** en
[`src/genrl/bruijn/`](../src/genrl/bruijn/):

1. Se leen secuencias FASTA o FASTQ de cuatro líneas por registro, incluso
   comprimidas con gzip. El lector FASTQ es básico y no valida por completo
   la estructura ni la calidad de los registros.
2. Se cuentan k-mers: fragmentos de longitud `k`.
3. En esta implementación, los nodos son secuencias de longitud `k-1` y los
   k-mers corresponden a aristas dirigidas.
4. Se compactan caminos lineales en *unitigs* y se exportan segmentos y enlaces
   a GFA. Los comandos de construcción y visualización están en
   [`scripts/`](../scripts/).

El umbral de frecuencia puede descartar k-mers poco frecuentes; el grafo
generado, por tanto, no necesariamente conserva todas las secuencias de
entrada. El constructor escribe un nuevo GFA y **sobrescribe la ruta de salida
si ya existe**: usar una ruta distinta de las entradas y de resultados que se
quieran conservar. Es una implementación inicial, no un ensamblador validado
ni una demostración de escalabilidad para grandes volúmenes.

Por separado, existen lectores experimentales para grafos, alineamientos,
referencia y contactos Hi-C. Un verificador compara uniones contra ubicaciones
proporcionadas y calcula continuidad cuando existe información suficiente.
Sus resultados son geométricos y dependen de la calidad de la referencia y
los mapeos; no constituyen una validación biológica completa. Los formatos
admitidos y sus límites se describen en [interfaces de datos](interfaces-datos.md).

## Parte de aprendizaje por refuerzo: priorizar zonas

La pregunta del agente es: **¿qué zona ambigua conviene procesar primero?**
El entorno usa Gymnasium y el agente emplea DQN con Stable-Baselines3.
En el flujo actual `branch_ranking_v1`, las candidatas son bifurcaciones
orientadas con entradas, las observaciones incluyen sus características
topológicas, y la acción elige una candidata pendiente. La recompensa
`2 / (entradas × salidas)` favorece productos menores; no usa largas, Hi-C
ni referencia. Este flujo no elige enlaces ni modifica el grafo. En validación
reprodujo la regla de producto, sin demostrar ventaja biológica.

### Escenarios anteriores conservados

Los siguientes detalles corresponden a `independent`, `coupled` y `evidence`,
no al experimento actual:

- **Observación:** matriz `(8, 8)` con hasta ocho zonas. Cada fila contiene
  validez, multiplicidad, longitud relativa, soporte y margen de lecturas,
  topología, margen Hi-C y disponibilidad Hi-C.
- **Acción:** seleccionar una zona. La máscara excluye posiciones vacías y
  zonas ya procesadas; se aplica durante exploración, predicción y aprendizaje.
- **Selección del enlace:** en `evidence` la hace una heurística, no el DQN:
  prioriza soporte de lecturas y usa Hi-C como desempate si está disponible.
- **Recompensa:** combina términos experimentales de unión, continuidad y
  zonas procesadas. El último es un indicador de progreso, no una medición
  directa de ambigüedad biológica.

Los escenarios actuales son:

| Escenario | Función y alcance |
|---|---|
| `independent` | Casos sintéticos con zonas independientes. |
| `coupled` | Caso sintético fijo en el que una decisión cambia la evidencia de otra zona y el orden importa. |
| `evidence` | Caso fijo construido con datos explícitos de grafo, alineamientos, referencia y Hi-C opcional. |

En `evidence` aún no se actualiza la evidencia de zonas vecinas al procesar
una zona. Marcarla como procesada no demuestra que su ambigüedad biológica
se haya resuelto. Véanse [escenario acoplado](escenario-acoplado.md) e
[integración de evidencias](integracion-evidencias.md) para los detalles.

## Cómo se conectan

```text
Lecturas → k-mers → grafo de De Bruijn → unitigs / GFA
                                               │
Alineamientos de lecturas ─────────────────────┤
Contactos Hi-C, si existen ────────────────────┤
                                               ▼
                         Zonas y candidatos explícitos
                                               │
                                               ▼
                      Características normalizadas (8 × 8)
                                               │
                                               ▼
                              DQN prioriza una zona
                                               │
                                               ▼
                   Heurística selecciona un enlace candidato
                                               │
                                               ▼
                    Evaluación y actualización en memoria
```

La referencia, cuando se proporciona, sirve para evaluar uniones y calcular
la recompensa; no participa en la selección del candidato ni en la
observación. En el CLI actual de `evidence` se requiere el archivo FASTA de
referencia, aunque una unión puede quedar indeterminada si faltan ubicaciones.

Un adaptador experimental prepara zonas topológicas, alineamientos exactos
restringidos y ubicaciones para un caso sintético; requiere una cobertura
única explícita y no garantiza mapeos únicos en todo el grafo. Sus reglas y
limitaciones están en
[integración de evidencias](integracion-evidencias.md#adaptador-sintético-local).
No hay un pipeline automático completo para datos reales. Hay entrenamiento
con múltiples casos sintéticos; las decisiones de estos escenarios anteriores
se registran en memoria, sin podar ramas ni modificar el grafo de entrada.

## Estado y siguientes pasos

Ya se entrenó con seis grafos y se comparó con una regla sencilla y azar en
dos grafos de validación. Permanecen dos genomas reservados para prueba final.
El número de casos y entrenamientos es pequeño y todavía no permite asumir
generalización. Es necesario definir y congelar un protocolo antes de usar
prueba, y evaluar con señales biológicas más fiables.

El flujo existente de guardado y continuación, sus requisitos de
compatibilidad y la ausencia de restauración automática del replay buffer y
el estado aleatorio se documentan en
[integración de evidencias](integracion-evidencias.md#guardado-evaluación-y-continuación).

## Evaluación por etapas

La comparación formal con ensambladores completos como Flye y SPAdes puede
quedar para después del desarrollo y entrenamiento inicial. No obstante,
conviene definir desde el principio las métricas y los conjuntos separados,
y comparar durante el desarrollo el DQN con azar y heurísticas sencillas
**sobre los mismos casos y la misma tarea de priorización**. La validación
sirve para elegir el diseño y los parámetros; el conjunto de prueba se reserva
para una evaluación final después de esas decisiones. Repetir entrenamientos
con distintas semillas y reportar resultados por caso y agregados.

En primer lugar se evaluará la priorización: calidad y disponibilidad de la
evidencia, decisiones compatibles, incompatibles e indeterminadas, efecto del
orden y costo de ejecución, sin convertir una unión indeterminada en acierto o
error. Las métricas de continuidad son experimentales y no sustituyen una
evaluación de ensamblaje completo. Se deben diseñar casos donde existan varias
zonas y el orden pueda tener un efecto medible.

En los escenarios anteriores, `comparar_politicas.py` permite comparar un checkpoint con azar,
mayor ambigüedad y mayor margen de lecturas en los mismos escenarios; sus
reglas, salidas y limitaciones están en
[README](../README.md#comparar-políticas). `evidence` admite conjuntos
sintéticos de varios casos, pero esto no reemplaza una validación biológica.
El flujo actual usa `evaluate_branch_ranking.py` para la comparación con
producto y azar; sus resultados están en
[resultados](../resultados/experimento-200k/README.md).

Una comparación formal de **ensamblajes completos** con Flye o SPAdes requiere
una salida comparable, datos adecuados, condiciones de cómputo documentadas
y métricas de calidad y recursos aplicables a todos los métodos. Mientras genRL
solo priorice zonas y no produzca ensamblajes completos, no se puede afirmar
una comparación equivalente de calidad de contigs ni una mejora sobre esos
ensambladores. Esa comparación queda condicionada al trabajo futuro o a una
integración con un flujo que sí produzca una salida comparable.

### Antes de usar datos reales en clúster

El prototipo aún no está listo para afirmar que un entrenamiento con datos
Illumina, ONT y Hi-C será válido o escalable. Faltan, como mínimo: acordar y
verificar formatos y preparación locales sin compartir datos confidenciales;
producir zonas, alineamientos, cobertura, contactos y ubicaciones fiables para
el subconjunto GFA/GAF admitido; definir normalización y validación cuando no
haya referencia; preparar casos reales separados y reportar su calidad; y
medir memoria y tiempo con un subconjunto autorizado. El adaptador sintético
de coincidencias exactas no es un alineador de lecturas reales.

También se necesita conocer el gestor de trabajos, recursos, rutas y entorno
del clúster; las plantillas actuales no lanzan trabajos. La portabilidad del
checkpoint no restaura el replay buffer ni el estado aleatorio. Una prueba
pequeña autorizada puede ayudar a identificar requisitos, pero no equivale a
validar un entrenamiento completo o la calidad biológica.
