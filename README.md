# genRL: priorización de zonas repetitivas

Proyecto de investigación para explorar aprendizaje por refuerzo profundo
aplicado a grafos de ensamblaje genómico. El experimento actual usa un DQN
para priorizar bifurcaciones topológicas en grafos sintéticos. Las lecturas
largas se usan después para una comprobación exploratoria; el DQN actual no
selecciona enlaces. Hay otros prototipos históricos de selección de enlaces y
Hi-C. El proyecto trabaja localmente y contempla una futura ejecución en clúster.

**Estado:** prototipo experimental, no un ensamblador ni una evaluación
biológica validada. Los cambios de cada episodio se registran en memoria:
no se podan ramas ni se modifican los archivos de entrada.

Para una explicación conjunta de la parte biológica, el DQN y su conexión,
consulta la [visión del proyecto](docs/vision-del-proyecto.md).

## Dónde está cada cosa

- [Resultados para análisis](resultados/experimento-200k/README.md): CSV e
  informes originales del piloto y experimento actual, listos para exportar.
- [Experimento 200k](data/processed/extension-200k/README.md): datos,
  particiones, grafos, resultados y límites de la comprobación con largas.
- [Piloto](data/processed/piloto-200k-resumen.md): comparación de volúmenes.
- [Guía de Bandage](tools/bandage/README.md): inspección de grafos GFA, que
  permanecen bajo `data/processed/`.
- Los escenarios `independent`, `coupled` y `evidence` descritos más abajo son
  flujos anteriores conservados para investigación; no son el experimento
  actual `branch_ranking_v1`.

## Instalación y pruebas

Desde la raíz del proyecto:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests
```

Los comandos siguientes se ejecutan desde la raíz con el entorno virtual
activado. Los checkpoints y `outputs/` están excluidos de Git; `data/processed/`
y `data/synthetic/` no lo están. Consulta [datos](data/README.md) antes de
agregar archivos, especialmente secuencias reales.

## Construcción inicial de grafos

El conteo de k-mers y la construcción de grafos de De Bruijn se implementaron
en Python. Para generar un GFA a partir de lecturas FASTA o FASTQ:

```bash
python scripts/construir_grafo.py --lecturas /ruta/lecturas.fa --k 31 \
  --minimo 2 --salida outputs/grafo.gfa
```

El lector FASTQ espera cuatro líneas por registro y no valida completamente
el formato. El umbral descarta k-mers menos frecuentes. El comando **sobrescribe la salida**
si existe: elige una ruta diferente de las entradas y de cualquier archivo que
quieras conservar. Este comando no genera por sí mismo un caso de
entrenamiento; para grafos sintéticos se puede usar el adaptador descrito
abajo. La visualización con
`scripts/dibujar_grafo.py` utiliza `matplotlib` y `networkx`, instalados junto
con el proyecto.

### Preparar conjuntos sintéticos locales

Para generar genomas separados por conjunto, lecturas, verdad y grafos:

```bash
python scripts/preparar_grafos_sinteticos.py --salida data/synthetic/experimento-01 \
  --semilla 1 --train 3 --validacion 1 --prueba 1
