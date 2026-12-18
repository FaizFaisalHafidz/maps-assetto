"""Big structures along Kopo (user 2026-12-16 "dibuat senyata mungkin"):
- Whoosh (Jakarta-Bandung HSR) viaduct: OSM bridge ways of the double track, one box girder on single hammerhead piers,
  32 m spans, a span centred on every road it crosses (SV 2026-11 data/streetview/sayati viaduct_*.jpg, s700_ahead)."""
import math
import xml.etree.ElementTree as ET

# deck cross-section (half-width a, z below the deck top): cantilever wings over a trapezoid box (SV viaduct_under_*)
GIRDER = [(6.3, 0.0), (6.3, -0.45), (3.6, -0.95), (2.9, -3.0), (-2.9, -3.0), (-3.6, -0.95), (-6.3, -0.45), (-6.3, 0.0)]
SOFFIT, DEPTH, SPAN = 10.8, 3.0, 32.0                   # soffit over the road (trucks ~3.8 m: about 3x), box depth, span


def osm(paths, O, C):
    nd, ways = {}, []
    for f in paths:
        r = ET.parse(f).getroot()
        for n in r.findall("node"):
            nd[n.get("id")] = ((float(n.get("lon")) - O[1]) * 110574 * C, (float(n.get("lat")) - O[0]) * 110574)
        for w in r.findall("way"):
            ways.append(({"@id": w.get("id"), **{x.get("k"): x.get("v") for x in w.findall("tag")}}, [x.get("ref") for x in w.findall("nd")]))
    return nd, ways


def seg_proj(p, pl):
    """Nearest point on polyline pl to p -> (distance, point)."""
    best = (1e18, pl[0])
    for a, b in zip(pl, pl[1:]):
        L2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 or 1e-9
        t = max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / L2))
        q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        best = min(best, (math.dist(p, q), q))
    return best


def resample(pl, step):
    out, acc = [pl[0]], 0.0
    for a, b in zip(pl, pl[1:]):
        L = math.dist(a, b)
        while acc + L >= step:
            t = (step - acc) / L
            a = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            L, acc = math.dist(a, b), 0.0
            out.append(a)
        acc += L
    return out


def box(g, sl, c, t, l, w, z0, z1, w1=None):
    """Box centred on c, length l along t, width w across (w1: width at the top, for flared caps)."""
    n = (t[1], -t[0])
    w1 = w if w1 is None else w1
    P = lambda s, a, z: (c[0] + t[0] * s + n[0] * a, c[1] + t[1] * s + n[1] * a, z)
    bot = [P(-l / 2, -w / 2, z0), P(l / 2, -w / 2, z0), P(l / 2, w / 2, z0), P(-l / 2, w / 2, z0)]
    top = [P(-l / 2, -w1 / 2, z1), P(l / 2, -w1 / 2, z1), P(l / 2, w1 / 2, z1), P(-l / 2, w1 / 2, z1)]
    g.quad(sl, *top[::-1])
    for k in range(4):
        g.quad(sl, bot[k], bot[(k + 1) % 4], top[(k + 1) % 4], top[k])


