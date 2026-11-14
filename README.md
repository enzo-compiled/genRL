# genRL: estructura inicial

Proyecto de entrenamiento local para explorar aprendizaje por refuerzo sobre
datos de secuenciacion. El entrenamiento a gran escala se ejecutara en un
cluster. Esta estructura es un punto de partida: el entorno, el DQN y el
procesamiento de secuencias todavia no estan implementados.

## Organizacion

```text
configs/                  Configuraciones propuestas para local y cluster
data/                     Ubicaciones opcionales para datos locales
native/                   Procesamiento en C: k-mers y grafo de De Bruijn
src/genrl/
  data/                   Acceso a los resultados del procesamiento en C
  envs/                   Futuro entorno Gymnasium
  agents/                 Futuro agente DQN
  training/               Entrenamiento y checkpoints
  evaluation/             Evaluacion de experimentos
scripts/local/            Lanzamiento local
scripts/cluster/          Lanzamiento en el gestor del cluster
tests/                    Pruebas Python y datos sinteticos
outputs/                  Resultados locales; no se versionan
```

Los archivos Python actuales son marcadores, no componentes funcionales. No
hay todavia dependencias fijadas ni comandos de entrenamiento.

## Flujo previsto

```text
FASTA + metadatos de biblioteca
             |
             v
       native/ (C)
  k-mers y grafo de De Bruijn
             |
             v
  frontera C/Python por definir
             |
             v
 src/genrl/data/ -> entorno Gymnasium -> agente DQN
                                           |
                                           v
                           entrenamiento y evaluacion
```

La frontera podria ser un formato de archivo, un ejecutable o una biblioteca
nativa; no se ha elegido ninguna opcion. El formato y la propiedad de los datos
deben acordarse antes de implementarla. No se presupone que todo el grafo
quepa en memoria ni que Python deba copiarlo entero.

El mismo codigo de entrenamiento deberia servir para las pruebas locales y
el cluster; cambian la configuracion, las rutas y los recursos. Los archivos
en `configs/` son esquemas comentados, no configuraciones ejecutables.

## Datos

Se esperan datos Illumina, Oxford Nanopore y Hi-C de una misma especie en
FASTA. Mantener el origen, la muestra, la biblioteca y cualquier informacion
de emparejamiento disponible en metadatos; un FASTA no garantiza por si solo
que se conserve toda la informacion necesaria para relacionar lecturas Hi-C.
Las asociaciones y su formato deben verificarse con los datos originales.

Usar secuencias sinteticas pequenas para pruebas y un subconjunto autorizado
para pruebas locales. Los datos reales, grafos procesados y resultados no se
versionan. En el cluster, configurar rutas al almacenamiento apropiado sin
codificarlas en los modulos.

## Decisiones pendientes

- Definir el objetivo biologico y la unidad de entrenamiento y evaluacion.
- Definir observaciones, acciones, recompensas, terminacion y truncamiento
  del entorno Gymnasium, y como se relacionan con el grafo.
- Definir el papel de cada tecnologia de secuenciacion y la informacion Hi-C.
- Acordar la interfaz C/Python, el formato del grafo y su acceso eficiente.
- Elegir la implementacion DQN, sus dependencias y las versiones compatibles.
- Definir particiones que eviten fugas entre entrenamiento y evaluacion.
- Conocer el gestor de trabajos, almacenamiento y recursos del cluster.

No ejecutar un entrenamiento hasta implementar y validar estos componentes.
