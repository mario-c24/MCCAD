import pytest
from mccad.core.tree import Feature, FeatureTree


@pytest.fixture
def plate():
    """Placa 40x20x10 con agujero central de radio h/4 (paramétrica)."""
    t = FeatureTree()
    t.parameters = {"w": 40, "h": 20, "d": 10, "r": "h/4"}
    t.add_feature(Feature("S1", "sketch", {"plane": "XY", "entities": [
        {"type": "rect", "w": "w", "h": "h"}]}))
    t.add_feature(Feature("E1", "extrude", {"sketch": "S1", "depth": "d"}))
    t.add_feature(Feature("S2", "sketch", {"plane": "XY", "entities": [
        {"type": "circle", "r": "r"}]}))
    t.add_feature(Feature("C1", "extrude", {"sketch": "S2", "depth": "d", "mode": "cut"}))
    return t
