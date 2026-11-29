"""Operaciones paramétricas (croquis, extrusión, revolución, redondeo, chaflán) sobre OCCT."""
import math

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace,
                                BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire,
                                BRepBuilderAPI_Transform)
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_Line
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax1, gp_Ax2, gp_Circ, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from .geom import bbox


class FeatureError(RuntimeError):
    pass


# plano -> (origen, normal, dirección X local). Y local = normal x X.
PLANES = {
    "XY": ((0, 0, 0), (0, 0, 1), (1, 0, 0)),
    "XZ": ((0, 0, 0), (0, -1, 0), (1, 0, 0)),
    "YZ": ((0, 0, 0), (1, 0, 0), (0, 1, 0)),
}


class Plane:
    def __init__(self, name):
        if name not in PLANES:
            raise FeatureError(f"Plano desconocido: {name!r} (válidos: {sorted(PLANES)})")
        o, n, x = PLANES[name]
        self.o, self.n, self.x = (gp_Vec(*o), gp_Vec(*n), gp_Vec(*x))
        self.y = self.n.Crossed(self.x)

    def point(self, u, v):
        p = self.o + self.x.Multiplied(u) + self.y.Multiplied(v)
        return gp_Pnt(p.X(), p.Y(), p.Z())

    def direction(self, u, v):
        d = self.x.Multiplied(u) + self.y.Multiplied(v)
        return gp_Dir(d)


def _wire_from_points(pts):
    poly = BRepBuilderAPI_MakePolygon()
    for p in pts:
        poly.Add(p)
    poly.Close()
    if not poly.IsDone():
        raise FeatureError("No se pudo cerrar el contorno del croquis")
    return poly.Wire()


def _profile_face(plane, ent):
    t = ent["type"]
    if t == "rect":
        cx, cy, w, h = ent.get("cx", 0.0), ent.get("cy", 0.0), ent["w"], ent["h"]
        if w <= 0 or h <= 0:
            raise FeatureError("Rectángulo con ancho/alto no positivo")
        pts = [plane.point(cx - w / 2, cy - h / 2), plane.point(cx + w / 2, cy - h / 2),
               plane.point(cx + w / 2, cy + h / 2), plane.point(cx - w / 2, cy + h / 2)]
        wire = _wire_from_points(pts)
    elif t == "circle":
        r = ent["r"]
        if r <= 0:
            raise FeatureError("Círculo con radio no positivo")
        c = plane.point(ent.get("cx", 0.0), ent.get("cy", 0.0))
        circ = gp_Circ(gp_Ax2(c, gp_Dir(plane.n), gp_Dir(plane.x)), r)
        wire = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circ).Edge()).Wire()
    elif t == "polygon":
        pts = [plane.point(u, v) for u, v in ent["points"]]
        if len(pts) < 3:
            raise FeatureError("Un polígono necesita al menos 3 puntos")
        wire = _wire_from_points(pts)
    else:
        raise FeatureError(f"Entidad de croquis desconocida: {t!r}")
    mf = BRepBuilderAPI_MakeFace(wire, True)
    if not mf.IsDone():
        raise FeatureError("No se pudo crear la cara del perfil")
    return mf.Face()


def _unify(shape):
    u = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
    u.Build()
    return u.Shape()


def _fuse(a, b):
    op = BRepAlgoAPI_Fuse(a, b)
    if not op.IsDone():
        raise FeatureError("Falló la unión booleana")
    return _unify(op.Shape())


def _cut(a, b):
    op = BRepAlgoAPI_Cut(a, b)
    if not op.IsDone():
        raise FeatureError("Falló el corte booleano")
    return _unify(op.Shape())


def _profiles_to_tool(sketch, make_solid):
    """Perfiles 'add' unidos, menos perfiles 'subtract'."""
    plane = Plane(sketch["plane"])
    add, sub = [], []
    for ent in sketch["entities"]:
        solid = make_solid(plane, _profile_face(plane, ent))
        (sub if ent.get("op", "add") == "subtract" else add).append(solid)
    if not add:
        raise FeatureError("El croquis no tiene perfiles de adición")
    tool = add[0]
    for s in add[1:]:
        tool = _fuse(tool, s)
    for s in sub:
        tool = _cut(tool, s)
    return tool


def _combine(body, tool, mode):
    if mode == "add":
        return tool if body is None else _fuse(body, tool)
    if mode == "cut":
        if body is None:
            raise FeatureError("No hay cuerpo del que cortar")
        return _cut(body, tool)
    raise FeatureError(f"Modo desconocido: {mode!r} (use 'add' o 'cut')")