def build_viaduct(Geo, nd, ways, roads, xlim=(-700.0, 2000.0)):
    """roads: [(polyline, half width)] the piers keep clear of (route, toll); a span is centred on each crossing.
    -> (Geo, crossings)"""
    g = Geo(["concrete_stained", "concrete_wall_rough", "graffiti_tags", "pole_metal", "metal_dark"])
    tracks = [[nd[r] for r in refs if r in nd] for t, refs in ways
              if t.get("railway") == "rail" and t.get("highspeed") == "yes" and t.get("bridge") == "yes"]
    done, crossings = [], []
    for A in tracks:
        B = min((T for T in tracks if T is not A), key=lambda T: seg_proj(A[len(A) // 2], T)[0])
        if seg_proj(A[len(A) // 2], B)[0] > 10 or any(A is d for d in done):
            continue
        done += [A, B]
        # centreline: between the two tracks, cropped to the map
        cl = [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p in resample(A, 4.0) for q in [seg_proj(p, B)[1]]
              if xlim[0] <= p[0] <= xlim[1]]
        if len(cl) < 3:
            continue
        S = [0.0]
        for a, b in zip(cl, cl[1:]):
            S.append(S[-1] + math.dist(a, b))
        tan = lambda k: ((cl[min(k + 1, len(cl) - 1)][0] - cl[max(k - 1, 0)][0]), (cl[min(k + 1, len(cl) - 1)][1] - cl[max(k - 1, 0)][1]))
        T = []
        for k in range(len(cl)):
            tx, ty = tan(k)
            L = math.hypot(tx, ty) or 1.0
            T.append((tx / L, ty / L))
        top = SOFFIT + DEPTH
        for k in range(len(cl) - 1):                                # girder: section swept along the centreline
            for (a0, z0), (a1, z1) in zip(GIRDER, GIRDER[1:] + GIRDER[:1]):
                P = lambda kk, a, z: (cl[kk][0] + T[kk][1] * a, cl[kk][1] - T[kk][0] * a, top + z)
                g.quad("concrete_stained", P(k, a0, z0), P(k + 1, a0, z0), P(k + 1, a1, z1), P(k, a1, z1),
                       [(S[k] / 4, a0 + z0), (S[k + 1] / 4, a0 + z0), (S[k + 1] / 4, a1 + z1), (S[k] / 4, a1 + z1)])
            for sg in (-1, 1):                                      # parapets with the cable trough lip
                a = sg * 6.3
                P = lambda kk, aa, z: (cl[kk][0] + T[kk][1] * aa, cl[kk][1] - T[kk][0] * aa, z)
                q = [P(k, a, top), P(k + 1, a, top), P(k + 1, a, top + 1.1), P(k, a, top + 1.1)]
                g.quad("concrete_wall_rough", *(q if sg > 0 else [q[1], q[0], q[3], q[2]]))
                g.quad("concrete_wall_rough", *(q[::-1] if sg > 0 else [q[2], q[3], q[0], q[1]]))
        # spans centred on the roads it crosses: pier stations from the first crossing, else from the start
        cx = []
        for pl, half in roads[:1]:                                  # the route: span centred on it
            for k in range(len(cl) - 1):
                if seg_proj(cl[k], pl)[0] < 3.0:
                    cx.append(S[k])
                    break
        crossings += [cl[[i for i in range(len(S)) if S[i] == x][0]] for x in cx]
        s0 = (cx[0] if cx else 0.0) + SPAN / 2
        st = [s0 + SPAN * j for j in range(-int(s0 // SPAN) - 1, int((S[-1] - s0) // SPAN) + 2)]

        def at(s):
            k = max(0, min(len(S) - 2, next((i for i in range(len(S) - 1) if S[i + 1] >= s), len(S) - 2)))
            f = (s - S[k]) / ((S[k + 1] - S[k]) or 1.0)
            return (cl[k][0] + (cl[k + 1][0] - cl[k][0]) * f, cl[k][1] + (cl[k + 1][1] - cl[k][1]) * f), T[k]
        n_p = 0
        for s in st:
            if not 2.0 <= s <= S[-1] - 2.0:
                continue
            for ds in (0.0, 3.0, -3.0, 6.0, -6.0):                  # nudge off a carriageway, else drop the pier
                c, t = at(s + ds)
                if all(seg_proj(c, pl)[0] > half + 3.5 for pl, half in roads):
                    break
            else:
                continue
            box(g, "concrete_stained", c, t, 2.4, 4.2, -0.5, SOFFIT - 2.6)          # column (SV: wider across)
            box(g, "concrete_stained", c, t, 2.4, 4.2, SOFFIT - 2.6, SOFFIT, 7.6)    # hammerhead cap
            box(g, "graffiti_tags", c, t, 2.5, 4.3, 0.3, 2.6)                       # tags at the foot (viaduct_under_left)
            box(g, "concrete_wall_rough", c, t, 5.0, 6.5, -0.2, 0.35)              # footing / low curb around it
            n_p += 1
            if n_p % 2 == 0:                                        # OCS masts both sides, every other pier (~64 m)
                for sg in (-1, 1):
                    m = (c[0] + t[1] * sg * 5.6, c[1] - t[0] * sg * 5.6)
                    box(g, "pole_metal", m, t, 0.35, 0.35, top, top + 8.0)
                    arm = (m[0] - t[1] * sg * 1.6, m[1] + t[0] * sg * 1.6)
                    box(g, "metal_dark", arm, (t[1], -t[0]), 3.4, 0.12, top + 6.6, top + 6.8)
        print("VIADUCT", round(S[-1]), "m piers", n_p, "crossings at s", [round(x) for x in cx])
    return g, crossings