```

La salida debe ser un directorio **nuevo**: el comando no sobrescribe uno
existente. Ejecuta `python scripts/preparar_grafos_sinteticos.py --help` para
ver los parámetros de repeticiones, lecturas y construcción del grafo.

Cada caso contiene `genoma.fa`, `lecturas.fa`, `verdad_lecturas.tsv`,
`repeticiones.tsv` y `grafo.gfa`. El `manifest.json` registra parámetros,
semillas, cantidades y estadísticas de los grafos. La verdad del genoma y
las coordenadas se reservan para evaluación, no se entregan como observación.
Los conjuntos usan semillas de genoma distintas: es una separación inicial,
no una garantía de independencia o generalización biológica.

Este generador histórico guarda lecturas simuladas de hebra positiva; el
constructor también admite ambas orientaciones con `--ambas-hebras`.
`--cobertura` corresponde
a las lecturas simuladas **antes** del filtro; el manifiesto indica la cobertura
nominal posterior. Las lecturas tienen sustituciones, no un modelo completo
de errores de cada tecnología. Los recuentos de bifurcaciones del manifiesto
son topológicos, no etiquetas biológicas. El flujo no garantiza que aparezcan
bifurcaciones. Si no quedan k-mers, el comando informa el error y deja la salida
parcial para su inspección. No entrena el modelo automáticamente.

Para adaptar **un caso** generado, elige una cobertura única de referencia
justificada y un directorio de salida nuevo. El valor 4 siguiente es solo un
ejemplo, no una estimación automática:

```bash
python scripts/adaptar_evidencia_sintetica.py \
  --caso data/synthetic/experimento-01/train/caso-0000 \
  --salida data/synthetic/evidence-01 --cobertura-unica 4
python scripts/train.py --scenario evidence \
  --case-config data/synthetic/evidence-01/case.json \
  --timesteps 5000 --device cpu --output checkpoints/evidence-sintetico.zip
python scripts/evaluate.py checkpoints/evidence-sintetico.zip --scenario evidence \
  --case-config data/synthetic/evidence-01/case.json --device cpu
```

El adaptador no modifica los archivos del caso. Identifica bifurcaciones
salientes, calcula una señal de k-mers y alinea lecturas exactas con una
regla limitada; no usa Hi-C. La referencia solo aporta ubicaciones para
evaluación. Sus limitaciones, incluido el nuevo modo optativo de soporte
parcial y la falta de generalización al entrenar un caso fijo, se detallan en
[integración de evidencias](docs/integracion-evidencias.md#adaptador-sintético-local).

### Entrenar con varios casos sintéticos

Ejemplo inicial en CPU, desde la raíz y con el entorno activado. Elige nombres
de directorio nuevos; `4` es una cobertura única de ejemplo, no calibrada:

```bash
python scripts/preparar_grafos_sinteticos.py --salida data/synthetic/lote-01 \
  --semilla 1 --train 3 --validacion 1 --prueba 1
python scripts/adaptar_conjunto_sintetico.py --conjunto data/synthetic/lote-01 \
  --salida data/synthetic/evidence-lote-01 --cobertura-unica 4
python scripts/train.py --scenario evidence \
  --case-list data/synthetic/evidence-lote-01/train.json \
  --timesteps 5000 --seed 42 --device cpu --output checkpoints/evidence-multicaso.zip
python scripts/comparar_politicas.py checkpoints/evidence-multicaso.zip \
  --scenario evidence --case-list data/synthetic/evidence-lote-01/validacion.json \
  --seed 42 --random-repeats 20 --device cpu
```

Consulta la salida de adaptación: indica soporte por caso y falla
explícitamente ante casos no adaptables, dejando la salida parcial para
inspección. El entrenamiento selecciona casos aleatoriamente por episodio.
Usa validación para elegir ajustes y reserva `prueba.json` para la evaluación
final, sin usarla para decidir hiperparámetros. Son solo cinco genomas de
ejemplo: aumenta la cantidad y diversidad para investigar generalización.
En `evidence` no se actualiza la evidencia vecina tras una decisión; si solo
hay una zona no existe una decisión de orden. Por tanto, este flujo todavía
no demuestra que el DQN aprenda a priorizar ni valida resultados biológicos.

#### Explorar casos con varias familias de repeticiones

El siguiente experimento crea más bifurcaciones potenciales por genoma. Usa
directorios nuevos y revisa los avisos; no se garantiza que cada familia
produzca una zona detectable o con soporte:

```bash
python scripts/preparar_grafos_sinteticos.py --salida data/synthetic/lote-familias-01 \
  --semilla 21 --train 6 --validacion 2 --prueba 2 \
  --genoma 4000 --familias 3 --copias 3 --cobertura 12
