# Piloto: grafos de lecturas cortas

## Datos y método

Se generaron dos genomas sintéticos independientes de 200.000 pb:
[semilla 101](../synthetic/piloto-200k-semilla-101/) y
[semilla 202](../synthetic/piloto-200k-semilla-202/). Cada uno contiene
3 familias de 4 copias de repeticiones de 1.500 pb, con probabilidad de
divergencia por base de 0,02. Sus archivos `manifest.json` detallan los
parámetros de simulación.

Se generaron por genoma 20.000 pares de lecturas cortas de 150 pb y lecturas
largas simuladas. El validador comprobó los archivos FASTQ pareados y FASTA;
los resultados están en los directorios de los grafos. Las largas permanecen
separadas y no participaron en la construcción ni se alinearon en este piloto.

Se construyeron grafos con k=31, frecuencia mínima de k-mer 3 y ambas hebras.
Para cada volumen se usaron los primeros pares de R1 y R2, por lo que los
conjuntos de 10.000, 20.000 y 30.000 lecturas están anidados dentro de cada
genoma. Las cifras de lecturas incluyen ambos extremos de cada par.

| Semilla | Lecturas | Cobertura nominal | Unitigs | Enlaces | Recuperación de k-mers | N50 unitigs (pb) | Componentes Bandage |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 101 | 10.000 | 7,5× | 1055 | 643 | 92,88 % | 536 | 550 |
| 101 | 20.000 | 15× | 556 | 733 | 99,91 % | 9065 | 11 |
| 101 | 30.000 | 22,5× | 541 | 733 | 99,99 % | 15908 | 1 |
| 202 | 10.000 | 7,5× | 1076 | 669 | 91,78 % | 613 | 551 |
| 202 | 20.000 | 15× | 594 | 787 | 99,87 % | 8525 | 7 |
| 202 | 30.000 | 22,5× | 581 | 787 | 99,98 % | 18090 | 1 |

La recuperación compara k-mers conservados por el filtro con los del genoma
sintético en ambas hebras. El N50 es de unitigs, no de un ensamblaje completo.
Los componentes, unitigs y enlaces no equivalen a zonas ambiguas validadas.
La mayor continuidad observada a 30.000 lecturas no prueba que los nudos estén
resueltos ni que el entrenamiento haya mejorado.

## Archivos

- [Resultados semilla 101](piloto-200k-semilla-101/):
  grafos GFA, `resumen.csv`, imágenes Bandage, gráfico comparativo y validación.
- [Resultados semilla 202](piloto-200k-semilla-202/): los mismos productos.
- Cada GFA puede abrirse con `bash tools/bandage/bandage.sh load RUTA --draw`.
  La [guía de Bandage](../../tools/bandage/README.md#interpretar-las-imágenes-del-piloto)
  explica las imágenes globales y cómo generar una vista local.

En esta etapa inicial no se entrenó el DQN ni se evaluaron puentes. Más tarde,
los grafos de 30.000 lecturas de estos genomas se incorporaron al entrenamiento
del experimento de priorización; la comprobación de largas se hizo en otros
dos genomas de validación. Estos dos genomas son un piloto, no una evaluación
de generalización.

## Reproducción

Desde la raíz, elige rutas de salida nuevas. Para cada semilla:

```bash
python scripts/simular_lecturas_realistas.py --semilla 101 \
  --salida data/synthetic/OTRO-NOMBRE
python scripts/comparar_volumenes.py \
  --datos data/synthetic/OTRO-NOMBRE --salida data/processed/OTRO-NOMBRE \
  --volumenes 30000 20000 10000 --unidad lecturas --k 31 --minimo 3
bash tools/bandage/bandage.sh info data/processed/OTRO-NOMBRE/grafo_30000.gfa
QT_QPA_PLATFORM=minimal bash tools/bandage/bandage.sh image \
  data/processed/OTRO-NOMBRE/grafo_30000.gfa \
  data/processed/OTRO-NOMBRE/grafo_30000_bandage.png
```
