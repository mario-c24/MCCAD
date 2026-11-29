"""Lectura de STL y validación de mallas para impresión 3D."""
import struct

import numpy as np


def read_stl(path, weld_decimals=6):
    """Lee STL binario o ASCII. Devuelve (vértices soldados Nx3, caras Mx3)."""
    data = open(path, "rb").read()
    tris = None
    if len(data) >= 84:
        n = struct.unpack("<I", data[80:84])[0]
        if 84 + 50 * n == len(data):          # tamaño exacto => binario
            arr = np.frombuffer(data, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)),
                                                      ("a", "<u2")]), count=n, offset=84)
            tris = arr["v"].astype(np.float64)
    if tris is None:
        vals = [list(map(float, ln.split()[1:4])) for ln in data.decode("ascii", "ignore").splitlines()
                if ln.strip().startswith("vertex")]
        tris = np.array(vals, dtype=np.float64).reshape(-1, 3, 3)
    flat = np.round(tris.reshape(-1, 3), weld_decimals)
    uniq, inv = np.unique(flat, axis=0, return_inverse=True)
    return uniq, inv.reshape(-1, 3)


def signed_volume(v, f):
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def validate_mesh(v, f, min_area=1e-12):
    """Informe de calidad de malla para fabricación.

    - open_edges: aristas con un solo triángulo (malla abierta)
    - non_manifold_edges: aristas con más de 2 triángulos
    - inconsistent_edges: aristas recorridas dos veces en el mismo sentido (normales mezcladas)
    - inverted: volumen con signo negativo (normales hacia dentro)
    - degenerate: triángulos de área ~0
    """
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2.0
    degenerate = int((area < min_area).sum())

    directed = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    und = np.sort(directed, axis=0 if False else 1)
    _, counts = np.unique(und, axis=0, return_counts=True)
    open_edges = int((counts == 1).sum())
    non_manifold = int((counts > 2).sum())
    _, dcounts = np.unique(directed, axis=0, return_counts=True)
    inconsistent = int((dcounts > 1).sum())

    vol = signed_volume(v, f)
    watertight = open_edges == 0 and non_manifold == 0
    lo, hi = v.min(axis=0), v.max(axis=0)
    issues = []
    if open_edges: issues.append(f"{open_edges} aristas abiertas (geometría no cerrada)")
    if non_manifold: issues.append(f"{non_manifold} aristas non-manifold")
    if inconsistent: issues.append(f"{inconsistent} aristas con orientación inconsistente")
    if degenerate: issues.append(f"{degenerate} triángulos degenerados")
    if watertight and not inconsistent and vol < 0: issues.append("normales invertidas (volumen negativo)")
    return {"triangles": int(len(f)), "vertices": int(len(v)), "volume": abs(vol) if watertight else vol,
            "signed_volume": vol, "bbox_min": lo.tolist(), "bbox_max": hi.tolist(),
            "size": (hi - lo).tolist(), "watertight": watertight, "open_edges": open_edges,
            "non_manifold_edges": non_manifold, "inconsistent_edges": inconsistent,
            "inverted_normals": bool(watertight and not inconsistent and vol < 0),
            "degenerate_triangles": degenerate, "printable": not issues, "issues": issues}