python scripts/adaptar_conjunto_sintetico.py \
  --conjunto data/synthetic/lote-familias-01 \
  --salida data/synthetic/evidence-familias-01 --cobertura-unica 6
python scripts/analizar_orden_evidence.py \
  --case-list data/synthetic/evidence-familias-01/train.json --gamma 0.99 --resumen
python scripts/analizar_orden_evidence.py \
  --case-list data/synthetic/evidence-familias-01/validacion.json --gamma 0.99 --resumen
```

El último comando imprime JSON con soporte y estados de unión; para casos de
hasta seis zonas enumera todos los órdenes y compara sus sumas de recompensa
y retornos descontados. Quita `--resumen` para ver cada recorrido completo.
Casos mayores quedan explícitamente sin enumerar.
El límite evita el crecimiento factorial. `gamma=0.99` coincide con el
descuento predeterminado del DQN nuevo; para un checkpoint con otro gamma,
usa su valor. Diferencias minúsculas pueden ser redondeo numérico.
Reserva `prueba.json`: no la uses para seleccionar parámetros.

El retorno descontado puede variar aunque la suma no cambie, simplemente
porque una recompensa llega antes. La continuidad también puede cambiar con
el orden y volverse indeterminada si los enlaces entran en conflicto; esto no
demuestra una dependencia biológica ni que aumentar esa recompensa mejore un
ensamblaje. No se recomienda entrenar un modelo largo sin revisar primero la
calidad y utilidad de las señales.

#### Examinar enlaces repetitivos con la referencia sintética

```bash
python scripts/evaluar_contexto_sintetico.py \
  --case-list data/synthetic/evidence-familias-01/train.json
python scripts/evaluar_contexto_sintetico.py \
  --case-list data/synthetic/evidence-familias-01/validacion.json
```

El informe busca cada enlace completo de dos segmentos en la referencia,
en ambas hebras, e incluye posiciones y flancos de ejemplo. Puede encontrar
el enlace aunque el verificador habitual lo marque indeterminado por múltiples
ubicaciones de segmentos. **Encontrarlo no identifica cuál copia se debe usar**:
varias alternativas pueden aparecer en el mismo genoma. No encontrar una
coincidencia exacta tampoco demuestra que el enlace sea falso. Este diagnóstico
no cambia la recompensa, el entrenamiento ni la selección de candidatos.

Se puede agregar el mismo diagnóstico para los enlaces seleccionados por las
políticas con `--contexto-exacto` en `comparar_politicas.py`. Su alcance y
restricciones están en [integración de evidencias](docs/integracion-evidencias.md#diagnóstico-de-contexto-exacto-sintético).

#### Recorridos, verdad de lecturas y presupuesto

Para un caso sintético generado y adaptado como arriba:

```bash
python scripts/analizar_recorridos_sinteticos.py \
  --case-config data/synthetic/evidence-familias-01/train/caso-0000/case.json \
  --caso data/synthetic/lote-familias-01/train/caso-0000

python scripts/analizar_recorridos_sinteticos.py \
  --case-config data/synthetic/evidence-familias-01/train/caso-0000/case.json \
  --caso data/synthetic/lote-familias-01/train/caso-0000 \
  --modelo checkpoints/evidence-multicaso.zip --presupuesto 2 \
  --semilla 42 --repeticiones-azar 20
```

El primer comando enumera recorridos de tres segmentos, sus ocurrencias
exactas, intervalos sintéticos solapados y lecturas que cruzan los dos
flancos; audita también los alineamientos GAF contra el origen simulado.
El segundo compara las primeras dos zonas de cada política usando un
**indicador experimental de potencial**, no una tasa de resolución correcta.
La verdad no entra en las observaciones, decisiones ni recompensa.
Solo examina un caso por ejecución y está limitado a grafos sintéticos
pequeños con enlaces `+/+`. Se detallan supuestos, límites y significado del
indicador en [integración de evidencias](docs/integracion-evidencias.md#recorridos-y-presupuesto-sintéticos).

Para auditar todos los casos de entrenamiento y validación del lote:

```bash
python scripts/resumir_conjunto_sintetico.py \
  --conjunto data/synthetic/lote-familias-01 \
  --case-list data/synthetic/evidence-familias-01/train.json
