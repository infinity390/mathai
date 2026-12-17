"""Bivariate linear (in)equality solver using a line arrangement clipped by a circle.

Input is a 3 x n matrix [[a...], [b...], [c...]]; column i is a*x + b*y + c.
"""
from fractions import Fraction


def _angle(dx, dy):
    """Exact stand-in for atan2: increases with the true angle, range [0, 4)."""
    p = dx / (abs(dx) + abs(dy))
    return 1 - p if dy >= 0 else 3 + p


def _sign(v):
    return (v > 0) - (v < 0)


def build_graph(matrix):
    lines = [tuple(Fraction(str(v)) for v in col) for col in zip(*matrix)]
    if not lines:
        raise ValueError("need at least one line")

    # Merge duplicate lines (x+y+1 and 2x+2y+2 are the same line)
    unique = {}                                   # normalised line -> input indices
    for i, (a, b, c) in enumerate(lines):
        if a == 0 and b == 0:
            raise ValueError(f"column {i}: a and b are both zero")
        k = a if a != 0 else b
        unique.setdefault((a / k, b / k, c / k), []).append(i)
    keys = list(unique)

    # 1. Line-line intersections (exact)
    points = {}                                   # (x, y) -> indices of lines through it
    for i, (a1, b1, c1) in enumerate(keys):
        for a2, b2, c2 in keys[i + 1:]:
            det = a1 * b2 - a2 * b1
            if det == 0:
                continue                          # parallel
            p = ((b1 * c2 - b2 * c1) / det, (c1 * a2 - c2 * a1) / det)
            points.setdefault(p, set()).update(unique[(a1, b1, c1)], unique[(a2, b2, c2)])

    # 2. The circle. Every intersection lies inside it and no lines cross outside it,
    #    so the order of the points on it is the same for any larger radius.
    #    That order comes from the line directions, so no square roots are needed.
    far = [x * x + y * y for x, y in points]
    far += [c * c / (a * a + b * b) for a, b, c in keys]
    radius_sq = max(far) + 1

    vertices = [{"xy": p, "on": on, "circle": False} for p, on in points.items()]
    index = {p: n for n, p in enumerate(points)}
    edges = []          # {"u", "v", "type": "line"/"arc", "on"}
    out = []            # per half-edge: (start vertex, direction vector)

    def add_edge(u, v, kind, on, dir_u, dir_v, sample=None):
        edges.append({"u": u, "v": v, "type": kind, "on": on, "sample": sample})
        out.append((u, dir_u))                    # half-edge 2e   : u -> v
        out.append((v, dir_v))                    # half-edge 2e+1 : v -> u

    # 3. Cut each line into edges
    boundary = []                                 # (sort key, vertex id)
    for key in keys:
        a, b, c = key
        on = set(unique[key])
        n2 = a * a + b * b
        foot = (-a * c / n2, -b * c / n2)         # closest point to the origin
        dx, dy = -b, a                            # direction of the line

        def along(n):
            return dx * vertices[n]["xy"][0] + dy * vertices[n]["xy"][1]

        inner = sorted((index[p] for p in points if a * p[0] + b * p[1] + c == 0),
                       key=along)
        ends = []
        for ex, ey in ((-dx, -dy), (dx, dy)):
            ends.append(len(vertices))
            # angle first; parallel lines are then ordered by their sideways offset
            offset = ex * foot[1] - ey * foot[0]
            boundary.append(((_angle(ex, ey), offset), len(vertices)))
            vertices.append({"xy": None, "direction": (ex, ey), "on": on, "circle": True})

        chain = [ends[0]] + inner + [ends[1]]
        for k, (u, v) in enumerate(zip(chain, chain[1:])):
            # an exact point strictly inside this edge
            p, q = vertices[u]["xy"], vertices[v]["xy"]
            if p and q:
                sample = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            elif q:
                sample = (q[0] - dx, q[1] - dy)
            elif p:
                sample = (p[0] + dx, p[1] + dy)
            else:
                sample = foot                     # line with no intersections
            add_edge(u, v, "line", on, (dx, dy), (-dx, -dy), sample)

    # 4. Arcs of the circle, counter-clockwise
    boundary.sort()
    for (_, u), (_, v) in zip(boundary, boundary[1:] + boundary[:1]):
        ux, uy = vertices[u]["direction"]
        vx, vy = vertices[v]["direction"]
        add_edge(u, v, "arc", set(), (-uy, ux), (vy, -vx))

    # 5. Trace faces (cycles): at each vertex take the next edge clockwise from the twin
    around = [[] for _ in vertices]
    for h, (v, d) in enumerate(out):
        around[v].append((_angle(*d), h))
    position = {}
    for lst in around:
        lst.sort()
        for k, (_, h) in enumerate(lst):
            position[h] = k

    # 6. Signs of every input line on vertices and line edges
    def signs(x, y, on):
        return tuple(0 if i in on else _sign(a * x + b * y + c)
                     for i, (a, b, c) in enumerate(lines))

    for v in vertices:
        v["signs"] = None if v["circle"] else signs(*v["xy"], v["on"])
    for e in edges:
        if e["type"] == "line":
            e["signs"] = signs(*e.pop("sample"), e["on"])

    faces, seen = [], set()
    for start in range(len(out)):
        if start in seen:
            continue
        h, cycle = start, []
        while h not in seen:
            seen.add(h)
            cycle.append(h)
            twin = h ^ 1
            head = out[twin][0]
            h = around[head][position[twin] - 1][1]
        # the outer face walks only arcs, backwards: drop it
        if all(h % 2 == 1 and edges[h // 2]["type"] == "arc" for h in cycle):
            continue

        # A face has the signs of any line edge on it, except for that edge's own
        # line, where the sign is that of the side the face is on (the left).
        h = next(h for h in cycle if edges[h // 2]["type"] == "line")
        tx, ty = out[h][1]
        face_signs = tuple(
            s if s else _sign(lines[i][1] * tx - lines[i][0] * ty)
            for i, s in enumerate(edges[h // 2]["signs"]))

        faces.append({
            "vertices": [out[h][0] for h in cycle],
            "edges": [h // 2 for h in cycle],
            "unbounded": any(edges[h // 2]["type"] == "arc" for h in cycle),
            "signs": face_signs,
        })

    return {"radius_sq": radius_sq, "vertices": vertices, "edges": edges, "faces": faces}


_TEST = {">": lambda s: s > 0, "<": lambda s: s < 0, "=": lambda s: s == 0,
         ">=": lambda s: s >= 0, "<=": lambda s: s <= 0, "!=": lambda s: s != 0}


def solve(graph, condition):
    """condition is a list of operators, one per column (meaning AND),
    or a function signs -> bool for any and/or/not combination.
    Returns ids of the vertices, edges and faces in the solution set."""
    if not callable(condition):
        ops = list(condition)
        if ops and len(ops) != len(graph["faces"][0]["signs"]):
            raise ValueError("need one operator per column")
        condition = lambda signs: all(_TEST[o](s) for o, s in zip(ops, signs))
    return {
        "vertices": [i for i, v in enumerate(graph["vertices"])
                     if not v["circle"] and condition(v["signs"])],
        "edges": [i for i, e in enumerate(graph["edges"])
                  if e["type"] == "line" and condition(e["signs"])],
        "faces": [i for i, f in enumerate(graph["faces"]) if condition(f["signs"])],
    }


if __name__ == "__main__":
    # x > 0, y > 0, x + y - 4 < 0
    M = [[1, 0, 1],
         [0, 1, 1],
         [0, 0, -4]]
    g = build_graph(M)
    print("radius^2:", g["radius_sq"])
    print("V, E, F:", len(g["vertices"]), len(g["edges"]), len(g["faces"]))
    for ops in ([">", ">", "<"], [">", ">", "="]):
        sol = solve(g, ops)
        print(ops, sol)
        for i in sol["faces"]:
            f = g["faces"][i]
            print("  cycle:", ["on circle" if g["vertices"][n]["circle"] else tuple(map(str, g["vertices"][n]["xy"]))
                             for n in f["vertices"]],
                  "unbounded" if f["unbounded"] else "bounded")
