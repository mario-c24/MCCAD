# MCCAD

Plataforma CAD de escritorio (modelado paramétrico + dibujo técnico + ensamblajes + preparación para impresión 3D).
Funciona sin conexión. Núcleo geométrico: **Open CASCADE (OCCT)**.

> **Estado: v0.1.0 — Fase 1 (Fundación), núcleo sin interfaz gráfica.**
> Lo que hay es real y probado (ver `docs/INFORME_FASE1.md`). La interfaz de escritorio, el dibujo 2D, los ensamblajes,
> la chapa metálica, la simulación y el instalador **aún no existen**.

## Instalación (desarrollo)
```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest -q
```

## Ejemplo
```python
from mccad.core.tree import FeatureTree, Feature
from mccad.io import exchange

t = FeatureTree()
t.parameters = {"ancho": 40, "alto": 20, "espesor": 10, "r": "alto/4"}
t.add_feature(Feature("S1", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": "ancho", "h": "alto"}]}))
t.add_feature(Feature("E1", "extrude", {"sketch": "S1", "depth": "espesor"}))
t.add_feature(Feature("S2", "sketch", {"plane": "XY", "entities": [{"type": "circle", "r": "r"}]}))
t.add_feature(Feature("C1", "extrude", {"sketch": "S2", "depth": "espesor", "mode": "cut"}))
cuerpo = t.regenerate()
exchange.export_step(cuerpo, "pieza.step")
exchange.export_3mf(cuerpo, "pieza.3mf")
t.set_parameter("alto", 30)   # regeneración incremental: el agujero (alto/4) se actualiza solo
t.regenerate()
```

## Estructura
- `mccad/core/` expresiones, geometría, operaciones, árbol paramétrico
- `mccad/io/` STEP, BREP, STL, OBJ, 3MF y validación de mallas
- `mccad/project.py` formato de proyecto `.mccad` (ZIP versionado, con copias de versión y autoguardado)
- `docs/` arquitectura, formatos, licencias, informe de fase
