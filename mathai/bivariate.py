"""One object per (in)equality in x and y, combined with & | ~ ^ -."""
from fractions import Fraction
from functools import cached_property

from .arrangement import build_graph, solve, _sign, _TEST


class Bivariate:
    def __init__(self, a, b, c, op):
        """The set of points where a*x + b*y + c <op> 0."""
        a, b, c = (Fraction(str(v)) for v in (a, b, c))
        test = _TEST[op]
        if a == 0 and b == 0:                      # no x or y: plainly true or false
            value = test(_sign(c))
            self.lines, self._rule = (), lambda env: value
        else:
            line = (a, b, c)
            self.lines, self._rule = (line,), lambda env: test(env[line])

    @classmethod
    def _make(cls, lines, rule):
        obj = object.__new__(cls)
        obj.lines, obj._rule = tuple(dict.fromkeys(lines)), rule
        return obj

    def __and__(self, o):
        return self._make(self.lines + o.lines, lambda e: self._rule(e) and o._rule(e))

    def __or__(self, o):
        return self._make(self.lines + o.lines, lambda e: self._rule(e) or o._rule(e))

    def __xor__(self, o):
        return self._make(self.lines + o.lines, lambda e: self._rule(e) != o._rule(e))

    def __sub__(self, o):
        return self & ~o

    def __invert__(self):
        return self._make(self.lines, lambda e: not self._rule(e))

    def __bool__(self):
        raise TypeError("use & | ~ instead of and / or / not")

    def contains(self, x, y):
        x, y = Fraction(str(x)), Fraction(str(y))
        return self._rule({(a, b, c): _sign(a * x + b * y + c) for a, b, c in self.lines})

    def _condition(self, signs):
        return self._rule(dict(zip(self.lines, signs)))

    @cached_property
    def graph(self):
        if self.lines:
            return build_graph([list(row) for row in zip(*self.lines)])
        plane = {"vertices": [], "edges": [], "unbounded": True, "signs": ()}
        return {"radius_sq": Fraction(1), "vertices": [], "edges": [], "faces": [plane]}

    def solve(self):
        """Ids into self.graph of the vertices, edges and faces in the set."""
        return solve(self.graph, self._condition)

    def is_empty(self):
        return not any(self.solve().values())

    def is_everything(self):
        return (~self).is_empty()

    def equivalent(self, o):
        return (self ^ o).is_empty()

"""
if __name__ == "__main__":
    A = Bivariate(1, 0, 0, ">")        # x > 0
    B = Bivariate(0, 1, 0, ">")        # y > 0
    C = Bivariate(1, 1, -4, "<")       # x + y - 4 < 0

    T = A & B & C
    print(T.solve(), T.contains(1, 1))
    print((~(A | B)).equivalent(~A & ~B))                      # De Morgan
    ge = Bivariate(1, 0, 0, ">=")
    print(ge.equivalent(A | Bivariate(1, 0, 0, "=")))
    print((A & Bivariate(1, 0, 0, "<")).is_empty())
    print((A | Bivariate(2, 0, -2, "<=")).is_everything())     # x > 0 or x <= 1
"""