python scripts/resumir_conjunto_sintetico.py \
  --conjunto data/synthetic/lote-familias-01 \
  --case-list data/synthetic/evidence-familias-01/validacion.json
```

El resumen incluye casos, zonas, estados y motivos de recorridos no
evaluables, lecturas puente y auditoría GAF. `--detalle` añade los recorridos
completos por caso. El indicador de potencial es experimental y las zonas
sin potencial demostrado no son necesariamente errores o irresolubles.

Para comparar seis políticas al priorizar las primeras dos zonas (DQN,
azar, ambigüedad, margen, soporte, y soporte con desempate por margen):

```bash
python scripts/train.py --scenario evidence \
  --case-list data/synthetic/evidence-familias-01/train.json \
  --timesteps 5000 --seed 42 --device cpu \
  --output checkpoints/evidence-multizona-5000.zip
python scripts/resumir_conjunto_sintetico.py \
  --conjunto data/synthetic/lote-familias-01 \
  --case-list data/synthetic/evidence-familias-01/train.json \
  --modelo checkpoints/evidence-multizona-5000.zip --presupuesto 2 \
  --semilla 42 --repeticiones-azar 100
python scripts/resumir_conjunto_sintetico.py \
  --conjunto data/synthetic/lote-familias-01 \
  --case-list data/synthetic/evidence-familias-01/validacion.json \
  --modelo checkpoints/evidence-multizona-5000.zip --presupuesto 2 \
  --semilla 42 --repeticiones-azar 100
```

El resumen agregado promedia primero dentro de cada caso y luego da el mismo
peso a cada caso. Interpreta el indicador como potencial oracular experimental,
no como resolución validada. Mantén `prueba.json` reservada.

## Escenarios y uso

El entorno entrega hasta ocho zonas como una matriz `(8, 8)`, con la primera
columna indicando acciones válidas. El DQN utiliza esa máscara al explorar,
predecir y calcular objetivos de entrenamiento. El agente elige una zona,
no directamente un camino; no hay acción STOP.

### Sintéticos

`independent` genera zonas independientes; `coupled` es un caso fijo donde
el orden de dos decisiones cambia la evidencia. Ambos sirven para probar el
entorno, no para demostrar generalización biológica.

```bash
python scripts/train.py --scenario independent --timesteps 5000 --output checkpoints/independent.zip
python scripts/evaluate.py checkpoints/independent.zip --scenario independent

python scripts/train.py --scenario coupled --timesteps 5000 --output checkpoints/coupled.zip
python scripts/evaluate.py checkpoints/coupled.zip --scenario coupled
```

Los detalles del caso acoplado y las columnas están en
[escenario acoplado](docs/escenario-acoplado.md).

### Comparar políticas

Para comparar el modelo con azar y reglas sencillas sobre los mismos casos:

```bash
python scripts/comparar_politicas.py checkpoints/coupled.zip \
  --scenario coupled --seed 42 --random-repeats 100
python scripts/comparar_politicas.py checkpoints/independent.zip \
  --scenario independent --seed 42 --random-repeats 20
python scripts/comparar_politicas.py checkpoints/evidence-sintetico.zip \
  --scenario evidence --case-config /ruta/case.json --seed 42 --random-repeats 20
