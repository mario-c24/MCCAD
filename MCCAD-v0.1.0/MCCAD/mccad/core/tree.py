"""Árbol de características paramétrico con regeneración incremental.

Cada característica guarda sus argumentos (números o expresiones sobre parámetros).
Al cambiar un parámetro solo se regenera desde la primera característica afectada;
las anteriores se reutilizan de la caché.
"""
from dataclasses import dataclass, field

from .expr import ExprError, evaluate
from .features import OPERATIONS, FeatureError

# claves cuyo valor es texto (no se evalúa como expresión)
_TEXT_KEYS = {"plane", "type", "op", "mode", "sketch", "edges", "id"}


def _resolve(obj, params, used, key=None):
    if isinstance(obj, dict):
        return {k: _resolve(v, params, used, k) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_resolve(v, params, used, key) for v in obj]
    if isinstance(obj, bool) or key in _TEXT_KEYS:
        return obj
    if isinstance(obj, (int, float, str)):
        val, u = evaluate(obj, params)
        used |= u
        return val
    return obj


@dataclass
class Feature:
    id: str
    type: str                      # "sketch" | "extrude" | "revolve" | "fillet" | "chamfer"
    args: dict = field(default_factory=dict)
    suppressed: bool = False


class FeatureTree:
    def __init__(self):
        self.parameters = {}       # nombre -> número o expresión
        self.features = []         # lista ordenada de Feature
        self._cache = []           # por índice: (cuerpo, croquis_resueltos)
        self._deps = []            # por índice: parámetros usados (resueltos)
        self._valid_upto = 0       # las primeras N entradas de caché son válidas
        self.recomputed = []       # ids recalculados en la última regeneración
        self.errors = {}           # id -> mensaje

    # ----------------------------------------------------------- edición
    def set_parameter(self, name, value):
        self.parameters[name] = value
        self._invalidate_for({name})

    def add_feature(self, feature):
        if any(f.id == feature.id for f in self.features):
            raise ValueError(f"Ya existe una característica con id {feature.id!r}")
        self.features.append(feature)
        self._valid_upto = min(self._valid_upto, len(self.features) - 1)

    def edit_feature(self, fid, **new_args):
        i = self._index(fid)
        self.features[i].args.update(new_args)
        self._valid_upto = min(self._valid_upto, i)

    def suppress(self, fid, flag=True):
        i = self._index(fid)
        self.features[i].suppressed = flag
        self._valid_upto = min(self._valid_upto, i)

    def remove_feature(self, fid):
        i = self._index(fid)
        del self.features[i]
        self._valid_upto = min(self._valid_upto, i)

    def _index(self, fid):
        for i, f in enumerate(self.features):
            if f.id == fid:
                return i
        raise KeyError(fid)

    def _invalidate_for(self, names):
        """Invalida desde la primera característica que dependa (directa o por
        parámetros derivados) de `names`."""
        affected = set(names)
        changed = True
        while changed:                      # cierre transitivo sobre parámetros derivados
            changed = False
            for pname, expr in self.parameters.items():
                if pname in affected or isinstance(expr, (int, float)):
                    continue
                try:
                    _, used = evaluate(expr, {k: 0.0 for k in self.parameters})
                except ExprError:
                    used = set()
                if used & affected:
                    affected.add(pname)
                    changed = True
        for i, deps in enumerate(self._deps[: self._valid_upto]):
            if deps & affected:
                self._valid_upto = min(self._valid_upto, i)
                return

    # ------------------------------------------------------ parámetros
    def _resolve_parameters(self):
        """Evalúa parámetros (pueden referenciarse entre sí) por pasadas sucesivas."""
        resolved, pending = {}, dict(self.parameters)
        for _ in range(len(pending) + 1):
            progress = False
            for name, expr in list(pending.items()):
                try:
                    resolved[name], _ = evaluate(expr, resolved)
                    del pending[name]
                    progress = True
                except ExprError:
                    continue
            if not pending:
                break
            if not progress:
                raise ExprError(f"Parámetros con referencias circulares o inválidas: {sorted(pending)}")
        return resolved

    # ---------------------------------------------------- regeneración
    def regenerate(self):
        """Regenera lo necesario. Devuelve el cuerpo final (o None)."""
        params = self._resolve_parameters()
        start = self._valid_upto
        self._cache = self._cache[:start]
        self._deps = self._deps[:start]
        self.recomputed, self.errors = [], {}
        sketches, body = {}, None
        if start:
            body, sketches = self._cache[start - 1]
            sketches = dict(sketches)
        for i in range(start, len(self.features)):
            f = self.features[i]
            used = set()
            try:
                if f.suppressed:
                    pass
                else:
                    args = _resolve(f.args, params, used)
                    if f.type == "sketch":
                        sketches = {**sketches, f.id: {"plane": args["plane"], "entities": args["entities"]}}
                    elif f.type in OPERATIONS:
                        body = OPERATIONS[f.type](body, args, sketches)
                    else:
                        raise FeatureError(f"Tipo de característica desconocido: {f.type!r}")
            except (FeatureError, ExprError, KeyError) as e:
                self.errors[f.id] = f"{type(e).__name__}: {e}"
                self._valid_upto = i
                self._cache.append((body, dict(sketches)))
                self._deps.append(used)
                self._cache = self._cache[:i]  # no confiar en lo posterior al error
                self._deps = self._deps[:i]
                return body
            self.recomputed.append(f.id)
            self._cache.append((body, dict(sketches)))
            self._deps.append(used)
        self._valid_upto = len(self.features)
        return body

    @property
    def body(self):
        return self._cache[-1][0] if self._cache else None

    # ------------------------------------------------ (de)serialización
    def to_dict(self):
        return {"parameters": self.parameters,
                "features": [{"id": f.id, "type": f.type, "args": f.args,
                              "suppressed": f.suppressed} for f in self.features]}

    @classmethod
    def from_dict(cls, d):
        t = cls()
        t.parameters = dict(d.get("parameters", {}))
        t.features = [Feature(x["id"], x["type"], x.get("args", {}), x.get("suppressed", False))
                      for x in d.get("features", [])]
        return t
