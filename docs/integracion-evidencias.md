# Integración experimental de evidencias

`RepeatResolutionEnv(scenario="evidence", evidence_case=case)` acepta un caso
construido por `load_evidence_case`. Este adaptador es experimental: no
extrae zonas automáticamente ni implementa un ensamblador. Los escenarios
`independent` y `coupled` no cambian.

## Preflight local de lecturas reales

Antes de cualquier conversión o entrenamiento, `scripts/validar_lecturas.py`
comprueba en streaming la integridad gzip (leyendo cada archivo hasta el final),
la estructura FASTQ, secuencia/calidad, alfabeto IUPAC y correspondencia de
pares R1/R2. Para ONT acepta FASTA comprimido o plano, incluidas secuencias
multilínea. El resumen contiene conteos y estadísticas agregadas, sin secuencias
ni identificadores de lecturas; `--json-out` crea un reporte nuevo y falla si
la ruta ya existe. No almacena los IDs ni las secuencias de todas las lecturas;
mantiene un histograma de longitudes para calcular N50.

Si los datos están en un directorio `genRL/` junto a `Illumina/`, `hic/` y
`ONT/`, mantén el clon en un subdirectorio independiente para no mezclar ni
sobrescribir los datos crudos. Por ejemplo:

```bash
cd /ruta/al/directorio/genRL
git clone https://github.com/enzo-compiled/genRL.git code
cd code
python scripts/validar_lecturas.py \
  --illumina-r1 ../Illumina/trimmed1.fastq.gz \
  --illumina-r2 ../Illumina/trimmed2.fastq.gz \
  --hic-r1 ../hic/X94_S1_R1_001.fastq.gz \
  --hic-r2 ../hic/X94_S1_R2_001.fastq.gz \
  --ont ../ONT/corrected_alloro_minQ10-10kb.fasta.gz \
  --json-out ../analysis/preflight-lecturas.json
```

El reporte se escribe solo si esa ruta no existe; el resultado también se
imprime en la terminal. Ajusta las rutas al directorio real y usa una ruta nueva
para cada reporte. Este preflight solo valida archivos: no construye un grafo,
no genera GFA/GAF ni tabla de contactos Hi-C, y no prepara casos `evidence`.
Por tanto, pasar el preflight no significa que esos datos ya puedan entrenarse
con el modelo actual.

## Entradas explícitas

### CLI: configuración JSON

Para entrenar o evaluar desde los scripts, crear un archivo JSON como el
siguiente. Las rutas de `gfa`, `gaf`, `reference` y `hic.path` son relativas
al directorio del JSON o absolutas; las coordenadas son 0-based y semiabiertas.
Estos valores son solo un ejemplo, no parámetros recomendados para datos reales.

```json
{
  "gfa": "subgraph.gfa",
  "gaf": "reads.gaf",
  "reference": "reference.fa",
  "coverage": {"repeat": 10.0},
  "unique_coverage": 10.0,
  "ont_n50": 1000,
  "max_gap": 0,
  "max_overlap": 0,
  "zones": [
    {
      "id": "z1",
      "repeat_segment": "repeat",
      "candidates": [
        {"left": {"segment": "left", "orientation": "+"},
         "right": {"segment": "right1", "orientation": "+"}},
        {"left": {"segment": "left", "orientation": "+"},
         "right": {"segment": "right2", "orientation": "+"}}
      ]
    }
  ],
  "placements": {
    "left": [{"reference": "chr1", "start": 0, "end": 100, "orientation": "+"}]
  },
  "hic": {"path": "hic.tsv", "scale": 100.0}
}
```

`hic` es opcional; si se incluye necesita ambos campos. `placements` puede
tener listas vacías o no contener un segmento sin mapeo: las uniones sin
ubicaciones suficientes serán indeterminadas. Se rechazan campos desconocidos
o duplicados y tipos JSON incorrectos; los archivos y enlaces deben satisfacer
las restricciones de los lectores. El JSON y sus datos pueden ser
confidenciales: guárdalos fuera del repositorio o en directorios ignorados.
`support_mode` es opcional: `complete` por defecto conserva la regla anterior;
`partial` activa el conteo restringido de lecturas parciales descrito abajo.
`join_overlap_mode` también es opcional: `tolerant` conserva el verificador
anterior; `exact` exige que la distancia entre ubicaciones corresponda
exactamente al solapamiento `nM` del enlace candidato.

