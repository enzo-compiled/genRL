# Resultados para análisis: experimento 200k

Esta carpeta contiene una **instantánea** de los resultados del piloto y del
experimento de priorización; no se actualiza automáticamente. Las tablas CSV
usan UTF-8, comas como separador y punto decimal. No se incluyen gráficos.
Los grafos siguen en `data/processed/` para inspeccionarlos con Bandage.

| Archivo | Una fila por | Qué contiene |
|---|---|---|
| `piloto_volumenes.csv` | Semilla y volumen | Los seis registros originales del piloto; las columnas vacías indican mediciones no disponibles, no ceros. `recuperacion` es una fracción y `cobertura` es nominal. |
| `detector_topologico.csv` | Grafo de entrenamiento | Comparación con NetworkX de bifurcaciones orientadas; cantidades de faltantes, adicionales y discrepancias. |
| `ranking_episodios.csv` | Semilla, política y episodio | Producto medio en el prefijo, inversiones y pares comparables del orden completo. Azar tiene diez episodios; DQN y producto, uno. |
| `puentes_resumen.csv` | Grafo de validación | Lecturas, zonas orientadas, zonas con propuestas y zonas con al menos una propuesta consistente con origen. |
| `puentes_estados.csv` | Semilla y estado | Conteos de registros de propuestas, no de lecturas únicas. Un estado ausente no tuvo registros en el informe original. |
| `puentes_episodios.csv` | Semilla, política y episodio | Zonas del prefijo con propuesta y con propuesta consistente con origen; se puede calcular la media de los diez episodios de azar. |

`originales/` contiene copias de los informes y resúmenes de los que proceden
las tablas, con su estructura de rutas original. `manifiesto.json` indica la
ruta de cada origen y el SHA-256 de su copia. También se incluyen los informes
detallados de inventario y simplicidad y los controles de formato de lecturas.
Los archivos de secuencias, GFA, GAF, imágenes y pesos del modelo permanecen
en sus ubicaciones originales; no se copiaron aquí.

El piloto compara volúmenes anidados de dos genomas; no son seis genomas
independientes. El detector se contrasta con una definición topológica
compartida, no con verdad biológica. El DQN fue entrenado para seguir la regla
de producto: las métricas de ranking no prueban resolución biológica.

Los puentes se proponen mediante un alineador aproximado; la coincidencia
local con el origen sintético no prueba mapeo único ni resolución. Una lectura
puede producir varios registros y apoyar varias zonas u orientaciones. La
evaluación con largas es posterior y exploratoria, realizada en los mismos dos
casos de validación; no se usó la partición de prueba.

Para crear otra instantánea sin sobrescribir esta:

```bash
python scripts/exportar_resultados_200k.py --salida resultados/OTRO-NOMBRE
```

El script necesita que todavía existan los informes originales y no sobrescribe
un directorio existente. Comprueba los prefijos y las cantidades de episodios
antes de exportar. Los pesos y algunos informes originales están ignorados por
Git, por lo que habrá que conservarlos aparte si se quiere regenerar la
instantánea en otro equipo.
