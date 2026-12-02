# Visualización de grafos con Bandage

[Bandage](https://rrwick.github.io/Bandage/) permite explorar grafos de
ensamblaje GFA de forma interactiva y generar imágenes. Esta carpeta contiene
un lanzador para la distribución oficial **Bandage 0.9.0 para Linux x86-64**.
El programa se guarda localmente aquí y no se incluye en Git.

Los comandos de esta guía se ejecutan **desde la raíz del repositorio**.
Trabajan con archivos `.gfa` existentes: visualizar el grafo no cambia el
entrenamiento ni resuelve automáticamente las bifurcaciones.

## Preparación en otra máquina

Si la carpeta `Bandage_Ubuntu-x86-64_v0.9.0/` no existe, descarga el archivo
`Bandage_Ubuntu-x86-64_v0.9.0_AppDir.zip` desde la
[versión oficial v0.9.0](https://github.com/rrwick/Bandage/releases/tag/v0.9.0)
y descomprímelo **dentro de `tools/bandage/`**. La ruta resultante debe ser
`tools/bandage/Bandage_Ubuntu-x86-64_v0.9.0/usr/bin/bandage`. No se necesita
descargarlo otra vez en esta máquina si el directorio ya existe.

Comprueba que el lanzador encuentra la instalación:

```bash
bash tools/bandage/bandage.sh --version
```

Si aparece un error de instalación, revisa la ruta indicada arriba. Para la
ventana gráfica necesitas una sesión de escritorio; en SSH sin acceso gráfico,
usa una máquina con escritorio o una configuración gráfica autorizada.

## Abrir el grafo del experimento

Por ejemplo, abre el grafo de validación de la semilla 305:

```bash
bash tools/bandage/bandage.sh load \
  data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa --draw
```

`load` carga el archivo y `--draw` también lo dibuja. Si la imagen tarda o se
ve muy densa, omite `--draw` y selecciona primero una zona local, como se
explica más abajo. Los grafos para inspección están bajo
[`data/processed/`](../../data/processed/); los de la partición de prueba se
reservan hasta definir el protocolo final.

También puedes iniciar Bandage sin archivo:

```bash
bash tools/bandage/bandage.sh
```

En la ventana, selecciona **File → Load graph**, elige el `.gfa` y pulsa
**Draw graph**. El botón de dibujo puede tardar según el tamaño del grafo.

Para practicar primero con un grafo más pequeño:

```bash
bash tools/bandage/bandage.sh load data/processed/grafo_sin_divergencia.gfa --draw
```

### Navegación básica

- **Ctrl + rueda del ratón:** acercar o alejar alrededor del cursor.
- **Ctrl + arrastrar con botón izquierdo:** desplazar la vista.
- **Clic** en un segmento o enlace: seleccionarlo. **Ctrl + clic** añade o
  quita elementos de la selección.
- **Arrastrar un segmento:** modificar su disposición visual. Moverlo no es
  una prueba de que cambie una conexión del GFA.

Las opciones de zoom y controles pueden variar según el sistema. Las ayudas
junto a los controles de la interfaz explican cada opción.

## Vista local de una bifurcación

Para ver una zona con más claridad:

1. Carga el GFA sin `--draw`, o mantén abierto el que ya cargaste.
2. En **Graph drawing**, cambia **Scope** de `Entire graph` a `Around nodes`.
3. En **Node(s)** escribe `u0`; usa coincidencia **Exact** y distancia `2`.
4. Pulsa **Draw graph**. Se dibuja el segmento y su entorno hasta dos pasos;
   amplía la vista para examinar los enlaces.

En el ranking de la semilla 305 aparece `u0-`. El identificador del segmento
es `u0` y `-` indica su orientación; usa siempre el identificador del mismo
GFA, porque `u0` de otro grafo puede ser una secuencia diferente.
En la vista **Single** se representa una sola vez cada par de orientaciones;
en **Double** se muestran `+` y `-` por separado con flechas. Al buscar `u0`
sin signo se consideran ambas orientaciones; con `u0-` se indica solo esa
orientación. Para analizar direcciones, usa **Double** y vuelve a dibujar.

El alcance local muestra solo las conexiones entre los nodos dibujados, por
lo que puede ocultar parte de una región. La elección de `u0-` es un ejemplo
del orden guardado, no una confirmación biológica ni una resolución del nudo.

## Estadísticas e imagen

Para consultar un resumen sin abrir la ventana:

```bash
bash tools/bandage/bandage.sh info \
  data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa
```

`Node count` cuenta segmentos, `Edge count` enlaces, `Connected components`
componentes desconectados y `N50` la longitud N50 de los segmentos. No
confundas estos valores con el número de bifurcaciones orientadas que cuenta
nuestro detector. Las estadísticas de profundidad o longitud estimada que
imprime Bandage no son cobertura medida en estos GFA sin etiquetas de cobertura.

Para generar una imagen sin ventana, por ejemplo en una sesión sin escritorio:

```bash
QT_QPA_PLATFORM=minimal bash tools/bandage/bandage.sh image \
  data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa \
  data/processed/extension-200k/validacion/semilla-305/MI-VISTA.png --height 1000
```

Para generar directamente una vista local con nombres y longitudes:

```bash
QT_QPA_PLATFORM=minimal bash tools/bandage/bandage.sh image \
  data/processed/extension-200k/validacion/semilla-305/grafo_30000.gfa \
  data/processed/extension-200k/validacion/semilla-305/MI-VISTA-u0.png \
  --scope aroundnodes --nodes u0 --distance 2 --names --lengths --height 1000
```

`--nodes` acepta nombres exactos separados por comas; `--distance` limita los
pasos desde ellos. Añade `--double` para dibujar ambas orientaciones. `--height`
controla la altura en píxeles. Elige un nombre de salida nuevo para no perder
imágenes anteriores. Verifica que el segmento existe en ese grafo.

Consulta
`bash tools/bandage/bandage.sh --help` y la
[documentación de línea de comandos](https://github.com/rrwick/Bandage/wiki/Command-line)
para más opciones.

### Problemas frecuentes

- **No abre la ventana o aparece un error de Qt/display:** comprueba que estás
  en una sesión gráfica. `QT_QPA_PLATFORM=minimal` sirve para generar imágenes
  sin ventana, no sustituye un escritorio interactivo.
- **No aparece un nodo en la vista local:** revisa que elegiste el GFA correcto,
  el nombre exacto y el alcance `Around nodes`; vuelve a pulsar `Draw graph`.
- **El dibujo es muy pequeño o se superponen etiquetas:** usa vista local,
  amplía o aumenta `--height`; el tamaño y la disposición no son coordenadas
  físicas del genoma.
- **Aparecen profundidad o colores pero no hay cobertura en el GFA:** no los
  interpretes como evidencia de cobertura real.

## Interpretar las imágenes del piloto

Las imágenes `grafo_*_bandage.png` del
[piloto de 200.000 bases](../../data/processed/piloto-200k-resumen.md)
muestran el grafo completo. En el caso de la semilla 101 con 10.000 lecturas,
Bandage informa 550 componentes: muchos segmentos y grupos desconectados
aparecen separados y ordenados en filas. A 30.000 lecturas informa un
componente, pero eso no implica que exista un único camino correcto.

Cada línea coloreada representa un segmento del grafo y sus extremos se unen
según los enlaces del GFA. Las curvas, su ubicación y la disposición en el
plano dependen del algoritmo de dibujo: no son posiciones físicas del ADN.
El esquema de color predeterminado es aleatorio; los colores de estas
imágenes no representan cobertura, dificultad ni tipo de estructura.

La vista global permite comparar fragmentación y conectividad, pero los
detalles de una bifurcación suelen ser demasiado pequeños. Abre el GFA con
`load ... --draw` y amplía la zona que quieras examinar. Puedes consultar
el número de componentes y otros datos con `info`.

Bandage visualiza segmentos y enlaces presentes en el GFA; la forma y el color
del dibujo no prueban que un enlace sea correcto ni resuelven por sí solos
una repetición. La cobertura solo debe interpretarse si se suministra en el
grafo; nuestros GFA de ejemplo no incluyen etiquetas de cobertura.

Si se usa Bandage en una publicación, cita Wick et al. (2015),
[*Bandage: interactive visualisation of de novo genome assemblies*](https://doi.org/10.1093/bioinformatics/btv383).
