# Datos locales

`raw/` es para datos originales locales y `processed/` para productos del
procesamiento. No modificar los originales; conservar metadatos y procedencia
por separado segun las politicas del proyecto. Ambos directorios estan
ignorados por Git salvo sus archivos `.gitkeep`.

Los datos completos pueden permanecer fuera del proyecto, especialmente en el
cluster. No agregar secuencias reales a `tests/fixtures/`.
