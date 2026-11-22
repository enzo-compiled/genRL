# Integración experimental de evidencias

`RepeatResolutionEnv(scenario="evidence", evidence_case=case)` acepta un caso
construido por `load_evidence_case`. Este adaptador es experimental: no
extrae zonas automáticamente ni implementa un ensamblador. Los escenarios
`independent` y `coupled` no cambian.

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
  No crea Hi-C. No genera dependencias entre zonas ni múltiples casos por
  ejecución; un entrenamiento con un caso fijo solo es una prueba técnica.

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
  semántica; el CLI tampoco la verifica automáticamente.
- Conservar configuración, parámetros, versiones y procedencia por separado
  y respetar la separación entre entrenamiento y evaluación. Este CLI utiliza
  **un único caso fijo** por ejecución y no genera una evaluación independiente.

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