### Adaptador sintético local

`scripts/adaptar_evidencia_sintetica.py` recibe un directorio generado por
`preparar_grafos_sinteticos.py`, un directorio nuevo de salida y una
`--cobertura-unica` explícita. Los comandos se muestran en el
[README](../README.md#preparar-conjuntos-sintéticos-locales). Genera un GAF y
un JSON compatibles con `evidence`, y enlaza el GFA y FASTA originales mediante
rutas relativas. No sobrescribe ni modifica los archivos de entrada.

- Las zonas son bifurcaciones **salientes topológicas**, no una identificación
  validada de repeticiones. Solo se admiten enlaces `+/+` con un mismo
  solapamiento `nM` positivo, coherente con las secuencias y con bases a ambos
  lados. No se admiten grafos sin bifurcaciones.
- El soporte se basa en coincidencias exactas de la lectura **completa** dentro
  de la secuencia de un enlace de dos segmentos, cruzando el solapamiento con
  al menos una base a cada lado. Se descartan coincidencias múltiples entre
  estos recorridos y coincidencias en segmentos individuales o en orientación
  inversa. No se exploran recorridos de más de dos segmentos ni alineamientos
  con errores, por lo que la unicidad no está garantizada para todo el grafo.
  La calidad GAF `1` es un marcador para el filtro existente, **no** una
  calidad de mapeo calibrada. Los ceros significan que el filtro no encontró
  soporte, no que la unión sea falsa; el adaptador avisa si una zona queda sin
  soporte, porque el entorno desempata por orden de entrada.
- La cobertura de cada zona es la mediana de conteos de sus k-mers en las
  lecturas; no es una cobertura por base. La cobertura única la proporciona
  el usuario. El N50 se calcula con las longitudes de las lecturas disponibles,
  que son sintéticas y no necesariamente ONT; la escala es experimental.
- Se buscan todas las coincidencias exactas de cada segmento en ambas
  orientaciones de la referencia. Múltiples ubicaciones o ninguna implican
  unión indeterminada. El modo `exact` exige que el solapamiento geométrico
  coincida con el `nM` del enlace. No se detectan coincidencias aproximadas: ni una
  ubicación exacta única ni la evaluación geométrica demuestran unicidad o
  validez biológica.
- La referencia y sus coordenadas solo alimentan el verificador; la selección
  de candidatos y las características se calculan a partir del grafo y las
  lecturas. El adaptador no usa `verdad_lecturas.tsv` ni `repeticiones.tsv`.
  No crea Hi-C ni genera dependencias entre zonas.

### Listas y adaptación por lotes

El adaptador de lotes `scripts/adaptar_conjunto_sintetico.py` usa el manifiesto
generado y crea `train.json`, `validacion.json` y `prueba.json`. Cada lista es
un arreglo JSON no vacío de rutas de configuración relativas a la lista, por
ejemplo `["train/caso-0000/case.json", "train/caso-0001/case.json"]`.
No omite silenciosamente casos fallidos: se detiene con el caso y error, y
deja una salida parcial. Las listas individuales rechazan rutas repetidas y
modos `support_mode` o `join_overlap_mode` inconsistentes. No detectan
automáticamente genomas copiados ni fugas entre listas; comprueba la
procedencia y mantén conjuntos independientes. Los valores de normalización
deben obtenerse con criterios equivalentes, incluso entre listas.

`train.py --case-list` muestrea un caso uniformemente por episodio;
`comparar_politicas.py --case-list` evalúa todas las políticas sobre cada
caso de la lista. Su informe incluye zonas y zonas con soporte de lecturas
por caso y los estados de las uniones. Los comandos de ejemplo están en el
[README](../README.md#entrenar-con-varios-casos-sintéticos). `evaluate.py`
conserva su interfaz de un solo caso.

Los candidatos de `evidence` se fijan antes del episodio y no se actualiza
la evidencia vecina: las diferencias de recompensa o continuidad por orden,
si aparecen, no prueban una dependencia biológica. Es necesario analizar si
los casos tienen más de una zona y señal suficiente para evaluar priorización.

`preparar_grafos_sinteticos.py --familias N` inserta N familias de
repeticiones por genoma, cada una con `--copias` copias; las filas de
`repeticiones.tsv` están agrupadas por familia. Con el valor predeterminado 1
se conserva el generador anterior. Las familias adicionales no garantizan
zonas ni evidencias útiles: los filtros y la topología también influyen.

`analizar_orden_evidence.py` procesa listas sin cargar ni entrenar un modelo.
Informa zonas con soporte y estados de los candidatos seleccionados; para
hasta seis zonas prueba cada permutación usando acciones válidas del entorno y
registra recompensas, motivos de unión y deltas de continuidad por transición.
Para casos mayores informa los estados en un recorrido por primera fila, pero
marca el análisis de orden como no evaluado. La suma sin descuento y el
retorno `sum(gamma**t * recompensa_t)` se resumen con mínimos, máximos y
órdenes correspondientes. Puede haber diferencias de redondeo de punto
flotante. La comparación se hace en memoria y no modifica las entradas.

Una diferencia descontada puede reflejar únicamente que la recompensa se
recibe antes; una diferencia de suma también puede proceder de que la
continuidad se vuelve indeterminada y ese término se omite. Ninguna de las
dos es evidencia por sí sola de una mejora biológica. La referencia y sus
ubicaciones participan en el análisis: no deben usarse los resultados del
conjunto de prueba para escoger reglas o hiperparámetros.

### Diagnóstico de contexto exacto sintético

`evaluar_contexto_sintetico.py --case-list /ruta/train.json` analiza **todas**
las alternativas configuradas y marca la que selecciona la heurística, además
de mostrar el estado del verificador conservador. Para cada enlace con
secuencias ACGT completas y solapamiento `nM` coherente, concatena las
secuencias orientadas descontando el solapamiento y busca exactamente esa
secuencia completa en ambas hebras de la referencia. Informa el número total
de ocurrencias orientadas y hasta diez ejemplos con referencia, coordenadas
0-based semiabiertas, hebra y hasta 20 bases flanqueantes a cada lado, en el
sentido del enlace. Los flancos pueden ser más cortos en extremos de referencia.
Un palíndromo puede contar dos orientaciones en una misma posición.

`encontrado` indica presencia exacta del enlace en al menos una posición,
no que una copia concreta esté resuelta o que el ensamblaje sea correcto.
`sin_coincidencia_exacta` no es una etiqueta de error: cambios, errores,
referencias incompletas u otras limitaciones pueden impedir la coincidencia.
`no_evaluable` indica secuencias o solapamientos no admitidos; no se interpreta
como ausencia. El diagnóstico rechaza símbolos fuera de ACGT, no hace
alineamiento aproximado y es apropiado para referencias sintéticas pequeñas,
no para evaluar directamente datos reales de gran tamaño. La referencia
fue usada tanto para generar como para evaluar estos datos; no es una
validación independiente. No usa `verdad_lecturas.tsv` ni asigna identidades
de copia. Varias alternativas exactas en una zona revelan que el enlace de
dos segmentos es insuficiente para resolver la repetición.

Con `comparar_politicas.py ... --scenario evidence --contexto-exacto`, el
diagnóstico de cada enlace seleccionado se agrega a sus transiciones, pero
no modifica la observación, las decisiones, el verificador conservador ni la
recompensa. Sin esa opción el formato de la comparación permanece igual.
Estos datos usan la referencia: no se deben usar resultados de prueba para
escoger parámetros. No se debe cambiar la recompensa sin definir y validar
un objetivo que distinga contexto y ocurrencias.

### Recorridos y presupuesto sintéticos

`analizar_recorridos_sinteticos.py` recibe por separado `--case-config` del
adaptador y `--caso` del generador. Verifica que el GFA y el genoma sean los
mismos archivos, y valida los IDs, coordenadas, hebras y conteos de errores de
las lecturas contra la referencia. También carga `repeticiones.tsv`. No modifica
datos ni utiliza la verdad para cambiar características, selección o recompensa.
Por diseño procesa un solo genoma de referencia y un solo caso cada vez.

Para cada zona enumera la combinación de enlaces entrantes y salientes
`+/+` como recorrido simple de tres segmentos: entrada, segmento central,
salida. Muestra si la salida es la elegida por la heurística, no elige una
entrada ni propone una resolución de copia. Hay un límite explícito
`--max-recorridos` (5000 por defecto, máximo 10000); al excederlo falla en vez
de omitir alternativas. Ciclos, secuencias ausentes y solapamientos no
compatibles quedan `no_evaluable`; orientaciones distintas de `+/+` provocan
un error explícito. Recorridos de longitud mayor no se buscan.

Busca cada secuencia completa en ambas hebras, incluyendo coincidencias
solapadas, y muestra todas sus ocurrencias, coordenadas de los tres segmentos
y los intervalos insertados que solapan el central. Las coordenadas son
0-based y semiabiertas en la referencia, también en hebra inversa.
Se admiten solapamientos de ambos enlaces que se superponen dentro del
segmento central: se verifica la concordancia de secuencias por enlace y
contra el recorrido acumulado antes de buscarlo. Esto solo amplía el
diagnóstico sintético; el cálculo de continuidad y la recompensa del entorno
conservan sus propias reglas conservadoras. Ese solapamiento **no asigna una
identidad de copia** ni requiere que los intervalos coincidan exactamente.
`sin_coincidencia_exacta` no significa error. Un palíndromo puede producir dos
ocurrencias orientadas en las mismas coordenadas.

Para cada ocurrencia usa el origen simulado para listar lecturas que cubren al
menos una base exclusiva de cada segmento exterior. Una lectura sin errores
se marca con mapeo exacto único solo si su secuencia tiene una única
coincidencia orientada en toda la referencia; para lecturas con errores el
campo es `null`, no se supone que sean no únicas. La cobertura de ambos
flancos es verdad simulada: **no significa que el alineador haya encontrado
ese recorrido completo**. Las lecturas no identifican una copia de manera
automática; tampoco se prueban lecturas parcialmente alineadas o mapeos
aproximados.

La auditoría GAF examina alineamientos de lectura completa y dos segmentos
`+/+`, compara secuencias y busca todas las ocurrencias exactas de ese enlace.
`compatible_origen` indica que el origen simulado coincide con al menos una
posición proyectada; `incompatible_origen` indica que ninguna de las
ocurrencias exactas del enlace coincide con ese origen, no necesariamente un
error biológico; `no_evaluable` indica que no se pudo aplicar esa regla. No
analiza lecturas omitidas del GAF ni calcula sensibilidad del alineador.

Opcionalmente `--modelo ... --presupuesto k` compara el DQN, azar y las
heurísticas sobre el mismo caso. Además de ambigüedad y margen, incluye mayor
soporte de lecturas (columna 3) y soporte con desempate por margen (columnas 3
y 4). Tras producir el orden de cada política, cuenta en sus primeras
`min(k, número de zonas)` cuántas zonas tienen **algún**
recorrido de salida seleccionada con una única ocurrencia orientada y al
menos una lectura puente sin errores de mapeo exacto único en la referencia.
Es un indicador oracular de potencial bajo esta definición estricta, no una
resolución propuesta o verificada, ni una medida completa de sensibilidad:
recorridos no evaluables, otras entradas, errores y datos omitidos limitan el
resultado. Se informa la media por episodio; azar tiene varias repeticiones.
Para una lista, la comparación puede incluirse con `--modelo` y `--presupuesto`
en el resumen por conjunto. El promedio agregado calcula primero la media por
caso y asigna igual peso a cada caso, para que conjuntos mayores no dominen.
Una lista pequeña no permite conclusiones estadísticas sólidas. Usa
validación para elegir y reserva prueba.

`resumir_conjunto_sintetico.py --conjunto /ruta/lote --case-list /ruta/train.json`
audita todos los casos de una lista. Empareja cada configuración por la ruta
GFA registrada en el manifiesto original, no por posición de la lista; el
análisis individual verifica además que la referencia sea la misma. Rechaza
casos duplicados, rutas fuera del conjunto y entradas faltantes o incoherentes;
no omite casos fallidos. Muestra resúmenes por caso y agregados, con
`--detalle` para conservar recorridos y alineamientos. Con `--modelo` y
`--presupuesto` también compara políticas en cada caso. Solo lee las entradas.

Los contadores de ocurrencias y lecturas puente se refieren a combinaciones
de recorrido y posición: una misma lectura puede contarse varias veces. Las
zonas con salida no evaluable o sin entrada pueden solaparse con las zonas
con potencial. Las que no satisfacen el indicador no se clasifican como
irresolubles: podrían carecer de datos o contener recorridos no evaluables.
El resumen no modifica el DQN ni sus recompensas; la comparación por
presupuesto usa las secuencias de acciones de las políticas y la etiqueta
oracular solo se consulta después.

### Guardado, evaluación y continuación

```bash
python scripts/train.py --scenario evidence --case-config /ruta/case.json \
  --timesteps 5000 --device cpu --output checkpoints/local.zip
python scripts/evaluate.py checkpoints/local.zip --scenario evidence \
  --case-config /ruta/case.json --device cpu
python scripts/train.py --scenario evidence --case-config /ruta/case_cluster.json \
  --pretrained checkpoints/local.zip --timesteps 5000 --device cpu \
  --output checkpoints/continuado.zip
```

La evaluación recorre el caso una sola vez, no 100 veces: imprime un objeto
JSON con las cantidades `compatible`, `incompatible` e `indeterminada` y,
para cada transición, N50 anterior y posterior, estado, motivo, longitudes de
caminos y delta normalizado. Una unión incompatible es un resultado geométrico
condicionado a la referencia, no una prueba independiente de misassembly.
Los valores `null` indican que no se pudo calcular la métrica.

El checkpoint guarda el modelo, las redes, el estado del optimizador y los
parámetros de SB3; no guarda los archivos de entrada. El CLI rechaza un
checkpoint de salida que sobrescriba el JSON, los archivos de evidencias o
el checkpoint de entrada, incluso mediante enlaces. Usa otro nombre para el
resultado. Se pueden usar rutas y datos distintos en el clúster sin cambiar
el modelo, siempre que se cumpla lo siguiente:

- Tener el mismo código de `genrl` y versiones compatibles de Python,
  Gymnasium, PyTorch y Stable-Baselines3. Probar carga en el destino antes
  de un trabajo largo; `--device cuda` requiere CUDA disponible.
- Mantener la misma observación `(8, 8)`, el orden y significado de sus
  columnas, las fórmulas de normalización y la regla de máscara. La cobertura,
  N50 y escala Hi-C pueden depender del conjunto, pero deben obtenerse con
  criterios equivalentes. SB3 comprueba espacios, **no** esta compatibilidad
  semántica; una lista comprueba los modos de soporte y unión, pero no la
  equivalencia de los demás criterios de normalización.
- Conservar configuración, parámetros, versiones y procedencia por separado
  y respetar la separación entre entrenamiento y evaluación. Para múltiples
  casos usa listas separadas; la separación depende de su procedencia.

El replay buffer **no se guarda ni carga con estos comandos**: al reanudar se
empieza con un búfer nuevo. SB3 dispone de `save_replay_buffer` y
`load_replay_buffer` para un flujo propio vía API; si no se guardó aparte no
se puede recuperar de ese checkpoint. El estado aleatorio, estado del entorno
y episodio tampoco se restauran mediante este CLI. Por tanto, aun con el
búfer guardado y cargado, la continuación no será necesariamente idéntica a
una ejecución ininterrumpida. `--seed` se aplica al crear un modelo nuevo;
al usar `--pretrained` no reconfigura la semilla del modelo cargado.

### API Python

```python
from genrl.graph.evidence_case import Candidate, ZoneSpec, load_evidence_case
from genrl.reference.verifier import OrientedSegment, Placement
from genrl.env.repeat_env import RepeatResolutionEnv

zones = (
    ZoneSpec("z1", "repeat", (
        Candidate(OrientedSegment("left", "+"), OrientedSegment("right1", "+")),
        Candidate(OrientedSegment("left", "+"), OrientedSegment("right2", "+")),
    )),
)
case = load_evidence_case(
    gfa_path="subgraph.gfa", gaf_path="reads.gaf", reference_path="ref.fa",
    zones=zones, coverage={"repeat": 10.0}, unique_coverage=10.0, ont_n50=1000,
    placements={"left": (Placement("chr1", 0, 100, "+"),)},
    max_gap=0, max_overlap=0,
    # Opcionales juntos: hic_path="hic.tsv", hic_scale=100.0
)
env = RepeatResolutionEnv(scenario="evidence", evidence_case=case)
```

Los archivos GFA/GAF/FASTA y Hi-C deben cumplir los subconjuntos descritos en
[interfaces de datos](interfaces-datos.md). Cada candidato es **un enlace
orientado**, no un camino completo. El llamador identifica las zonas, los
candidatos, la cobertura de cada segmento repetitivo, la cobertura única de
referencia, el N50 de lecturas, los mapeos completos y las tolerancias. Los
parámetros de normalización deben ser positivos y finitos: no se inventan.
La referencia se usa solamente en la recompensa, nunca para seleccionar un
candidato o construir la observación.

## Evidencia y observación

La matriz sigue teniendo forma `(8, 8)` y las columnas de
[etapa 1](escenario-acoplado.md). Para cada zona:

1. Multiplicidad: `min(coverage / unique_coverage, 10) / 10`.
2. Longitud relativa: `min(length / ont_n50, 5) / 5`.
3. Soporte ONT: `tanh(max_conteo / unique_coverage)`.
4. Margen ONT: `(mayor - segundo) / mayor`, o 0 si no hay soporte.
5. Grado: cantidad de extremos de enlaces incidentes dividida por 10, truncada a 1.
6. Margen Hi-C: `(mayor - segundo) / mayor`, o 0 si el mayor es cero.
7. Disponibilidad Hi-C: 1 solo si hay una fila para **cada** candidato de la zona;
   si falta alguna, margen y disponibilidad son 0. Un cero observado es distinto
   de un par ausente.

Se cuenta cada lectura como máximo una vez: se excluyen nombres con más de
una fila GAF y calidades 0 o 255. En el modo predeterminado `complete`, se
requiere cubrir el recorrido entero. En el modo optativo `partial`, se aceptan
intervalos que cubren al menos una base a cada lado del solapamiento del
enlace, siempre que los campos de coincidencias, bloque y longitudes de consulta
y recorrido alineados sean iguales. Sin CIGAR no se comprueba la alineación
base por base: el llamador debe suministrar alineamientos fiables. Un recorrido
solo apoya una alternativa si cubre el enlace orientado exacto de ese candidato
y no cubre otra alternativa de la zona. Se comprueba
que los enlaces existan y la longitud GAF coincida con el recorrido para
solapamientos `nM`; otros solapamientos en recorridos GAF se rechazan.
**Estas reglas conservadoras no verifican que el alineamiento sea correcto,
único en el genoma ni libre de sesgos**; los registros deben venir de una
preparación fiable. Las lecturas que atraviesan la conexión en sentido inverso
no se cuentan en esta versión.

Se elige el candidato con más lecturas; Hi-C disponible desempata, y si
continúa el empate se usa el orden de entrada. Este desempate también ocurre
cuando no hay evidencia: la selección no implica confianza ni validez. La
selección es heurística y no utiliza la referencia. La zona se marca procesada;
no se borran alternativas y las características de otras zonas no se
actualizan en este adaptador.

## Recompensa y continuidad

Al seleccionar una zona, `check_join` evalúa su enlace contra las ubicaciones
proporcionadas. Una unión `compatible` aporta +1; `incompatible` resta 8;
`indeterminada` no recibe ninguno de estos términos. Estas son comparaciones
geométricas condicionadas a la referencia, **no una prueba de misassembly
biológico**. Además, marcar una zona como procesada aporta `0.5 / N`, donde N
es el número inicial de zonas: es un proxy de disminución de zonas pendientes,
no una medición de ambigüedad biológica. Se resta 0.05 por paso.

La continuidad se calcula sobre todos los segmentos inicialmente aislados,
uniendo en memoria los enlaces seleccionados. Se suma `(N50_después -
N50_antes) / suma_longitudes_segmentos` solo si ambos N50 y el denominador
son conocidos. Si hay bifurcaciones entre enlaces seleccionados, ciclos,
orientaciones incompatibles, longitudes o solapamientos desconocidos, o
solapamientos no representables como `nM`, la continuidad es indeterminada
y su término se omite. Los detalles se devuelven en `info`, incluidos estado
y motivo de la unión y resultados de continuidad antes y después.

Los identificadores de segmentos se tratan como ocurrencias únicas; no se
infieren copias de repeticiones ni se asignan haplotipos. Las transiciones
registradas, incluidas las indeterminadas o incompatibles, forman parte de
esa continuidad **simulada**. No escriben archivos, no podan el grafo y
`reset()` descarta las decisiones. Para entradas reales hacen falta criterios
de mapeo, ocurrencias, evidencia parcial, ciclos y validación biológica
adicionales; no usar esta métrica como evaluación completa de ensamblaje.

El modo `partial` modifica la semántica de soporte ONT frente al modo original,
aunque la forma siga siendo `(8, 8)`. No mezclar modos al entrenar, continuar o
evaluar un checkpoint sin estudiar y validar ese cambio.
Cambiar `join_overlap_mode` también cambia la evaluación y la recompensa.
