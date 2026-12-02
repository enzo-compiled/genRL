# Visualización de grafos con Bandage

[Bandage](https://rrwick.github.io/Bandage/) permite explorar grafos de
ensamblaje GFA de forma interactiva y generar imágenes. Esta carpeta contiene
un lanzador para la distribución oficial **Bandage 0.9.0 para Linux x86-64**.
El programa se guarda localmente aquí y no se incluye en Git.

## Preparación en otra máquina

Si la carpeta `Bandage_Ubuntu-x86-64_v0.9.0/` no existe, descarga el archivo
`Bandage_Ubuntu-x86-64_v0.9.0_AppDir.zip` desde la
[versión oficial v0.9.0](https://github.com/rrwick/Bandage/releases/tag/v0.9.0)
y descomprímelo **dentro de `tools/bandage/`**. La ruta resultante debe ser
`tools/bandage/Bandage_Ubuntu-x86-64_v0.9.0/usr/bin/bandage`. No se necesita
descargarlo otra vez en esta máquina si el directorio ya existe.

## Uso interactivo

Desde la raíz del repositorio, abre el grafo pequeño de ejemplo:

```bash
bash tools/bandage/bandage.sh load data/processed/grafo_sin_divergencia.gfa --draw
```

Para iniciar Bandage sin un archivo:

```bash
bash tools/bandage/bandage.sh
```

También se puede usar un grafo de la comparación de volúmenes:

```bash
bash tools/bandage/bandage.sh load data/processed/volumenes-01/grafo_40000.gfa --draw
```

En la interfaz se puede ampliar, desplazar y explorar el grafo. El segundo
ejemplo tiene muchos más segmentos; conviene comenzar con el pequeño. La
interfaz requiere una sesión gráfica: si trabajas por SSH o en un nodo sin
escritorio, utiliza una máquina con acceso gráfico o una configuración gráfica
aprobada por el clúster.

## Estadísticas e imagen

Para consultar un resumen sin abrir la ventana:

```bash
bash tools/bandage/bandage.sh info data/processed/grafo_sin_divergencia.gfa
```

Para generar una imagen sin ventana, por ejemplo en una sesión sin escritorio:

```bash
QT_QPA_PLATFORM=minimal bash tools/bandage/bandage.sh image \
  data/processed/grafo_sin_divergencia.gfa outputs/bandage-sin-divergencia.png
```

Elige una ruta de salida nueva para conservar imágenes anteriores. Consulta
`bash tools/bandage/bandage.sh --help` y la
[documentación de línea de comandos](https://github.com/rrwick/Bandage/wiki/Command-line)
para más opciones.

Bandage visualiza segmentos y enlaces presentes en el GFA; la forma y el color
del dibujo no prueban que un enlace sea correcto ni resuelven por sí solos
una repetición. La cobertura solo debe interpretarse si se suministra en el
grafo; nuestros GFA de ejemplo no incluyen etiquetas de cobertura.

Si se usa Bandage en una publicación, cita Wick et al. (2015),
[*Bandage: interactive visualisation of de novo genome assemblies*](https://doi.org/10.1093/bioinformatics/btv383).
