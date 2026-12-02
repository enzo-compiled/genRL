# Conjunto sintético: grafos de 30.000 lecturas

Se generaron ocho genomas independientes de 200.000 pb, con los parámetros
predeterminados de `simular_lecturas_realistas.py`, salvo la cobertura corta
de 22,5×: 15.000 pares de lecturas de 150 pb por genoma. Los manifiestos de
cada caso están en [`data/synthetic/extension-200k/`](../../synthetic/extension-200k/).
Las lecturas largas se generaron por separado y no se usaron para construir
los grafos.

| Partición | Semillas nuevas |
|---|---|
| Entrenamiento | 301, 302, 303, 304 |
| Validación | 305, 306 |
| Prueba final | 307, 308 |

Los genomas del piloto con semillas 101 y 202 se asignan a entrenamiento.
Sus tres volúmenes representan el mismo genoma y deben permanecer en esa
partición. En total hay seis genomas de entrenamiento, dos de validación y
dos de prueba; las particiones son todavía pequeñas.

Cada subdirectorio contiene el GFA generado a partir de ambas hebras de las
lecturas cortas con k=31 y frecuencia mínima 3, su imagen y estadísticas de
Bandage, salida de construcción y validación de lecturas. El GFA no contiene
etiquetas de cobertura. `validacion_lecturas.json` comprueba formato e
integridad, no que las lecturas largas sean puentes correctos.

No usar prueba para elegir detectores, umbrales o modelos; reservarla para
una evaluación final después de definir el procedimiento con entrenamiento y
validación. No se entrenó el modelo ni se comprobaron puentes en este paso.
Posteriormente se entrenó un DQN de priorización topológica y se realizó la
comprobación de largas descrita más abajo.

## Comprobación posterior de lecturas largas

Se alinearon las largas de los dos grafos de validación usando el alineador
experimental por anclas de k-mers. Los GAF se encuentran junto a cada grafo
como `largas_validacion_v1.gaf`. Una propuesta requiere cubrir, según el GAF,
un segmento central completo y al menos 20 pb a cada lado, con una entrada y
una salida. Se comparó la secuencia local con el origen y hebra sintéticos;
no se usaron las largas en el entrenamiento.

| Semilla | Lecturas alineadas | Zonas orientadas | Con propuesta | Con propuesta consistente con origen |
|---:|---:|---:|---:|---:|
| 305 | 273/273 | 427 | 205 | 159 |
| 306 | 265/265 | 412 | 178 | 151 |

En las primeras 20 zonas de cada orden:

| Semilla | DQN | Regla de producto | Azar (media de 10) |
|---:|---:|---:|---:|
| 305 | 2 | 2 | 7,1 |
| 306 | 5 | 5 | 7,8 |

Las cifras de esta tabla cuentan zonas con al menos una propuesta consistente
con el origen sintético; no son tasas de resolución. El resultado depende del
alineador, de los empates y de las muestras aleatorias utilizadas. La verdad
empleada para el contraste y la configuración posterior hacen que sea una
comparación exploratoria en validación, no una evaluación final independiente.
No se examinaron los dos casos de prueba.

El alineador no calcula un alineamiento base a base y sus coordenadas son
aproximadas. Una coincidencia exacta local en el origen no garantiza mapeo
único ni que se haya resuelto el camino completo; una zona sin propuesta no
demuestra que no haya puente. Las propuestas con secuencia no encontrada se
marcan como no evaluables, no como incorrectas. Una lectura puede contarse en
varias zonas orientadas.

Los informes detallados son locales e ignorados por Git:
[`puentes-largas-validacion-305-v2.json`](../../../outputs/puentes-largas-validacion-305-v2.json)
y [`puentes-largas-validacion-306-v2.json`](../../../outputs/puentes-largas-validacion-306-v2.json).
El procedimiento reproducible está en el [README principal](../../../README.md#comprobación-posterior-con-lecturas-largas-sintéticas).

## Comprobación topológica del detector

Se contrastaron los inventarios de los seis grafos de entrenamiento de 30.000
lecturas con un cálculo de grados y vecindades orientadas en NetworkX. En los
seis casos coincidieron las identidades de las bifurcaciones, entradas,
salidas y salidas que vuelven a bifurcarse:

| Semilla | Bifurcaciones esperadas | Detectadas | Faltantes | Adicionales | Vecindades discrepantes |
|---:|---:|---:|---:|---:|---:|
| 101 | 380 | 380 | 0 | 0 | 0 |
| 202 | 406 | 406 | 0 | 0 | 0 |
| 301 | 436 | 436 | 0 | 0 | 0 |
| 302 | 383 | 383 | 0 | 0 | 0 |
| 303 | 420 | 420 | 0 | 0 | 0 |
| 304 | 415 | 415 | 0 | 0 | 0 |

Cada informe `evaluacion_topologica_30000.json` acompaña su grafo. Los casos
101 y 202 están en los directorios del piloto. Los grafos de validación y
prueba no se usaron en esta comprobación.

Esta evaluación verifica la regla implementada en el GFA: un segmento
orientado con al menos dos destinos orientados distintos. La referencia
NetworkX comparte con el detector el lector GFA y esa definición, por lo que
no es una verdad biológica independiente. Las coincidencias no demuestran
que se hayan encontrado todos los nudos o repeticiones del genoma ni que una
bifurcación sea biológicamente ambigua. Las pruebas incluyen grafos pequeños
con resultados esperados explícitos, además de casos sin bifurcaciones.

## Reproducción de un caso

Desde la raíz, elige una semilla y directorios nuevos:

```bash
python scripts/simular_lecturas_realistas.py --semilla 301 \
  --cobertura-corta 22.5 --salida data/synthetic/OTRO-CASO
mkdir -p data/processed/OTRO-CASO
python scripts/construir_grafo.py \
  --lecturas data/synthetic/OTRO-CASO/cortas_R1.fastq.gz \
             data/synthetic/OTRO-CASO/cortas_R2.fastq.gz \
  --k 31 --minimo 3 --ambas-hebras \
  --salida data/processed/OTRO-CASO/grafo_30000.gfa
bash tools/bandage/bandage.sh info data/processed/OTRO-CASO/grafo_30000.gfa
QT_QPA_PLATFORM=minimal bash tools/bandage/bandage.sh image \
  data/processed/OTRO-CASO/grafo_30000.gfa \
  data/processed/OTRO-CASO/grafo_30000_bandage.png --height 1000
```

Para abrir interactivamente el grafo de validación 305 desde la raíz:

```bash
bash tools/bandage/bandage.sh load \
  data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa --draw
```

Consulta la [guía de Bandage](../../../tools/bandage/README.md) para navegar,
examinar una bifurcación orientada, generar vistas locales y entender las
limitaciones de interpretación.