```

La última línea de salida es JSON; se puede guardar en un archivo nuevo sin
sobrescribir entradas. Las políticas reciben la misma observación y máscara:

- `dqn`: acción válida con mayor Q, sin exploración.
- `azar`: elige uniformemente entre zonas visibles válidas; la semilla y las
  repeticiones son configurables.
- `mayor_ambiguedad`: elige la primera fila, ordenada por ambigüedad
  descendente por el entorno.
- `mayor_margen_lecturas`: elige la fila con mayor margen de soporte de
  lecturas (columna 4); los empates se resuelven por orden de fila.
- `mayor_soporte_lecturas`: elige la fila con mayor soporte (columna 3).
- `soporte_y_margen`: maximiza primero el soporte de lecturas (columna 3) y
  desempata con el margen (columna 4).

El informe incluye número de casos distintos y episodios, recompensa media
**sin descuento**, resultados, primera decisión y detalle de cada transición.
En `evidence` se reportan estados de unión y continuidad, sin convertir
`indeterminada` en acierto o error. La recompensa no es calidad biológica ni
equivale necesariamente al objetivo descontado del DQN. Los conteos de azar
acumulan todas sus repeticiones: comparar tasas o medias, no conteos brutos con
los de políticas deterministas. `coupled` es un único caso fijo; `evidence`
puede comparar una lista de casos mediante `--case-list`. Repetir azar no crea
casos independientes. `independent` evalúa 100 semillas,
pero al procesar todas las zonas su conteo total no mide calidad del orden.
En ese escenario las características son simuladas: la columna de margen no
proviene de lecturas reales. La comparación de `evidence` informa zonas con
soporte de lecturas y los estados de unión por transición.

En `evidence`, la comparación muestra en la terminal, por la salida de errores
(stderr), un resumen de cada política y el orden del DQN para cada caso, con
zonas proporcionadas, visitadas y pendientes. La última línea de stdout sigue
siendo el JSON; las bibliotecas pueden imprimir mensajes antes de esa línea.
El recorrido completo solo demuestra que se procesaron
las zonas configuradas, no que se detectaran todas las bifurcaciones o
repeticiones del grafo.

### Evidencias GFA/GAF/Hi-C

`evidence` recibe un **caso explícito**, sus zonas y candidatos, cobertura,
ubicaciones de referencia y parámetros de normalización mediante un JSON.
El formato completo y los subconjuntos de GFA/GAF admitidos están en
[integración de evidencias](docs/integracion-evidencias.md).

```bash
python scripts/train.py --scenario evidence --case-config /ruta/case.json \
  --timesteps 5000 --device cpu --output checkpoints/evidence.zip
python scripts/evaluate.py checkpoints/evidence.zip --scenario evidence \
  --case-config /ruta/case.json --device cpu
python scripts/train.py --scenario evidence --case-config /ruta/case_cluster.json \
  --pretrained checkpoints/evidence.zip --timesteps 5000 --device cpu \
  --output checkpoints/evidence_continuado.zip
```

El último comando muestra cómo continuar con un caso diferente; úsalo en el
destino con rutas y recursos disponibles allí. Para GPU, `--device cuda`
requiere una instalación y dispositivo compatibles. La evaluación `evidence`
procesa el caso una vez y reporta `join_status` y continuidad en JSON.
También muestra en stderr el orden y la cobertura de las zonas configuradas;
el JSON añade `zone_audit` con orden, pendientes, duplicadas y truncamiento.
El resumen posterior al entrenamiento informa pasos, casos y ruta del modelo,
pero no evalúa automáticamente el modelo ni acredita generalización.
Las comparaciones de uniones son geométricas y dependen de la referencia y
mapeos proporcionados: no prueban por sí solas un *misassembly* biológico.

El checkpoint puede cargarse en otro entorno si coinciden el código,
dependencias compatibles y la **semántica y normalización** de las columnas,
además de la forma `(8, 8)` y la máscara. El CLI no guarda ni carga el replay
buffer o el estado aleatorio; la continuación no es idéntica a una ejecución
ininterrumpida. Consulta las condiciones y limitaciones en
[guardado y continuación](docs/integracion-evidencias.md#guardado-evaluación-y-continuación).

## Organización

Para inventariar bifurcaciones orientadas en un grafo de lecturas cortas:

```bash
python scripts/inventariar_bifurcaciones.py \
  data/processed/piloto-200k-semilla-101/grafo_30000.gfa \
  --salida outputs/inventario-101.json
