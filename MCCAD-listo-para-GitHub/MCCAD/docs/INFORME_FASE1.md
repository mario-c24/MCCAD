# Informe — Fase 1 (Fundación, parte del núcleo) — MCCAD v0.1.0

## Qué se desarrolló
Núcleo sin interfaz: evaluador de expresiones seguro, operaciones de modelado, árbol paramétrico con regeneración incremental,
exportadores/importadores, validador de mallas para impresión 3D y formato de proyecto `.mccad` versionado.

## Tecnologías
Python 3.12, Open CASCADE vía `cadquery-ocp` 8.0.1.1 (OCCT 8), NumPy, pytest.

## Operativo (con pruebas automáticas, 38 pasan)
- Croquis (rectángulo, círculo, polígono; perfiles de adición/sustracción) en planos XY/XZ/YZ
- Extrusión (aditiva, corte, simétrica, inversa), revolución (aditiva y corte), redondeo y chaflán (selectores all/vertical/top/bottom)
- Booleanas (unión/corte) y limpieza de caras coplanares
- Parámetros y expresiones (con derivados), supresión de características, regeneración incremental, errores por característica
- STEP, BREP (ida y vuelta), STL binario/ASCII con control de resolución, 3MF, OBJ
- Validador: malla abierta, non-manifold, orientación inconsistente, normales invertidas, triángulos degenerados, volumen, dimensiones
- Proyectos: guardar, abrir, versiones (10), restaurar, autoguardado, guardado atómico, rechazo de archivos dañados/ajenos/futuros

## Parcial
Restricciones del croquis: los parámetros fijan dimensiones, pero **no hay solver de restricciones geométricas**.

## Falta (no implementado)
Interfaz gráfica y visor 3D, solver de croquis, dibujo 2D/DXF/PDF, ensamblajes, chapa metálica, estructuras, planos desde 3D,
barrido/loft/vaciado/nervios/roscas/matrices, IGES/PLY/SVG/glTF, análisis de espesor mínimo, laminador externo,
simulación, API/plugins, instalador, publicación en GitHub (no tengo acceso; no se subió nada).

## Pruebas y rendimiento
Volúmenes comparados con fórmulas analíticas (relativo 1e-9 en sólidos exactos; 2e-3 en mallas por aproximar círculos).
Placa con agujeros: 1 → <0,01 s · 25 → 0,15 s · 100 → 1,69 s (en este entorno de pruebas, no en su PC).

## Errores encontrados y corregidos
1. OCP 8 cambió nombres de API (`TopTools_IndexedMapOfShape`, `Bnd_Box.Get`, `TopoDS.Edge_s`) → adaptado.
2. Invalidación no seguía parámetros derivados (cambiar `h` no regeneraba una `r = h/4`) → corregido con cierre transitivo.
3. Dos pruebas mal planteadas por mí (revolución con eje en el borde del bloque; cubo con normales hacia dentro). El kernel y el validador eran correctos.

## Limitaciones
No se comprobó la apertura en SolidWorks, AutoCAD ni Fusion 360 (no disponibles). Sin capturas ni videos: aún no hay interfaz.
Licencias distintas de OCCT sin verificar (ver `docs/LICENCIAS.md`).

## Siguiente: resto de Fase 1 + Fase 2
Interfaz PySide6 con visor 3D y árbol; solver de restricciones de croquis; barrido, loft, vaciado, matrices.
