"""Utilidades geométricas sobre Open CASCADE (OCP)."""
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepMesh import BRepMesh_IncrementalMesh


def volume(shape):
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, p)
    return p.Mass()


def surface_area(shape):
    p = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, p)
    return p.Mass()


def bbox(shape):
    """((xmin,ymin,zmin),(xmax,ymax,zmax)) sin holgura de malla."""
    b = Bnd_Box()
    b.SetGap(0.0)
    BRepBndLib.AddOptimal_s(shape, b, False, False)
    lo, hi = b.CornerMin(), b.CornerMax()
    return (lo.X(), lo.Y(), lo.Z()), (hi.X(), hi.Y(), hi.Z())


def is_valid(shape):
    return BRepCheck_Analyzer(shape).IsValid()


def mesh_shape(shape, linear_deflection=0.05, angular_deflection=0.3):
    BRepMesh_IncrementalMesh(shape, linear_deflection, False, angular_deflection, True)