```

Cada bifurcación tiene al menos dos destinos orientados distintos. El informe
incluye el segmento, orientación, longitud y vecinos inmediatos de entrada y
salida, además de cuántas salidas vuelven a bifurcarse en el siguiente segmento
orientado. Se consideran ambas direcciones de cada enlace GFA y se agrupan enlaces
duplicados al mismo destino orientado. Si se omite `--salida`, el JSON se
imprime en stdout; una ruta existente no se sobrescribe.

Son candidatas topológicas, no nudos biológicos confirmados: una misma región
puede producir varias bifurcaciones y no se identifican burbujas ni regiones
completas. Las puntas no se clasifican como objetivo separado, pero pueden
aparecer como vecinas de una bifurcación. Este inventario no entrena ni
jerarquiza y no utiliza lecturas largas, referencia ni Hi-C.

Para agrupar candidatas por simplicidad topológica provisional:

```bash
python scripts/medir_simplicidad.py \
  data/processed/piloto-200k-semilla-101/grafo_30000.gfa \
  --salida outputs/simplicidad-101.json
```

La referencia ordena grupos por el producto de entradas y salidas orientadas,
de menor a mayor; las candidatas del mismo grupo están empatadas, no ordenadas
por prioridad. Sin entradas se informa la candidata por separado sin
puntuación. El producto no es un número validado de caminos ni demuestra
dificultad biológica o resolución. No agrupa bifurcaciones de una misma
región y no usa largas, referencia ni Hi-C. Es una regla de comparación
experimental, no una recompensa o evaluación del DQN. La cantidad de salidas
que vuelven a bifurcarse es solo descriptiva: no cambia el producto ni
desempata candidatas. Solo describe los vecinos inmediatos y no toda la región.

Para contrastar el inventario contra un cálculo independiente con NetworkX:

```bash
python scripts/evaluar_inventario_bifurcaciones.py \
  data/processed/piloto-200k-semilla-101/grafo_30000.gfa \
  --salida outputs/evaluacion-topologica-101.json
```

La comparación comprueba identidades de segmentos orientados, entradas,
salidas y salidas que vuelven a bifurcarse, e informa faltantes, adicionales,
duplicados y discrepancias. La precisión y exhaustividad son topológicas y
se informan como `null` si su denominador es cero. En caso de discrepancia el
comando termina con código 1. Ambos cálculos comparten el lector GFA y el
mismo criterio topológico: no son una referencia biológica independiente ni
prueban detectar todas las repeticiones, burbujas o nudos del genoma.
Las pruebas en `tests/test_branch_detector_evaluation.py` incluyen ejemplos
pequeños con resultados esperados explícitos y casos sin bifurcaciones.

### DQN experimental de priorización topológica

Este flujo independiente no modifica grafos ni selecciona uniones. Detecta las
bifurcaciones orientadas del GFA y excluye del orden las que no tienen entradas,
que quedan informadas por separado. La observación incluye una fila por
candidata puntuable y una máscara; todas son visibles hasta la capacidad
configurada. Si un grafo supera esa capacidad, el comando falla en lugar de
omitir zonas. Las filas se permutan al inicio de cada episodio.

La recompensa es `2 / (entradas × salidas)`: es una **regla experimental**
que favorece productos menores y trata los empates por igual. El producto
también forma parte de la observación, por lo que aprender a seguirlo no
demuestra que el DQN descubra una prioridad biológica ni supere la regla.
No se usan lecturas largas, referencia ni Hi-C. La longitud y la cantidad de
salidas que vuelven a bifurcarse no afectan este objetivo. El checkpoint de
`evidence` no es compatible con este escenario: entrenar uno nuevo.

Ejemplo desde la raíz, eligiendo un directorio de salida **nuevo**:

```bash
python scripts/train_branch_ranking.py --grafos \
  data/processed/piloto-200k-semilla-101/grafo_30000.gfa \
  data/processed/piloto-200k-semilla-202/grafo_30000.gfa \
  data/processed/extension-200k/train/semilla-301/grafo_30000.gfa \
  data/processed/extension-200k/train/semilla-302/grafo_30000.gfa \
  data/processed/extension-200k/train/semilla-303/grafo_30000.gfa \
  data/processed/extension-200k/train/semilla-304/grafo_30000.gfa \
  --salida checkpoints/MI-EXPERIMENTO --timesteps 5000 --capacidad 512 --seed 42
