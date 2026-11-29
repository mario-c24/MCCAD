# Arquitectura de MCCAD

## Decisión
**Núcleo en Python sobre Open CASCADE (binding OCP) + interfaz de escritorio Qt for Python (PySide6) + visor VTK/OCCT.**
Todo se ejecuta localmente (sin Internet). Python permite iterar rápido y probar el núcleo sin interfaz;
las partes críticas pueden migrarse a C++ más adelante sin cambiar el formato de proyecto.

| Opción | Pros | Contras | Veredicto |
|---|---|---|---|
| OCCT (B-Rep) | Kernel maduro: booleanas, fillets, STEP/IGES/STL, LGPL | API grande, curva de aprendizaje | **Elegido** |
| FreeCAD como base | Mucha funcionalidad hecha | Acopla a su arquitectura/UI | Referencia, no base |
| OpenCascade.js + Three.js | Corre en navegador | WASM: más lento, es una web, no escritorio nativo | Descartado (sin web) |
| Kernel propio | Control total | Años de trabajo; riesgo geométrico enorme | Descartado |

## Módulos (carpetas)
1. `core/expr.py` – expresiones seguras (sin `eval`)  2. `core/features.py` – operaciones sobre OCCT
3. `core/tree.py` – árbol paramétrico y regeneración incremental  4. `io/` – importadores/exportadores y validación de mallas
5. `project.py` – formato `.mccad`.  **Pendientes:** `sketch/` (solver de restricciones), `drawing2d/`, `assembly/`,
`viewer/`, `ui/`, `sim/` (CalculiX), `print3d/` (laminador externo), `plugins/`.

## Regeneración
Cada característica guarda sus argumentos (números o expresiones) y los parámetros que usó. Al cambiar un parámetro
se invalida desde la primera característica dependiente (incluyendo parámetros derivados); las anteriores salen de caché.
Los errores se registran por característica sin tumbar el modelo.

## Formato de proyecto `.mccad` (v1)
ZIP: `manifest.json` (formato, versión, resumen volumen/bbox) · `model.json` (parámetros + árbol, fuente de verdad) ·
`model.brep` (caché). Guardado atómico, hasta 10 versiones previas en `<archivo>.versions/`, autoguardado `<archivo>.autosave`.
Al cargar se regenera y se compara el volumen con el resumen (integridad). Rechaza archivos ajenos, dañados o de versión futura.
