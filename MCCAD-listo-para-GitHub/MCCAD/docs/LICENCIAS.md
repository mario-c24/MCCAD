# Licencias de dependencias

| Componente | Licencia | Estado de verificación | Obligaciones principales |
|---|---|---|---|
| Open CASCADE Technology | LGPL-2.1 + excepción OCCT | **Verificada** (documentación oficial de OCCT y SPDX) | Aviso visible de uso de OCCT (p. ej. "Acerca de"), texto de la licencia accesible, permitir sustituir la biblioteca (enlace dinámico) |
| cadquery-ocp (binding OCP) | Apache-2.0 según su proyecto (empaqueta OCCT) | **Por verificar** | Revisar licencia del paquete y de las bibliotecas que incluye antes de redistribuir |
| NumPy | BSD-3 | Por verificar | Conservar aviso de copyright |
| PySide6 (Qt for Python) | LGPL-3 / GPL / comercial | Por verificar (prevista para la UI) | Enlace dinámico y aviso LGPL; no se usa aún |
| CalculiX | GPL | Por verificar (prevista, Fase 6) | Usar como proceso externo; no enlazar |
| PrusaSlicer / OrcaSlicer | AGPL-3.0 | Por verificar (prevista, Fase 5) | Invocar como proceso externo; no incorporar su código |

"Por verificar" = dato de conocimiento general, no confirmado en esta sesión. Confirme cada licencia en su repositorio
oficial antes de publicar una versión. La licencia propia de MCCAD aún no está decidida (el `pyproject.toml` es provisional).
