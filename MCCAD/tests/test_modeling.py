import math
import time

import pytest
from mccad.core.features import FeatureError
from mccad.core.geom import bbox, is_valid, volume
from mccad.core.tree import Feature, FeatureTree

PI = math.pi


def test_extrude_box_volume_and_bbox():
    t = FeatureTree()
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": 40, "h": 20}]}))
    t.add_feature(Feature("E", "extrude", {"sketch": "S", "depth": 10}))
    b = t.regenerate()
    assert not t.errors and is_valid(b)
    assert volume(b) == pytest.approx(8000)
    lo, hi = bbox(b)
    assert lo == pytest.approx((-20, -10, 0)) and hi == pytest.approx((20, 10, 10))


def test_cut_extrude_hole(plate):
    b = plate.regenerate()
    assert not plate.errors and is_valid(b)
    assert volume(b) == pytest.approx(40 * 20 * 10 - PI * 5**2 * 10, rel=1e-9)


def test_boolean_subtract_profile_in_same_sketch():
    t = FeatureTree()
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": [
        {"type": "rect", "w": 30, "h": 30}, {"type": "circle", "r": 5, "op": "subtract"}]}))
    t.add_feature(Feature("E", "extrude", {"sketch": "S", "depth": 4}))
    assert volume(t.regenerate()) == pytest.approx((900 - PI * 25) * 4)


def test_extrude_union_of_two_features():
    t = FeatureTree()
    t.add_feature(Feature("S1", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": 10, "h": 10}]}))
    t.add_feature(Feature("E1", "extrude", {"sketch": "S1", "depth": 10}))
    t.add_feature(Feature("S2", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": 4, "h": 4}]}))
    t.add_feature(Feature("E2", "extrude", {"sketch": "S2", "depth": 20}))  # sobresale 10 por encima
    assert volume(t.regenerate()) == pytest.approx(1000 + 4 * 4 * 10)


def test_symmetric_extrude_centered():
    t = FeatureTree()
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": 10, "h": 10}]}))
    t.add_feature(Feature("E", "extrude", {"sketch": "S", "depth": 20, "symmetric": True}))
    lo, hi = bbox(t.regenerate())
    assert lo[2] == pytest.approx(-10) and hi[2] == pytest.approx(10)


@pytest.mark.parametrize("plane,axis", [("XZ", 1), ("YZ", 0)])
def test_other_planes_extrude_direction(plane, axis):
    t = FeatureTree()
    t.add_feature(Feature("S", "sketch", {"plane": plane, "entities": [{"type": "rect", "w": 10, "h": 10}]}))
    t.add_feature(Feature("E", "extrude", {"sketch": "S", "depth": 7}))
    lo, hi = bbox(t.regenerate())
    assert (hi[axis] - lo[axis]) == pytest.approx(7)


def test_revolve_cylinder_volume():
    t = FeatureTree()
    # rectángulo de x∈[0,5], y∈[0,20] girado 360° alrededor del eje Y local => cilindro r=5 h=20
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": [
        {"type": "rect", "cx": 2.5, "cy": 10, "w": 5, "h": 20}]}))
    t.add_feature(Feature("R", "revolve", {"sketch": "S", "angle": 360}))
    b = t.regenerate()
    assert not t.errors and volume(b) == pytest.approx(PI * 25 * 20, rel=1e-9)


def test_revolve_cut():
    t = FeatureTree()
    t.add_feature(Feature("S1", "sketch", {"plane": "XY", "entities": [{"type": "rect", "cx": 0, "cy": 10, "w": 20, "h": 20}]}))
    t.add_feature(Feature("E", "extrude", {"sketch": "S1", "depth": 20}))
    t.add_feature(Feature("S2", "sketch", {"plane": "XY", "entities": [{"type": "rect", "cx": 2.5, "cy": 10, "w": 5, "h": 20}]}))
    t.add_feature(Feature("R", "revolve", {"sketch": "S2", "angle": 360, "mode": "cut"}))
    # el eje queda en z=0 y el bloque ocupa z∈[0,20]: solo la mitad del cilindro está dentro
    assert volume(t.regenerate()) == pytest.approx(20 * 20 * 20 - PI * 25 * 20 / 2, rel=1e-9)


def test_fillet_vertical_edges_volume():
    t = FeatureTree()
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": 40, "h": 20}]}))
    t.add_feature(Feature("E", "extrude", {"sketch": "S", "depth": 10}))
    t.add_feature(Feature("F", "fillet", {"radius": 2, "edges": "vertical"}))
    b = t.regenerate()
    assert not t.errors and volume(b) == pytest.approx(8000 - 4 * (4 - PI) * 10, rel=1e-9)


