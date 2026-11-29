import json
import zipfile

import numpy as np
import pytest
from mccad import project
from mccad.core.geom import bbox, is_valid, volume
from mccad.core.tree import Feature, FeatureTree
from mccad.io import exchange as ex
from mccad.io.mesh import read_stl, signed_volume, validate_mesh


@pytest.fixture
def body(plate):
    return plate.regenerate()


def test_step_roundtrip_preserves_geometry(body, tmp_path):
    p = tmp_path / "a.step"
    ex.export_step(body, p)
    assert b"ISO-10303-21" in p.read_bytes()[:50]
    s = ex.import_step(p)
    assert is_valid(s)
    assert volume(s) == pytest.approx(volume(body), rel=1e-9)
    assert bbox(s)[0] == pytest.approx(bbox(body)[0], abs=1e-6)
    assert bbox(s)[1] == pytest.approx(bbox(body)[1], abs=1e-6)


def test_brep_roundtrip(body, tmp_path):
    ex.export_brep(body, tmp_path / "a.brep")
    assert volume(ex.import_brep(tmp_path / "a.brep")) == pytest.approx(volume(body), rel=1e-12)


def test_stl_binary_valid_watertight_and_dimensions(body, tmp_path):
    p = tmp_path / "a.stl"
    ex.export_stl(body, p, linear_deflection=0.01)
    v, f = read_stl(p)
    r = validate_mesh(v, f)
    assert r["watertight"] and r["printable"], r["issues"]
    assert r["volume"] == pytest.approx(volume(body), rel=2e-3)      # malla aproxima el círculo
    assert r["size"] == pytest.approx([40, 20, 10], abs=1e-4)


def test_stl_ascii_export_also_readable(body, tmp_path):
    p = tmp_path / "a.stl"
    ex.export_stl(body, p, ascii_mode=True)
    assert p.read_bytes()[:5] == b"solid"
    v, f = read_stl(p)
    assert validate_mesh(v, f)["watertight"]


def test_mesh_resolution_control(body, tmp_path):
    ex.export_stl(body, tmp_path / "c.stl", linear_deflection=0.5)
    ex.export_stl(body, tmp_path / "f.stl", linear_deflection=0.005)
    assert len(read_stl(tmp_path / "f.stl")[1]) > len(read_stl(tmp_path / "c.stl")[1])


def test_3mf_valid_package_and_geometry(body, tmp_path):
    p = tmp_path / "a.3mf"
    ex.export_3mf(body, p)
    with zipfile.ZipFile(p) as z:
        assert {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"} <= set(z.namelist())
        assert z.testzip() is None
    v, f = ex.read_3mf(p)
    assert abs(signed_volume(v, f)) == pytest.approx(volume(body), rel=2e-3)
    assert validate_mesh(v, f)["watertight"]


def test_obj_export_counts(body, tmp_path):
    p = tmp_path / "a.obj"
    ex.export_obj(body, p)
    lines = p.read_text().splitlines()
    nv = sum(l.startswith("v ") for l in lines)
    nf = sum(l.startswith("f ") for l in lines)
    assert nv > 8 and nf > 12
    idx = [int(i) for l in lines if l.startswith("f ") for i in l.split()[1:]]
    assert min(idx) >= 1 and max(idx) <= nv


# ------------------------------------------------ validación de mallas dañadas
def _cube():
    v = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float)
    f = np.array([[0, 2, 3], [0, 3, 1], [4, 5, 7], [4, 7, 6], [0, 1, 5], [0, 5, 4],
                  [2, 6, 7], [2, 7, 3], [0, 4, 6], [0, 6, 2], [1, 3, 7], [1, 7, 5]])
    return v, f[:, ::-1].copy()   # orientación exterior (normales hacia fuera)


def test_validator_accepts_good_cube():
    v, f = _cube()
    r = validate_mesh(v, f)
    assert r["watertight"] and r["volume"] == pytest.approx(1.0) and r["printable"]


def test_validator_detects_open_mesh():
    v, f = _cube()
    r = validate_mesh(v, f[:-1])                      # quitar un triángulo
    assert not r["watertight"] and r["open_edges"] > 0 and not r["printable"]


def test_validator_detects_inverted_normals():
    v, f = _cube()
    assert not validate_mesh(v, f)["inverted_normals"]
    r = validate_mesh(v, f[:, ::-1])                  # invertir todas las normales
    assert r["inverted_normals"] and not r["printable"]
    assert r["signed_volume"] == pytest.approx(-1.0)


def test_validator_detects_non_manifold_edge():
    v, f = _cube()
    v = np.vstack([v, [[0.5, 0.5, 2.0]]])
    f = np.vstack([f, [[0, 1, 8]]])                   # tercera cara sobre la arista 0-1
    r = validate_mesh(v, f)
    assert r["non_manifold_edges"] >= 1 and not r["printable"]


# ------------------------------------------------------------------ proyectos
def test_project_save_load_roundtrip(plate, tmp_path):
    p = tmp_path / "pieza.mccad"
    m = project.save_project(plate, p)
    assert m["format"] == "mccad-project" and m["format_version"] == 1
    t2, m2 = project.load_project(p)
    assert volume(t2.body) == pytest.approx(volume(plate.body))
    assert t2.parameters == plate.parameters
    t2.set_parameter("d", 25)                          # sigue siendo paramétrico tras cargar
    t2.edit_feature("C1", depth=25)
    assert volume(t2.regenerate()) == pytest.approx(40 * 20 * 25 - np.pi * 25 * 25, rel=1e-9)


def test_project_versions_and_restore(plate, tmp_path):
    p = tmp_path / "pieza.mccad"
    project.save_project(plate, p)
    v1 = volume(plate.body)
    plate.set_parameter("d", 30)
    plate.edit_feature("C1", depth=30)
    project.save_project(plate, p)
    assert len(project.list_versions(str(p))) == 1
    project.restore_version(str(p), project.list_versions(str(p))[0])
    t, _ = project.load_project(p)
    assert volume(t.body) == pytest.approx(v1)


def test_project_rejects_corrupt_and_foreign_files(tmp_path):
    bad = tmp_path / "x.mccad"
    bad.write_bytes(b"no soy un zip")
    with pytest.raises(project.ProjectError):
        project.load_project(bad)
    foreign = tmp_path / "y.mccad"
    with zipfile.ZipFile(foreign, "w") as z:
        z.writestr("manifest.json", json.dumps({"format": "otro"}))
        z.writestr("model.json", "{}")
    with pytest.raises(project.ProjectError):
        project.load_project(foreign)


def test_project_rejects_newer_format(plate, tmp_path):
    p = tmp_path / "n.mccad"
    project.save_project(plate, p)
    with zipfile.ZipFile(p) as z:
        files = {n: z.read(n) for n in z.namelist()}
    man = json.loads(files["manifest.json"]); man["format_version"] = 99
    files["manifest.json"] = json.dumps(man).encode()
    with zipfile.ZipFile(p, "w") as z:
        for n, d in files.items():
            z.writestr(n, d)
    with pytest.raises(project.ProjectError, match="más nuevo"):
        project.load_project(p)


def test_autosave_creates_recoverable_copy(plate, tmp_path):
    p = str(tmp_path / "pieza.mccad")
    plate.regenerate()
    a = project.autosave(plate, p)
    t, _ = project.load_project(a)
    assert volume(t.body) == pytest.approx(volume(plate.body))
