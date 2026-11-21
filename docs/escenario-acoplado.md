# Escenario sintético acoplado: etapa 1

## Observación y máscara

La matriz contiene hasta ocho zonas ordenadas por ambigüedad descendente y,
en empate, por identificador. Cada fila tiene exactamente estas ocho columnas:

| Índice | Nombre | Significado previsto |
|---:|---|---|
| 0 | `is_valid` | 1 si la zona existe y está activa; 0 para relleno. También define la máscara. |
| 1 | `multiplicity` | Multiplicidad relativa normalizada. |
| 2 | `rel_length_ont` | Longitud relativa al N50 de lecturas ONT. |
| 3 | `ont_span_support` | Soporte normalizado de lecturas que atraviesan la zona. |
| 4 | `ont_consensus_margin` | Margen normalizado entre el mejor y segundo soporte ONT. |
| 5 | `local_topology_deg` | Grado topológico local normalizado. |
| 6 | `hic_margin` | Margen Hi-C normalizado; 0 cuando no hay datos. |
| 7 | `hic_available` | 1 si existe información Hi-C usable; 0 si no. |

El soporte ONT y su margen son **dos columnas distintas**. Las filas de
relleno son todo ceros. En esta etapa todos los valores de las siete
características son números artificiales, no mediciones reales ni resultados
de los parsers pendientes. En particular, el soporte ONT del caso acoplado
es una puntuación sintética; no se calcula con lecturas.

## Regla del caso A → B

Hay dos zonas fijas por episodio, con dos candidatos cada una. La acción
selecciona una zona; el entorno escoge su candidato de mayor puntuación,
desempatando por identificador. La etiqueta de verdad no participa en esa
elección ni en la actualización de evidencia.

- A tiene soporte 0.9 para A1 y 0.18 para A2; A1 es el camino válido.
- B tiene soporte 0.4 para B1 y 0.6 para B2; B1 es el camino válido.
- Si se selecciona A1 **antes de procesar B**, la regla sintética añade 0.6
  al soporte B1, limitado a 1.0. El soporte y margen observados de B, y su
  ambigüedad (`1 - margen`), se actualizan en memoria.
- Si B se procesa antes, B2 tiene mayor soporte y se selecciona; el entorno
  no corrige retroactivamente la decisión cuando se procesa A.

Así, `A → B` selecciona A1 y B1; `B → A` selecciona B2 y A1. La diferencia
de recompensa total es 9 con los pesos actuales. Es una relación **inventada
para probar orden y mecánica**, no un modelo biológico de evidencia ONT.
Las mismas dos zonas aparecen con cualquier semilla: no sirve para evaluar
generalización. El caso base está formado por objetos inmutables y cada
`reset()` crea un estado nuevo. Se conservan todos los candidatos y no se
leen ni escriben grafos en disco.

## Regla propuesta para N50 sin doble conteo

Implementada de forma aislada en la etapa 2; ver
[interfaces de datos](interfaces-datos.md). Para la métrica se propone
calcular N50 sobre un conjunto explícito de caminos seleccionados que formen
una **partición sin solapamiento de las ocurrencias de segmentos**:

1. Identificar cada ocurrencia física por un identificador estable; invertir
   la orientación no crea una ocurrencia nueva.
2. Cada ocurrencia puede pertenecer a un solo camino y aparecer una sola vez
   en él. Si dos caminos comparten una ocurrencia, o un camino la repite,
   rechazar el cálculo como indeterminado en lugar de asignarla
   arbitrariamente o contarla dos veces. Copias biológicas distintas solo se
   cuentan por separado cuando sus ocurrencias estén justificadas e
   identificadas como distintas.
3. Calcular la longitud de cada camino a partir de sus segmentos, restando
   los solapamientos de secuencia entre segmentos consecutivos. Si las
   longitudes o solapamientos necesarios no se conocen, no calcular el N50.
4. Ordenar las longitudes de caminos de mayor a menor; el N50 es la longitud
   del primer camino cuya suma acumulada alcanza al menos la mitad de la suma
   de longitudes de todos los caminos seleccionados.

Esta métrica describe **solo esa selección de caminos**, no necesariamente el
genoma completo. La representación de ocurrencias en regiones repetidas y
los formatos de solapamiento deberán acordarse y probarse en la etapa 2.
