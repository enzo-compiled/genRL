# Pruebas

Ejecutar `python -m unittest discover -s tests` después de instalar el proyecto.
Para el experimento actual:

- `test_branch_inventory.py` y `test_branch_detector_evaluation.py`: inventario
  y contraste de bifurcaciones topológicas.
- `test_branch_ranking.py`: entorno, entrenamiento y evaluación de ranking.
- `test_long_bridge_audit.py` y `test_alinear.py`: alineador experimental y
  comprobación local de propuestas de puente.
- `test_exportar_resultados_200k.py`: tablas, copias, integridad y protección
  contra sobrescritura de la exportación.

Las demás pruebas cubren componentes y escenarios anteriores, que se
conservan. `fixtures/` está reservado para datos sintéticos pequeños; no
almacenar datos reales. Agregar pruebas de integración C/Python si se
implementa y define esa interfaz.
