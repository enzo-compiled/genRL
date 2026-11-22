# Visión del proyecto: biología y aprendizaje por refuerzo

## Objetivo

genRL explora si un agente de aprendizaje por refuerzo puede ayudar a
**priorizar zonas ambiguas** de un grafo de ensamblaje genómico. Es un
prototipo de investigación, no un ensamblador completo ni una solución
validada biológicamente. El desarrollo inicial se hace en local; más adelante
se considera un clúster para cargas mayores.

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
No hay un pipeline automático completo para datos reales ni entrenamiento
con múltiples casos. Las decisiones del entorno se registran en memoria, sin
podar ramas ni modificar el grafo de entrada.

## Antes de entrenar con grafos sintéticos

El siguiente trabajo es conectar varios casos al entrenamiento y evaluar
su evidencia y las decisiones del agente. Habrá que separar las
secuencias de origen de entrenamiento, validación y prueba, comparar con
heurísticas sencillas y medir los resultados antes de asumir que el agente
generaliza. Un único caso fijo, o una prueba de que el modelo aprende a
memorizarlo, no basta para demostrarlo.

El flujo existente de guardado y continuación, sus requisitos de
compatibilidad y la ausencia de restauración automática del replay buffer y
el estado aleatorio se documentan en
[integración de evidencias](integracion-evidencias.md#guardado-evaluación-y-continuación).
