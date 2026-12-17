"""MathAi TreeNode -> Bivariate. Only .name and .children are used."""
from fractions import Fraction
from .base import *
from .bivariate import Bivariate

_RELATIONS = {"f_eq": "=", "f_gt": ">", "f_ge": ">=", "f_lt": "<", "f_le": "<="}
_MAX_POWER = 32


class _NotPossible(Exception):
    pass


# A polynomial is {(power of x, power of y): coefficient}, with no zero entries
def _add(p, q, sign=1):
    out = dict(p)
    for k, v in q.items():
        out[k] = out.get(k, 0) + sign * v
    return {k: v for k, v in out.items() if v}


def _mul(p, q):
    out = {}
    for (i, j), u in p.items():
        for (k, l), v in q.items():
            out = _add(out, {(i + k, j + l): u * v})
    return out


def _constant(p):
    if any(k != (0, 0) for k in p):
        raise _NotPossible
    return p.get((0, 0), Fraction(0))


def _poly(node, variables):
    name = node.name
    if name.startswith("d_"):
        value = Fraction(name[2:])
        return {(0, 0): value} if value else {}
    if name in variables:
        return {(1, 0) if name == variables[0] else (0, 1): Fraction(1)}

    args = [_poly(child, variables) for child in node.children]
    if name == "f_add":
        out = {}
        for p in args:
            out = _add(out, p)
        return out
    if name == "f_mul":
        out = {(0, 0): Fraction(1)}
        for p in args:
            out = _mul(out, p)
        return out
    if name == "f_sub":
        return _add(args[0], args[1], -1)
    if name == "f_neg":
        return _add({}, args[0], -1)
    if name == "f_div":
        d = _constant(args[1])
        if d == 0:
            raise _NotPossible
        return {k: v / d for k, v in args[0].items()}
    if name == "f_pow":
        n = _constant(args[1])
        if n.denominator != 1 or not 0 <= n <= _MAX_POWER or (n == 0 and not args[0]):
            raise _NotPossible
        out = {(0, 0): Fraction(1)}
        for _ in range(int(n)):
            out = _mul(out, args[0])
        return out
    raise _NotPossible            # other variable, sin, sqrt, pi, ...


def _convert(node, variables):
    name = node.name
    if name in ("s_true", "s_false"):
        return Bivariate(0, 0, 1, ">" if name == "s_true" else "<")
    if name in _RELATIONS:
        left, right = (_poly(child, variables) for child in node.children)
        p = _add(left, right, -1)                       # left - right <op> 0
        if any(i + j > 1 for i, j in p):
            raise _NotPossible                          # not linear
        return Bivariate(p.get((1, 0), 0), p.get((0, 1), 0), p.get((0, 0), 0),
                         _RELATIONS[name])

    if name not in ("f_and", "f_or", "f_not", "f_imply", "f_equiv"):
        raise _NotPossible
    args = [_convert(child, variables) for child in node.children]
    if name == "f_not":
        return ~args[0]
    if name == "f_imply":
        return ~args[0] | args[1]
    if name == "f_equiv":
        return ~(args[0] ^ args[1])
    out = args[0]
    for item in args[1:]:
        out = out & item if name == "f_and" else out | item
    return out


def to_bivariate(node, variables=("v_0", "v_1")):
    """Return a Bivariate, or None if the tree is not a boolean
    combination of linear (in)equalities in the two variables."""
    try:
        return _convert(node, variables)
    except _NotPossible:
        return None

def bivariate_inequality(node):
    eq = to_bivariate(node)
    if eq is None:
        return node
    eq.solve()
    if eq.is_everything():
        return TreeNode("s_true")
    elif eq.is_empty():
        return TreeNode("s_false")
    return node
