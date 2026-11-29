"""Importación/exportación de formatos de intercambio (STEP, BREP, STL, OBJ, 3MF)."""
import os
import tempfile
import zipfile

import numpy as np
from OCP.BRepTools import BRepTools
from OCP.BRep import BRep_Builder
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.StlAPI import StlAPI_Reader, StlAPI_Writer
from OCP.TopoDS import TopoDS_Shape

from ..core.geom import mesh_shape
from .mesh import read_stl


class ExchangeError(RuntimeError):
    pass


def export_step(shape, path):
    w = STEPControl_Writer()
    if w.Transfer(shape, STEPControl_AsIs) != IFSelect_RetDone:
        raise ExchangeError("STEP: falló la transferencia de la geometría")
    if w.Write(str(path)) != IFSelect_RetDone:
        raise ExchangeError(f"STEP: no se pudo escribir {path}")


def import_step(path):
    r = STEPControl_Reader()
    if r.ReadFile(str(path)) != IFSelect_RetDone:
        raise ExchangeError(f"STEP: no se pudo leer {path}")
    r.TransferRoots()
    shape = r.OneShape()
    if shape.IsNull():
        raise ExchangeError("STEP: el archivo no contiene geometría")
    return shape


def export_brep(shape, path):
    if not BRepTools.Write_s(shape, str(path)):
        raise ExchangeError(f"BREP: no se pudo escribir {path}")


def import_brep(path):
    shape, b = TopoDS_Shape(), BRep_Builder()
    if not BRepTools.Read_s(shape, str(path), b):
        raise ExchangeError(f"BREP: no se pudo leer {path}")
    return shape


def export_stl(shape, path, linear_deflection=0.05, angular_deflection=0.3, ascii_mode=False):
    mesh_shape(shape, linear_deflection, angular_deflection)
    w = StlAPI_Writer()
    w.ASCIIMode = bool(ascii_mode)
    if not w.Write(shape, str(path)):
        raise ExchangeError(f"STL: no se pudo escribir {path}")


def _mesh_arrays(shape, linear_deflection, angular_deflection):
    """Malla (vértices soldados, caras) pasando por un STL temporal."""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "m.stl")
        export_stl(shape, p, linear_deflection, angular_deflection)
        return read_stl(p)


def export_obj(shape, path, linear_deflection=0.05, angular_deflection=0.3):
    v, f = _mesh_arrays(shape, linear_deflection, angular_deflection)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("# MCCAD OBJ export (unidades: mm)\n")
        for x, y, z in v:
            fh.write(f"v {x:.6f} {y:.6f} {z:.6f}\n")
        for a, b, c in f:
            fh.write(f"f {a + 1} {b + 1} {c + 1}\n")


_CT = ('<?xml version="1.0" encoding="UTF-8"?>'
       '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
       '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
       '</Types>')
_RELS = ('<?xml version="1.0" encoding="UTF-8"?>'
         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
         '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
         'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')


def export_3mf(shape, path, linear_deflection=0.05, angular_deflection=0.3):
    v, f = _mesh_arrays(shape, linear_deflection, angular_deflection)
    verts = "".join(f'<vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}"/>' for x, y, z in v)
    tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
    model = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             '<metadata name="Application">MCCAD</metadata>'
             f'<resources><object id="1" type="model"><mesh><vertices>{verts}</vertices>'
             f'<triangles>{tris}</triangles></mesh></object></resources>'
             '<build><item objectid="1"/></build></model>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CT)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("3D/3dmodel.model", model)


def read_3mf(path):
    """Lee la primera malla de un 3MF -> (vértices Nx3, caras Mx3)."""
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("3D/3dmodel.model"))
    ns = {"m": root.tag.split("}")[0].strip("{")}
    mesh = root.find(".//m:mesh", ns)
    v = np.array([[float(e.get(k)) for k in "xyz"] for e in mesh.findall(".//m:vertex", ns)])
    f = np.array([[int(e.get(k)) for k in ("v1", "v2", "v3")] for e in mesh.findall(".//m:triangle", ns)])
    return v, f
