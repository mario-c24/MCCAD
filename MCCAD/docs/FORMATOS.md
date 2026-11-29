# Matriz de formatos (estado real, v0.1.0)

| Formato | Importar | Exportar | Geometría | Dimensiones | Propiedades | Historial paramétrico | Probado |
|---|---|---|---|---|---|---|---|
| STEP (.step/.stp) | Sí | Sí | B-Rep exacto | Sí | No | **No** (solo forma final) | Ida y vuelta: volumen y caja envolvente |
| BREP | Sí | Sí | B-Rep exacto | Sí | No | No | Ida y vuelta: volumen |
| STL (bin/ASCII) | Lectura para validar | Sí | Malla (aproximada) | Sí (tol. de malla) | No | No | Estanqueidad, volumen, dimensiones |
| 3MF | Lectura básica | Sí | Malla | Sí (mm) | No | No | Paquete ZIP válido, volumen, estanqueidad |
| OBJ | No | Sí | Malla | Sí | No | No | Conteos e índices válidos |
| IGES, PLY, DXF, SVG, PDF, glTF | — | — | — | — | — | — | **Pendiente** |

**Intercambio ≠ nativo.** Ningún formato de esta tabla conserva el historial paramétrico en SolidWorks/Fusion/AutoCAD.
SLDPRT/SLDASM/SLDDRW, DWG y los nativos de Fusion **no se generan**: solo STEP/DXF/etc. como intercambio.

**Limitación de verificación:** no hay SolidWorks, AutoCAD ni Fusion 360 en el entorno de pruebas. La validez se comprobó
con el propio OCCT (relectura), con validación de malla propia y estructura ZIP/XML del 3MF. **No** se ha comprobado la
apertura en esos programas; debe verificarla Mario con sus copias.
