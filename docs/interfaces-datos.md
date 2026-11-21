# Interfaces aisladas de datos: etapa 2

Estos módulos funcionan independientemente de `RepeatResolutionEnv` y también
se utilizan en el adaptador experimental de
[integración de evidencias](integracion-evidencias.md). No modifican archivos.
Son lectores deliberadamente
restringidos para pruebas pequeñas, no implementaciones completas de GFA/GAF
ni una validación de ensamblaje real.

## Grafo y alineamientos

```python
from genrl.graph.gfa_parser import load_gfa
from genrl.graph.alignment_parser import load_gaf

graph = load_gfa("graph.gfa")
alignments = load_gaf("reads.gaf", graph)
```

`load_gfa` lee texto ASCII separado por tabulaciones: comentarios `#`,
cabeceras vacías o `VN:Z:1.0`, `1.1`, `1.2`, segmentos `S` y enlaces `L`.
Para segmentos acepta secuencia o `*` y la etiqueta opcional `LN:i` (longitud
positiva, consistente con la secuencia si está disponible). Para enlaces acepta
orientaciones `+`/`-` y CIGAR sintáctico o `*`. Comprueba identificadores
duplicados y que los extremos existan. Conserva el CIGAR como texto; no
comprueba que el solapamiento corresponda a las secuencias. Otros registros,
etiquetas o campos se rechazan con `ValueError`: esto incluye GFA2, caminos
`P`, etiquetas de cobertura y metadatos comunes que no estén en este subconjunto.

`load_gaf` requiere exactamente los 12 campos obligatorios y recorridos
explícitos como `>a<b`; verifica rangos, orientación, calidad e identificadores
de segmentos. Rechaza recorridos por nombre de camino, subrangos, registros
sin recorrido y todas las etiquetas opcionales (incluido `cg`). No comprueba
si el recorrido está respaldado por enlaces ni que `path_length` corresponda
al grafo; tampoco interpreta CIGAR o calcula soporte de lecturas. Una fila
por alineamiento se conserva sin deduplicar: no debe interpretarse su número
como conteo de lecturas únicas. Los errores incluyen archivo y línea.

## Contactos Hi-C

```python
from genrl.graph.hic import load_contacts

contacts = load_contacts("hic.tsv", scale=100.0)
signal = contacts.support("node_a", "node_b")
print(signal.value, signal.has_hic)
```

La tabla tiene cabecera exacta `node_a`, `node_b`, `contacts`, separada por
tabulaciones; se puede indicar otro delimitador explícitamente. Los pares
son no dirigidos, los duplicados (incluido el par invertido) se rechazan y
los contactos deben ser finitos y no negativos. La escala debe elegirse
explícitamente: `value = min(contacts / scale, 1.0)` para `scale > 0`.
Esto es una escala de saturación, **no** corrección de sesgos ni un método
validado biológicamente.

Un par presente con conteo cero devuelve `(value=0.0, has_hic=1.0)`; un par
sin fila devuelve `(0.0, 0.0)`. La ausencia de una fila se considera dato no
disponible, no contacto nulo. Si no existe archivo Hi-C, el llamador debe
tratar la fuente como ausente; no se ocultan errores de lectura de archivos.
Hi-C no implica adyacencia directa.

## Referencia y uniones

```python
from genrl.reference.fasta import load_fasta
from genrl.reference.verifier import OrientedSegment, Placement, check_join

reference = load_fasta("reference.fa")
placements = {
    "a": [Placement("chr1", 10, 20, "+")],
    "b": [Placement("chr1", 20, 30, "+")],
}
result = check_join(
    OrientedSegment("a", "+"), OrientedSegment("b", "+"),
    placements=placements, reference=reference, max_gap=0, max_overlap=0,
)
```

FASTA acepta secuencias IUPAC y usa el primer token del encabezado como
identificador. `Placement` usa coordenadas de referencia **0-based,
semiabiertas**, y orientación de cada segmento respecto de la referencia.
Los límites se validan contra la longitud FASTA. El llamador debe proporcionar
ubicaciones **completas y fiables** por segmento y conservar todos los
mapeos alternativos; el verificador no alinea ni compara secuencias, comprueba
cobertura ni calidad de mapeo. Si no se conoce ese conjunto completo, no debe
considerarse concluyente el resultado.

Con exactamente una ubicación por segmento distinto, `check_join` devuelve
`compatible` si comparten referencia, orientación de recorrido y orden, y
su distancia está entre `-max_overlap` y `max_gap`, inclusive. Devuelve
`incompatible` si esos criterios fallan; posiciones ausentes, múltiples
o una unión del mismo identificador son `indeterminada`. Los márgenes deben
ser enteros no negativos seleccionados explícitamente. Son criterios geométricos
condicionados a la referencia y mapeos; `incompatible` no es una prueba
independiente de un error biológico. Identificadores de referencia inexistentes
y coordenadas inválidas producen `ValueError`.

## Continuidad

`continuity_metrics` recibe `SelectedPath(occurrences, overlaps)` con una
`Occurrence(occurrence_id, length)` por ocurrencia física y un solapamiento
en bases por cada par consecutivo. Las ocurrencias de copias distintas deben
tener identificadores distintos y justificados por el llamador. El llamador
también debe asegurar que las longitudes y solapamientos representan las
secuencias seleccionadas; no se infieren del GFA ni de un CIGAR.

Rechaza como **indeterminada** cualquier ocurrencia repetida dentro de un
camino o compartida entre caminos, longitud o solapamiento desconocido, o
solapamientos que se superponen dentro de un segmento intermedio. Entradas
estructuralmente inválidas producen `ValueError`. Para entradas válidas, la
longitud es suma de segmentos menos solapamientos y N50 es la longitud del
primer camino que alcanza la mitad del total al ordenar de mayor a menor.
Se calcula solo sobre los caminos seleccionados, no el genoma completo.

Estas interfaces no modelan aún alelos, haplotipos, alineamientos parciales,
grafos cíclicos, incertidumbre en copias repetidas ni escalabilidad para
archivos grandes. Su uso real requiere definir esos contratos y probarlos
contra los formatos y datos autorizados.

Referencias de formato: [GFA1](https://gfa-spec.github.io/GFA-spec/GFA1.html)
y [GAF](https://github.com/lh3/gfatools/blob/master/doc/rGFA.md).