python scripts/evaluate_branch_ranking.py --entrenamiento checkpoints/MI-EXPERIMENTO \
  --grafos data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa \
           data/processed/extension-200k/validacion/semilla-306/grafo_30000.gfa \
  --salida outputs/MI-EVALUACION.json --presupuesto 20 --repeticiones-azar 10 --seed 42
```

El entrenamiento imprime un resumen y guarda `modelo.zip` y
`entrenamiento.json`; no realiza evaluación automáticamente. El segundo
comando compara DQN, regla de menor producto y azar, informando recorridos,
zonas sin puntuación, producto medio de las primeras 20 y fracción de pares
con productos distintos en orden inverso al deseado. En esta última métrica
los empates no cuentan y `null` significa que no hay pares comparables. Los
informes y checkpoints bajo `outputs/` y `checkpoints/` son locales e ignorados
por Git. La partición `prueba/` permanece reservada para una evaluación final.

### Comprobación posterior con lecturas largas sintéticas

Las largas no participan en el entrenamiento. Para alinearlas y contrastar el
orden guardado, usando rutas de salida **nuevas**:

```bash
python scripts/alinear_longs.py \
  --gfa data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa \
  --largas data/synthetic/extension-200k/validacion/semilla-305/largas.fasta.gz \
  --salida data/processed/extension-200k/validacion/semilla-305/OTRO.gaf
python scripts/comprobar_puentes_largas.py \
  --gfa data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa \
  --gaf data/processed/extension-200k/validacion/semilla-305/OTRO.gaf \
  --largas data/synthetic/extension-200k/validacion/semilla-305/largas.fasta.gz \
  --verdad data/synthetic/extension-200k/validacion/semilla-305/largas_verdad.tsv \
  --genoma data/synthetic/extension-200k/validacion/semilla-305/genoma.fa \
  --ranking outputs/prioridad-topologica-validacion-01.json \
  --salida outputs/OTRO-INFORME.json --flanco 20 --presupuesto 20