def test_chamfer_top_edges_volume():
    t = FeatureTree()
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": 20, "h": 20}]}))
    t.add_feature(Feature("E", "extrude", {"sketch": "S", "depth": 10}))
    t.add_feature(Feature("C", "chamfer", {"distance": 1, "edges": "top"}))
    b = t.regenerate()
    assert not t.errors and is_valid(b)
    assert volume(b) < 4000
    # perímetro 80 * área de la sección triangular 0.5, menos solape de esquinas (pequeño)
    assert volume(b) == pytest.approx(4000 - 80 * 0.5, abs=1.5)


# ---------------------------------------------------------------- paramétrico
def test_parametric_change_updates_dependent_features(plate):
    plate.regenerate()
    plate.set_parameter("h", 30)          # r = h/4 depende de h; el corte debe seguirlo
    b = plate.regenerate()
    assert not plate.errors
    assert volume(b) == pytest.approx(40 * 30 * 10 - PI * 7.5**2 * 10, rel=1e-9)


def test_incremental_regeneration_only_recomputes_affected(plate):
    plate.regenerate()
    assert plate.recomputed == ["S1", "E1", "S2", "C1"]
    plate.set_parameter("r", 3)           # solo lo usan S2 y C1
    plate.regenerate()
    assert plate.recomputed == ["S2", "C1"]
    plate.regenerate()
    assert plate.recomputed == []         # nada cambió


def test_edit_early_feature_regenerates_downstream(plate):
    plate.regenerate()
    plate.edit_feature("E1", depth=20)
    plate.edit_feature("C1", depth=20)
    assert volume(plate.regenerate()) == pytest.approx(40 * 20 * 20 - PI * 25 * 20, rel=1e-9)


def test_suppress_feature(plate):
    plate.regenerate()
    plate.suppress("C1")
    assert volume(plate.regenerate()) == pytest.approx(8000)
    plate.suppress("C1", False)
    assert volume(plate.regenerate()) < 8000


def test_derived_parameters_and_expressions():
    t = FeatureTree()
    t.parameters = {"a": 10, "b": "a*2", "c": "b + sqrt(16)"}
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": "c", "h": "a"}]}))
    t.add_feature(Feature("E", "extrude", {"sketch": "S", "depth": 1}))
    assert volume(t.regenerate()) == pytest.approx(24 * 10)
    t.set_parameter("a", 5)               # a -> b -> c -> sketch
    assert volume(t.regenerate()) == pytest.approx((10 + 4) * 5)


# ------------------------------------------------------------------ errores
def test_fillet_radius_too_large_reports_error_not_crash():
    t = FeatureTree()
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": 10, "h": 10}]}))
    t.add_feature(Feature("E", "extrude", {"sketch": "S", "depth": 2}))
    t.add_feature(Feature("F", "fillet", {"radius": 50, "edges": "all"}))
    t.regenerate()
    assert "F" in t.errors


def test_invalid_inputs_are_reported():
    t = FeatureTree()
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": -5, "h": 10}]}))
    t.add_feature(Feature("E", "extrude", {"sketch": "S", "depth": 3}))
    t.regenerate()
    assert "S" not in t.errors and "E" in t.errors  # el perfil inválido falla al construirse
    t2 = FeatureTree()
    t2.add_feature(Feature("E", "extrude", {"sketch": "NOPE", "depth": 3}))
    t2.regenerate()
    assert "E" in t2.errors


def test_unknown_parameter_and_unsafe_expression():
    t = FeatureTree()
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": "zzz", "h": 1}]}))
    t.regenerate()
    assert "S" in t.errors
    t = FeatureTree()
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": [
        {"type": "rect", "w": "__import__('os').system('echo hi')", "h": 1}]}))
    t.regenerate()
    assert "S" in t.errors


# --------------------------------------------------------------- rendimiento
def _grid_plate(n):
    t = FeatureTree()
    ents = [{"type": "rect", "w": n * 10 + 10, "h": n * 10 + 10}]
    for i in range(n):
        for j in range(n):
            ents.append({"type": "circle", "cx": (i - (n - 1) / 2) * 10, "cy": (j - (n - 1) / 2) * 10,
                         "r": 2, "op": "subtract"})
    t.add_feature(Feature("S", "sketch", {"plane": "XY", "entities": ents}))
    t.add_feature(Feature("E", "extrude", {"sketch": "S", "depth": 5}))
    return t


@pytest.mark.parametrize("n,limit", [(1, 2), (5, 10), (10, 30)])
def test_performance_and_correctness_grid(n, limit):
    t = _grid_plate(n)
    t0 = time.perf_counter()
    b = t.regenerate()
    dt = time.perf_counter() - t0
    side = n * 10 + 10
    assert volume(b) == pytest.approx((side * side - n * n * PI * 4) * 5, rel=1e-9)
    assert dt < limit, f"regeneración demasiado lenta: {dt:.1f}s"
    print(f"\n[perf] {n*n} agujeros: {dt:.2f}s")