# ---------------------------------------------------------------- operaciones
def op_extrude(body, a, sketches):
    sk = _get_sketch(sketches, a["sketch"])
    depth = a["depth"]
    if depth == 0:
        raise FeatureError("Profundidad de extrusión igual a cero")
    sym, rev = bool(a.get("symmetric", False)), bool(a.get("reverse", False))

    def make(plane, face):
        n = gp_Vec(plane.n.X(), plane.n.Y(), plane.n.Z())
        n = n.Multiplied(-1.0 if rev else 1.0)
        if sym:
            tr = gp_Trsf()
            tr.SetTranslation(n.Multiplied(-depth / 2.0))
            face = BRepBuilderAPI_Transform(face, tr, True).Shape()
            return BRepPrimAPI_MakePrism(face, n.Multiplied(depth)).Shape()
        return BRepPrimAPI_MakePrism(face, n.Multiplied(depth)).Shape()

    return _combine(body, _profiles_to_tool(sk, make), a.get("mode", "add"))


def op_revolve(body, a, sketches):
    sk = _get_sketch(sketches, a["sketch"])
    angle = math.radians(a.get("angle", 360.0))
    px, py = a.get("axis_point", (0.0, 0.0))
    dx, dy = a.get("axis_dir", (0.0, 1.0))
    if dx == 0 and dy == 0:
        raise FeatureError("Eje de revolución sin dirección")

    def make(plane, face):
        axis = gp_Ax1(plane.point(px, py), plane.direction(dx, dy))
        return BRepPrimAPI_MakeRevol(face, axis, angle).Shape()

    return _combine(body, _profiles_to_tool(sk, make), a.get("mode", "add"))


def _to_edge(shape):
    """Compatibilidad entre versiones de OCP (Edge_s en 7.x, Edge en 8.x)."""
    fn = getattr(TopoDS, "Edge_s", None) or TopoDS.Edge
    return fn(shape)


def _unique_edges(shape):
    """Aristas únicas (sin duplicados por caras compartidas)."""
    edges, ex = [], TopExp_Explorer(shape, TopAbs_EDGE)
    while ex.More():
        e = _to_edge(ex.Current())
        if not any(e.IsSame(o) for o in edges):
            edges.append(e)
        ex.Next()
    return edges


def _select_edges(shape, selector):
    (_, _, z0), (_, _, z1) = bbox(shape)
    tol = 1e-6 * max(1.0, abs(z1 - z0))
    out = []
    for e in _unique_edges(shape):
        c = BRepAdaptor_Curve(e)
        if selector == "all":
            out.append(e)
        elif c.GetType() == GeomAbs_Line:
            p0, p1 = c.Value(c.FirstParameter()), c.Value(c.LastParameter())
            if selector == "vertical" and abs(p0.X() - p1.X()) < tol and abs(p0.Y() - p1.Y()) < tol:
                out.append(e)
            elif selector == "top" and abs(p0.Z() - z1) < tol and abs(p1.Z() - z1) < tol:
                out.append(e)
            elif selector == "bottom" and abs(p0.Z() - z0) < tol and abs(p1.Z() - z0) < tol:
                out.append(e)
        elif selector in ("top", "bottom"):
            # arcos/círculos planos en la cara superior/inferior
            p0, p1 = c.Value(c.FirstParameter()), c.Value(c.LastParameter())
            z = z1 if selector == "top" else z0
            if abs(p0.Z() - z) < tol and abs(p1.Z() - z) < tol:
                out.append(e)
    if not out:
        raise FeatureError(f"El selector de aristas {selector!r} no encontró aristas")
    return out


def op_fillet(body, a, sketches):
    if body is None:
        raise FeatureError("No hay cuerpo para redondear")
    mk = BRepFilletAPI_MakeFillet(body)
    for e in _select_edges(body, a.get("edges", "all")):
        mk.Add(a["radius"], e)
    mk.Build()
    if not mk.IsDone():
        raise FeatureError("Falló el redondeo (radio demasiado grande para la geometría)")
    return mk.Shape()


def op_chamfer(body, a, sketches):
    if body is None:
        raise FeatureError("No hay cuerpo para el chaflán")
    mk = BRepFilletAPI_MakeChamfer(body)
    for e in _select_edges(body, a.get("edges", "all")):
        mk.Add(a["distance"], e)
    mk.Build()
    if not mk.IsDone():
        raise FeatureError("Falló el chaflán (distancia demasiado grande para la geometría)")
    return mk.Shape()


def _get_sketch(sketches, sid):
    if sid not in sketches:
        raise FeatureError(f"El croquis {sid!r} no existe o está después de esta operación")
    return sketches[sid]


OPERATIONS = {"extrude": op_extrude, "revolve": op_revolve,
              "fillet": op_fillet, "chamfer": op_chamfer}