```

El alineador es experimental: usa anclas de k-mers y no hace alineamiento
base a base. Una propuesta local necesita un segmento central completo en el
recorrido GAF, segmentos vecinos y al menos `--flanco` bases fuera del
central a cada lado, según las coordenadas aproximadas. El diagnóstico busca
la secuencia exacta de ese segmento y sus flancos en el intervalo y hebra de
origen de la lectura simulada. Una coincidencia es **consistencia local**, no
una demostración de alineamiento correcto a nivel de bases, mapeo único ni
resolución de toda la repetición. Sin coincidencia exacta se informa como no
evaluable; la ausencia de propuesta tampoco demuestra que no exista un puente.

El JSON incluye los estados de cada propuesta y compara los prefijos
previamente guardados del DQN, producto y azar. Una lectura puede aportar
propuestas a varias zonas u orientaciones; los conteos de zonas no son
conteos de nudos independientes. Las visitas repetidas también pueden producir
varios registros para una misma lectura y zona. La comprobación utiliza verdad
sintética, que no está disponible en datos reales. Para inspeccionar un FASTA
sin crear una copia descomprimida, se puede usar `gzip -dc archivo.fasta.gz`.

```text
configs/              Plantillas para local y clúster, no conectadas al CLI
data/raw/             Datos originales locales, ignorados por Git
data/synthetic/       Datos y casos sintéticos; pueden estar versionados
data/processed/       Grafos y productos procesados; pueden estar versionados
data/subgraphs/       Espacio para subgrafos; no se versionan
native/               Reserva histórica para C; no usada por el flujo actual
src/genrl/bruijn/     Conteo de k-mers y construcción de grafos en Python
src/genrl/graph/      Lectores, evidencias y características
src/genrl/reference/  Referencia y verificación de uniones y continuidad
src/genrl/env/        Entorno Gymnasium y recompensa
src/genrl/agent/      Red y DQN con máscaras
src/genrl/prototypes/ Prototipos anteriores
scripts/              Entrenamiento y evaluación
checkpoints/          Modelos locales, ignorados por Git
tests/                Pruebas sintéticas y de integración
docs/                 Diseño y límites de las interfaces
```

Los experimentos previos se describen en
[prototipos](src/genrl/prototypes/README.md).
La organización de datos y el uso de Bandage para inspeccionar grafos se
detallan en [datos del proyecto](data/README.md).

## Limitaciones y trabajo pendiente

- Los lectores soportan subconjuntos restringidos; no extraen zonas ni alinean
  lecturas por sí solos. El adaptador sintético usa reglas limitadas y no
  comprueba la calidad biológica del mapeo.
- Hi-C mide proximidad y no implica adyacencia directa; la normalización es
  experimental y no corrige sesgos.
- Faltan integración automática de grafos y evidencias, validación con datos
  reales, métricas biológicas, checkpoints periódicos y ejecución en clúster.
- Entrenar repetidamente sobre un solo caso fijo no evalúa generalización.
  Los casos de evaluación deben separarse de los de entrenamiento.

## Recursos externos

### Bibliotecas y aprendizaje por refuerzo

- [Gymnasium](https://gymnasium.farama.org/)
- [DQN en Stable-Baselines3](https://stable-baselines3.readthedocs.io/en/master/modules/dqn.html)
- [PyTorch](https://docs.pytorch.org/docs/stable/),
  [NumPy](https://numpy.org/doc/stable/),
  [NetworkX](https://networkx.org/documentation/stable/) y
  [Matplotlib](https://matplotlib.org/stable/contents.html): cálculo, redes,
  grafos y visualización.

### Formatos y ensamblaje

- [Especificación GFA1](https://gfa-spec.github.io/GFA-spec/GFA1.html):
  segmentos `S`, enlaces `L` y otros registros de grafos de secuencias.
- [Descripción de GAF](https://github.com/lh3/gfatools/blob/master/doc/rGFA.md):
  representación de alineamientos a recorridos de un grafo.
- [Bankevich et al., SPAdes (2012)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3342519/):
  ensamblaje con grafos de De Bruijn de distintos tamaños de k-mer.
- [Ghurye et al., SALSA2 (2019)](https://doi.org/10.1371/journal.pcbi.1007273):
  integración de enlaces Hi-C y grafos de ensamblaje.
- [Cheng et al., hifiasm (2021)](https://doi.org/10.1038/s41592-020-01056-5):
  ensamblaje con lecturas HiFi y grafos que preservan información de haplotipos;
  contexto para pensar en alternativas biológicas, no una descripción de
  nuestro constructor.
- [Padovani et al., análisis de un ensamblador con Q-learning (2025)](https://doi.org/10.3389/fbinf.2025.1633623):
  examina recompensas, exploración y límites de calidad y escalabilidad de los
  enfoques estudiados. Sus resultados no prueban que todo DQN falle en esta
  tarea, pero justifican compararlo con métodos más simples.

Nuestros lectores implementan solo subconjuntos de GFA y GAF; consulta
[interfaces de datos](docs/interfaces-datos.md) antes de usar archivos de
otras herramientas. Estos recursos proporcionan contexto, no validan por sí
solos el prototipo.
