import argparse
import os
import sys

from . import __version__


def selftest(outdir):
    from .core.geom import volume
    from .core.tree import Feature, FeatureTree
    from .io import exchange
    from .io.mesh import read_stl, validate_mesh

    os.makedirs(outdir, exist_ok=True)
    t = FeatureTree()
    t.parameters = {"w": 40, "h": 20, "d": 10, "r": "h/4"}
    t.add_feature(Feature("S1", "sketch", {"plane": "XY", "entities": [{"type": "rect", "w": "w", "h": "h"}]}))
    t.add_feature(Feature("E1", "extrude", {"sketch": "S1", "depth": "d"}))
    t.add_feature(Feature("S2", "sketch", {"plane": "XY", "entities": [{"type": "circle", "r": "r"}]}))
    t.add_feature(Feature("C1", "extrude", {"sketch": "S2", "depth": "d", "mode": "cut"}))
    body = t.regenerate()
    if t.errors:
        print("ERROR:", t.errors)
        return 1
    exchange.export_step(body, os.path.join(outdir, "placa.step"))
    exchange.export_stl(body, os.path.join(outdir, "placa.stl"))
    exchange.export_3mf(body, os.path.join(outdir, "placa.3mf"))
    r = validate_mesh(*read_stl(os.path.join(outdir, "placa.stl")))
    print(f"MCCAD {__version__} - autotest OK")
    print(f"Volumen: {volume(body):.2f} mm3 | malla estanca: {r['watertight']} | archivos en: {os.path.abspath(outdir)}")
    return 0 if r["watertight"] else 1


def main():
    ap = argparse.ArgumentParser(prog="mccad")
    ap.add_argument("--selftest", action="store_true", help="crea una pieza de prueba y exporta STEP/STL/3MF")
    ap.add_argument("--out", default="mccad_salida")
    a = ap.parse_args()
    if a.selftest or len(sys.argv) == 1:   # doble clic en el .exe = autotest
        code = selftest(a.out)
        if len(sys.argv) == 1:
            input("\nPulsa Enter para cerrar...")
        sys.exit(code)


if __name__ == "__main__":
    main()
