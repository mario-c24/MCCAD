"""Evaluador seguro de expresiones paramétricas (p. ej. "ancho/2 + 3")."""
import ast
import math

_FUNCS = {n: getattr(math, n) for n in
          ("sqrt", "sin", "cos", "tan", "atan", "atan2", "radians", "degrees", "floor", "ceil")}
_FUNCS.update(abs=abs, min=min, max=max, round=round)
_CONSTS = {"pi": math.pi}


class ExprError(ValueError):
    pass


def evaluate(expr, params):
    """Evalúa `expr` con `params`. Devuelve (valor, conjunto_de_nombres_usados)."""
    if isinstance(expr, (int, float)) and not isinstance(expr, bool):
        return float(expr), set()
    used = set()
    try:
        tree = ast.parse(str(expr).strip(), mode="eval")
    except SyntaxError as e:
        raise ExprError(f"Expresión inválida: {expr!r}") from e

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.Name):
            if n.id in params:
                used.add(n.id)
                return params[n.id]
            if n.id in _CONSTS:
                return _CONSTS[n.id]
            raise ExprError(f"Parámetro desconocido: {n.id!r}")
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            ops = {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b,
                   ast.Div: lambda: a / b, ast.Pow: lambda: a ** b, ast.Mod: lambda: a % b}
            if type(n.op) in ops:
                try:
                    return float(ops[type(n.op)]())
                except ZeroDivisionError as e:
                    raise ExprError(f"División por cero en {expr!r}") from e
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS:
            return float(_FUNCS[n.func.id](*[ev(a) for a in n.args]))
        raise ExprError(f"Elemento no permitido en la expresión {expr!r}")

    return ev(tree), used
