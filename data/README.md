# Datos del proyecto

Esta carpeta contiene entradas y productos de los experimentos. Los datos
actuales son principalmente sintéticos; los datos reales quedan para trabajo
futuro.

## Directorios

- [`raw/`](raw/): espacio para datos originales locales. No modificar los
  originales y conservar su procedencia y metadatos. Su contenido está
  ignorado por Git, salvo `.gitkeep`.
- [`synthetic/`](synthetic/): genomas, lecturas y verdad simulados, además de
  casos y configuraciones de experimentos. Algunos casos existentes también
  contienen grafos procesados junto a sus entradas.
- [`processed/`](processed/): grafos GFA, imágenes y otros productos del
  procesamiento. Por ejemplo, [`volumenes-01/`](processed/volumenes-01/)
  contiene una comparación de grafos con distintas cantidades de lecturas.
- [`subgraphs/`](subgraphs/): espacio reservado para subgrafos extraídos. Su
  contenido está ignorado por Git, salvo `.gitkeep`.
- [`resultados/experimento-200k/`](../resultados/experimento-200k/README.md),
  fuera de esta carpeta: tablas e informes reunidos para análisis. Los grafos
  originales permanecen en `processed/`.

**Atención:** `processed/` y `synthetic/` no están ignorados por Git. Ya
contienen archivos versionados y los nuevos archivos pueden aparecer como
no rastreados. Antes de agregarlos a Git, revisar su tamaño y contenido;
no subir secuencias reales por accidente. Los datos grandes pueden permanecer
fuera del repositorio, especialmente en el clúster. No agregar secuencias
reales a `tests/fixtures/`.

## Grafos y Bandage

En cada nuevo experimento que construya grafos, guardar sus archivos GFA en
un directorio propio bajo `data/processed/`, con nombres que identifiquen el
caso y sus parámetros, sin sobrescribir experimentos anteriores. Conservar
también la procedencia: datos de entrada, semilla, número de lecturas, `k` y
filtro de k-mers. Los scripts actuales pueden requerir una ruta de salida
explícita; esta organización no se aplica automáticamente.

Inspeccionar los grafos con el lanzador local de
[Bandage](../tools/bandage/README.md). Por ejemplo, desde la raíz del proyecto:

```bash
bash tools/bandage/bandage.sh info data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa
bash tools/bandage/bandage.sh load data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa --draw
```

`info` muestra estadísticas y `load` abre la interfaz gráfica. Para generar
imágenes sin escritorio, consulta las instrucciones de Bandage. El dibujo
permite explorar segmentos y enlaces, pero no demuestra por sí solo que una
zona sea una repetición ni que un camino sea correcto.
