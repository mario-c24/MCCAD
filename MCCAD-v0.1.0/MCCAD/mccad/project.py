"""Formato de proyecto .mccad (ZIP: manifest.json + model.json + model.brep) con versiones."""
import json
import os
import shutil
import tempfile
import time
import zipfile

from . import PROJECT_FORMAT_VERSION, __version__
from .core.geom import bbox, volume
from .core.tree import FeatureTree
from .io.exchange import export_brep

FORMAT_ID = "mccad-project"
MAX_VERSIONS = 10


class ProjectError(RuntimeError):
    pass


def _versions_dir(path):
    return f"{path}.versions"


def save_project(tree, path, name=None):
    """Guarda el proyecto. Si ya existe, la versión previa pasa a <ruta>.versions/."""
    path = str(path)
    body = tree.regenerate()
    if tree.errors:
        raise ProjectError(f"El modelo tiene errores, no se guarda: {tree.errors}")
    if os.path.exists(path):
        vd = _versions_dir(path)
        os.makedirs(vd, exist_ok=True)
        shutil.copy2(path, os.path.join(vd, time.strftime("%Y%m%d-%H%M%S") + f"-{time.time_ns() % 10**6:06d}.mccad"))
        for old in sorted(os.listdir(vd))[:-MAX_VERSIONS]:
            os.remove(os.path.join(vd, old))
    manifest = {"format": FORMAT_ID, "format_version": PROJECT_FORMAT_VERSION, "app_version": __version__,
                "name": name or os.path.splitext(os.path.basename(path))[0],
                "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "summary": ({"volume": volume(body), "bbox": bbox(body)} if body is not None else {})}
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
        z.writestr("model.json", json.dumps(tree.to_dict(), indent=2))
        if body is not None:
            with tempfile.TemporaryDirectory() as d:
                export_brep(body, os.path.join(d, "m.brep"))
                z.write(os.path.join(d, "m.brep"), "model.brep")
    os.replace(tmp, path)      # escritura atómica: nunca deja un archivo a medias
    return manifest


def load_project(path, verify=True):
    try:
        with zipfile.ZipFile(path) as z:
            manifest = json.loads(z.read("manifest.json"))
            model = json.loads(z.read("model.json"))
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError) as e:
        raise ProjectError(f"Archivo de proyecto inválido o dañado: {path}") from e
    if manifest.get("format") != FORMAT_ID:
        raise ProjectError("El archivo no es un proyecto MCCAD")
    if manifest.get("format_version", 0) > PROJECT_FORMAT_VERSION:
        raise ProjectError(f"Proyecto creado con un formato más nuevo (v{manifest['format_version']}); actualice MCCAD")
    tree = FeatureTree.from_dict(model)
    body = tree.regenerate()
    if tree.errors:
        raise ProjectError(f"Errores al regenerar el modelo: {tree.errors}")
    s = manifest.get("summary", {})
    if verify and body is not None and s and abs(volume(body) - s["volume"]) > 1e-6 * max(1.0, s["volume"]):
        raise ProjectError("Verificación de integridad fallida: el volumen regenerado no coincide")
    return tree, manifest


def autosave(tree, path):
    """Guarda una copia de recuperación junto al proyecto (<ruta>.autosave)."""
    target = f"{path}.autosave"
    tmp_tree = FeatureTree.from_dict(tree.to_dict())
    save_project(tmp_tree, target)
    return target


def list_versions(path):
    vd = _versions_dir(path)
    return sorted(os.listdir(vd)) if os.path.isdir(vd) else []


def restore_version(path, version_file):
    src = os.path.join(_versions_dir(path), version_file)
    if not os.path.exists(src):
        raise ProjectError(f"No existe la versión {version_file}")
    load_project(src)          # validar antes de restaurar
    shutil.copy2(path, os.path.join(_versions_dir(path), "pre-restore.mccad"))
    shutil.copy2(src, path)
