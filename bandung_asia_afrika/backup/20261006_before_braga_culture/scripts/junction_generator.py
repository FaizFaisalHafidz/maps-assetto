"""
junction_generator.py — Smooth T-junctions between modelled roads (pure Python, no bpy).

For every road end that meets another modelled road ("host") within a few metres:
  1. elevation: the side road is blended to the host surface height (no step at the joint);
  2. trim / extend: the side road starts 0.3 m inside the host carriageway (also closes short gaps
     where the OSM line stops before the host);
  3. corners: a round kerb (fillet radius = corner_radius_m) on both sides: an asphalt fillet patch,
     a corner sidewalk piece and the curved kerb face, so cars turn on a continuous surface;
  4. sidewalk gaps: the host sidewalk stops at the fillet tangent points, the side road sidewalks start
     where the host sidewalk band ends (replaces the OSM-node based gaps for modelled roads).

Frame conventions as in road_generator: left = +90 deg from the drawing direction ("L").
"""

import math

TRIM_INSIDE_M = 0.3
BLEND_M = 30.0
SEARCH_EXTRA_M = 8.0
MIN_APPROACH = 0.6            # >= ~37 deg; shallower ends are merges (surface follow, no kerb corner)            # |cos| between the side road and the host normal (rejects parallel roads)


# ---------------------------------------------------------------------------- small vector helpers
def _sub(a, b): return (a[0] - b[0], a[1] - b[1])
def _add(a, b): return (a[0] + b[0], a[1] + b[1])
def _mul(a, k): return (a[0] * k, a[1] * k)
def _dot(a, b): return a[0] * b[0] + a[1] * b[1]
def _len(a): return math.hypot(a[0], a[1])
def _unit(a):
    L = _len(a) or 1.0
    return (a[0] / L, a[1] / L)
def _left(a): return (-a[1], a[0])


def _cum(pts):
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return s


def _project(pts, s_list, p):
    """(s, foot point (x, y, z), unit tangent, signed lateral (+ = left))."""
    best = None
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        d = _sub(b, a)
        L2 = _dot(d, d)
        if L2 < 1e-12:
            continue
        f = max(0.0, min(1.0, _dot(_sub(p, a), d) / L2))
        q = (a[0] + d[0] * f, a[1] + d[1] * f)
        dist = _len(_sub(p, q))
        if best is None or dist < best[0]:
            t = _unit(d)
            z = a[2] + (b[2] - a[2]) * f
            best = (dist, s_list[i] + f * math.sqrt(L2), (q[0], q[1], z), t, _dot(_sub(p, q), _left(t)))
    _, s, q, t, lat = best
    return s, q, t, lat


def _intersect(p, d, q, e):
    """Point where p + d*a meets q + e*b (2D lines), or None if parallel."""
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-9:
        return None
    a = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + d[0] * a, p[1] + d[1] * a)


def _walk_width(cs, key, s):
    if not cs:
        return 0.0
    for a, b, w, *_ in cs.get(key.replace("_m", "_segments"), []) or []:
        if float(a) <= s <= float(b):
            return float(w)
    return float(cs.get(key) or 0.0)


def _smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)



def _blend_delta(cl, marked, blend_m):
    """marked: {index: target z}. Sets those points, blends the rest towards them over blend_m (along the line)."""
    if not marked:
        return cl
    s = _cum(cl)
    idx = sorted(marked)
    out = []
    for i, p in enumerate(cl):
        if i in marked:
            out.append((p[0], p[1], marked[i]))
            continue
        k = min(idx, key=lambda m: abs(s[m] - s[i]))
        d = abs(s[k] - s[i])
        out.append((p[0], p[1], p[2] + (marked[k] - cl[k][2]) * _smooth(1.0 - d / blend_m)))
    return out


def _parallel_overlaps(rds, log):
    """A narrower road running alongside (overlapping) a wider one follows the wider surface 1 cm lower.
    Returns ({(road, host): marked point count}, {(road, end) anchored this way})."""
    pairs, anchored = {}, set()
    ids = sorted(rds, key=lambda r: -rds[r]["half"])
    for a, rid in enumerate(ids):
        r = rds[rid]
        marked = {}
        for hid in ids[:a]:
            h = rds[hid]
            hs = _cum(h["cl"])
            for i, p in enumerate(r["cl"]):
                q = r["cl"][min(i + 1, len(r["cl"]) - 1)]
                o = r["cl"][max(i - 1, 0)]
                tr = _unit(_sub(q, o))
                sh, foot, th, lat = _project(h["cl"], hs, p)
                if (i not in marked and 0.5 < sh < hs[-1] - 0.5 and abs(lat) < h["half"] + r["half"] - 0.2
                        and abs(_dot(tr, th)) > 0.5):
                    marked[i] = foot[2] - 0.01
                    pairs[(rid, hid)] = pairs.get((rid, hid), 0) + 1
        if marked:
            r["cl"] = _blend_delta(r["cl"], marked, 15.0)
            if 0 in marked:
                anchored.add((rid, "start"))
            if len(r["cl"]) - 1 in marked:
                anchored.add((rid, "end"))
            log(f"    [overlap] {r['name']} ({rid}): {len(marked)} point(s) follow a wider road surface")
    return pairs, anchored


def _end_clusters(rds, used, log, anchored=(), gaps=None, corners=None):
    """Road ends meeting other road ends (continuations, L corners): equal heights. Returns warp records."""
    ends = []
    for rid, d in rds.items():
        for end in ("start", "end"):
            if (rid, end) in used:
                continue
            p = d["cl"][0] if end == "start" else d["cl"][-1]
            ends.append((rid, end, p))
    records, done = [], set()
    for i, (rid, end, p) in enumerate(ends):
        if (rid, end) in done:
            continue
        group = [(rid, end, p)] + [(r2, e2, p2) for r2, e2, p2 in ends[i + 1:]
                                   if r2 != rid and _len(_sub(p2, p)) < 4.5 and (r2, e2) not in done]
        if len(group) < 2:
            continue
        group.sort(key=lambda g: ((g[0], g[1]) not in anchored, -rds[g[0]]["half"], -_cum(rds[g[0]]["cl"])[-1]))
        prim = group[0]
        if (prim[0], prim[1]) in anchored:
            z0 = prim[2][2]
            movers = list(enumerate(group[1:], 1))
        else:                                             # DEM ends disagree: meet in the middle
            z0 = sum(g[2][2] for g in group) / len(group)
            movers = list(enumerate(group))
        for k, (r2, e2, p2) in movers:
            cl = rds[r2]["cl"] if e2 == "start" else rds[r2]["cl"][::-1]
            dz = z0 - 0.003 * k - cl[0][2]
            ss = _cum(cl)
            blend = min(BLEND_M, ss[-1] / 2.2)
            cl = [(q[0], q[1], q[2] + dz * _smooth(1.0 - sv / blend)) for q, sv in zip(cl, ss)]
            rds[r2]["cl"] = cl if e2 == "start" else cl[::-1]
            if k:
                records.append({"side": r2, "end": e2, "host": prim[0], "lift": -0.003 * k})
            log(f"    [ends] {rds[r2]['name']} ({r2}, {e2}) meets {rds[prim[0]]['name']} ({prim[0]}): dz {dz:+.2f} m")
        if gaps is not None and corners is not None:
            _intersection_plate(rds, group, prim, gaps, corners, log)
        done.update((g[0], g[1]) for g in group)
    return records


def _hull(pts):
    pts = sorted(set((round(p[0], 3), round(p[1], 3)) for p in pts))
    if len(pts) < 3:
        return pts
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def _intersection_plate(rds, group, prim, gaps, corners, log):
    """Several road ends at one node (crossroads, Y, L corner): cut every sidewalk back to the edge of the
    crossing and fill the crossing with one asphalt plate (convex hull of the road mouths incl. sidewalks).
    Straight continuations of one street (two ends, opposite directions) keep their sidewalks."""
    info = []
    for rid, end, p in group:
        cl = rds[rid]["cl"] if end == "start" else rds[rid]["cl"][::-1]
        k = 1
        while k < len(cl) - 1 and _len(_sub(cl[k], cl[0])) < 8.0:
            k += 1
        v = _unit(_sub(cl[k], cl[0]))
        cs = rds[rid]["cs"]
        L = _cum(rds[rid]["cl"])[-1]
        s_at = 0.0 if end == "start" else L
        keys = ("L", "R") if end == "start" else ("R", "L")          # (left of v, right of v)
        bands = []
        for key in keys:
            sw = _walk_width(cs, "sidewalk_left_m" if key == "L" else "sidewalk_right_m", s_at)
            bands.append((float(cs["curb_width_m"]) if cs and sw > 0 else 0.0) + sw)
        info.append((rid, end, cl[0], v, rds[rid]["half"], bands, keys, L))
    if len(info) == 2 and _dot(info[0][3], info[1][3]) < -0.85:
        return                                                         # straight continuation
    C = (sum(i[2][0] for i in info) / len(info), sum(i[2][1] for i in info) / len(info))
    pts = []
    for rid, end, E, v, half, bands, keys, L in info:
        reach = max(o[4] + max(o[5]) for o in info if o[0] != rid) + 0.5
        lam = reach - _dot(_sub(E, C), v)
        w = _left(v)
        base = _add(E, _mul(v, lam))
        pts += [_add(base, _mul(w, half + bands[0])), _sub(base, _mul(w, half + bands[1])),
                _add(E, _mul(w, half + bands[0])), _sub(E, _mul(w, half + bands[1]))]
        for key in keys:
            gaps[rid][key].append({"s0": 0.0 if end == "start" else L - lam - 0.05,
                                   "s1": lam + 0.05 if end == "start" else L + 1.0,
                                   "name": "crossing", "status": "intersection plate (junction_generator)"})
    corners.append({"kind": "plate", "poly": _hull(pts), "host": prim[0], "name": f"plate_{prim[0]}",
                    "members": [(i[0], i[1]) for i in info]})
    log(f"    [crossing] {len(info)} road ends at ({C[0]:.0f}, {C[1]:.0f}): asphalt plate, sidewalks cut back")


def warp_offset(rec, rds, P, W=12.0):
    """Vertical offset for a point P (x, y) of the side road of junction record rec, so that its surface
    meets the host surface (host is flat across, side road is flat across: this twists the side road
    near the joint). 0 beyond W metres from the joint."""
    side, host = rds[rec["side"]]["cl"], rds[rec["host"]]["cl"]
    ss = _cum(side)
    W = min(W, ss[-1] / 2.2)
    s, foot, _, _ = _project(side, ss, P)
    lam = s if rec["end"] == "start" else ss[-1] - s
    if lam >= W:
        return 0.0
    zh = _project(host, _cum(host), P)[1][2] + rec.get("lift", -0.004)
    return (zh - foot[2]) * _smooth(1.0 - lam / W)

# ---------------------------------------------------------------------------- analysis
def analyse(rds, corner_radius_m=3.0, log=print):
    """rds: {road_id: {"cl": [(x, y, z)], "half": half width, "cs": cross_section or None, "name": str}}.
    Changes rds[*]["cl"] in place (elevation blend, trim / extend). Returns
    (gaps {road_id: {"L": [{"s0", "s1", "name", "status"}], "R": [...]}}, corners [dict], warp records)."""
    pairs, anchored = _parallel_overlaps(rds, log)
    found = []
    for rid, d in rds.items():
        for end in ("start", "end"):
            cl = d["cl"] if end == "start" else d["cl"][::-1]
            E = cl[0]
            k = 1
            while k < len(cl) - 1 and _len(_sub(cl[k], E)) < 8.0:
                k += 1
            v = _unit(_sub(cl[k], E))                         # from the end into the road (8 m in)
            best = None
            for hid, h in rds.items():
                if hid == rid or pairs.get((rid, hid), 0) >= 3:      # merging carriageway, not a T
                    continue
                s_list = _cum(h["cl"])
                s, q, t, lat = _project(h["cl"], s_list, E)
                if s < 2.0 or s > s_list[-1] - 2.0 or abs(lat) > h["half"] + SEARCH_EXTRA_M:
                    continue
                n_l = _left(t)
                if abs(_dot(v, n_l)) < MIN_APPROACH:
                    continue
                score = abs(lat) - h["half"]
                if best is None or score < best[0]:
                    best = (score, hid, s, q, t, lat)
            if best:
                found.append({"side": rid, "end": end, "host": best[1], "s_h": best[2]})
    # hosts first: widest roads keep their DEM profile, narrower ones are blended to them
    found.sort(key=lambda j: -rds[j["host"]]["half"])
    gaps = {rid: {"L": [], "R": []} for rid in rds}
    corners = []
    cluster_records = _end_clusters(rds, {(j["side"], j["end"]) for j in found}, log, anchored, gaps, corners)
    n_ends = {}
    for j in found:
        n_ends[j["side"]] = n_ends.get(j["side"], 0) + 1
    for j in found:
        side, host = rds[j["side"]], rds[j["host"]]
        h_s = _cum(host["cl"])
        cl = side["cl"] if j["end"] == "start" else side["cl"][::-1]
        E = cl[0]
        s_h, O, t, lat_e = _project(host["cl"], h_s, E)
        n = _left(t)
        k = 1
        while k < len(cl) - 1 and _len(_sub(cl[k], E)) < 4.0:
            k += 1
        sigma = 1.0 if _dot(_sub(cl[k], O), n) > 0 else -1.0
        n = _mul(n, sigma)                                     # host normal towards the side road
        host_key = "L" if sigma > 0 else "R"
        # 1. elevation blend to the host surface
        z_target = O[2]
        s_side = _cum(cl)
        blend = min(BLEND_M, s_side[-1] / (2.2 if n_ends[j["side"]] > 1 else 1.1))
        dz = z_target - cl[0][2]
        cl = [(p[0], p[1], p[2] + dz * _smooth(1.0 - s / blend)) for p, s in zip(cl, s_side)]
        # 2. trim / extend so the road starts TRIM_INSIDE_M inside the host carriageway
        lat_goal = host["half"] - TRIM_INSIDE_M
        lats = [_dot(_sub(p, O), n) for p in cl]
        if lats[0] >= lat_goal:                                # stops short of (or at) the host: extend
            v0 = _unit(_sub(cl[1], cl[0]))
            back = (lats[0] - lat_goal) / max(_dot(v0, n), 0.2)
            P = _sub(cl[0], _mul(v0, back))
            cl = [(P[0], P[1], z_target - 0.004)] + cl
        else:
            i = next((i for i, L in enumerate(lats) if L >= lat_goal), None)
            if i is None:
                continue
            f = (lat_goal - lats[i - 1]) / ((lats[i] - lats[i - 1]) or 1e-9)
            a, b = cl[i - 1], cl[i]
            P = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            cl = [(P[0], P[1], z_target - 0.004)] + cl[i:]
        side["cl"] = cl if j["end"] == "start" else cl[::-1]
        Ecut = cl[0][:2]
        k = 1
        while k < len(cl) - 1 and _len(_sub(cl[k], cl[0])) < 3.0:
            k += 1
        v = _unit(_sub(cl[k], cl[0]))
        w = _left(v)
        L_side = _cum(cl)[-1]
        # 3. corners
        hcs, scs = host["cs"], side["cs"]
        cw_h = float(hcs["curb_width_m"]) if hcs else 0.0
        ch_h = float(hcs["curb_height_m"]) if hcs else 0.0
        sw_h = _walk_width(hcs, "sidewalk_left_m" if host_key == "L" else "sidewalk_right_m", s_h)
        r = float((hcs or {}).get("corner_radius_m", corner_radius_m) or corner_radius_m)
        e_h, e_s = host["half"], side["half"]
        B = _add(O[:2], _mul(n, e_h))
        t_ids = []
        for kk in (1, -1):
            kw = _mul(w, kk)
            if j["end"] == "start":
                s_key = "L" if kk == 1 else "R"
            else:
                s_key = "R" if kk == 1 else "L"
            s_at = 0.0 if j["end"] == "start" else L_side
            cw_s = float(scs["curb_width_m"]) if scs else 0.0
            sw_s = _walk_width(scs, "sidewalk_left_m" if s_key == "L" else "sidewalk_right_m", s_at)
            A = _add(Ecut, _mul(kw, e_s))
            X = _intersect(A, v, B, t)
            if X is None:
                continue
            tw = _dot(t, kw)
            vn = _dot(v, n)
            if abs(tw) < 0.2 or vn < 0.2:
                continue
            C = _add(X, _add(_mul(t, r / tw), _mul(v, r / vn)))
            T1 = _sub(C, _mul(n, r))
            T2 = _sub(C, _mul(kw, r))
            a1 = math.atan2(T1[1] - C[1], T1[0] - C[0])
            a2 = math.atan2(T2[1] - C[1], T2[0] - C[0])
            da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
            steps = max(3, int(abs(da) / math.radians(7.5)))
            arc = [(C[0] + r * math.cos(a1 + da * i / steps), C[1] + r * math.sin(a1 + da * i / steps))
                   for i in range(steps + 1)]
            corner = {"name": f"{j['side']}_{j['end']}_{kk:+d}", "z": O[2], "curb_h": ch_h,
                      "host": j["host"], "side": j["side"], "end": j["end"], "B": B, "n": n, "r": r,
                      "asphalt": [X] + arc, "arc": arc}
            if sw_h > 0:
                band = cw_h + sw_h
                T1b = _add(T1, _mul(n, band))
                Bb = _add(B, _mul(n, band))
                Ab = _add(A, _mul(kw, cw_s + sw_s)) if sw_s > 0 else A
                Xb = _intersect(Ab, v, Bb, t)
                P2 = _intersect(A, v, Bb, t)
                lam = lambda P: _dot(_sub(P, Ecut), v)
                s_k = max(lam(Xb), lam(P2), lam(T2)) + 0.02
                Qb = _add(_add(Ecut, _mul(v, s_k)), _mul(kw, e_s + (cw_s + sw_s if sw_s > 0 else 0.0)))
                Qc = _add(_add(Ecut, _mul(v, s_k)), _mul(kw, e_s))
                poly = [T1, T1b, Xb, Qb, Qc, T2] + arc[::-1][1:-1]
                clean = []
                for p in poly:
                    if not clean or _len(_sub(p, clean[-1])) > 0.01:
                        clean.append(p)
                if _len(_sub(clean[0], clean[-1])) < 0.01:
                    clean.pop()
                corner.update(walk=clean, outer=[T1b, Xb, Qb], kerb=[Qc, T2] + arc[::-1][1:])
                side_gap = (0.0, s_k) if j["end"] == "start" else (L_side - s_k, L_side + 1.0)
                gaps[j["side"]][s_key].append({"s0": side_gap[0], "s1": side_gap[1], "name": rds[j["host"]]["name"],
                                               "status": "junction corner (junction_generator)"})
            corners.append(corner)
            t_ids.append(_project(host["cl"], h_s, T1)[0])
        if sw_h > 0 and len(t_ids) == 2:
            gaps[j["host"]][host_key].append({"s0": min(t_ids), "s1": max(t_ids), "name": side["name"],
                                              "status": "junction mouth (junction_generator)"})
        log(f"    [junction] {side['name']} ({j['side']}, {j['end']}) -> {host['name']}: dz {dz:+.2f} m, "
            f"host side {host_key}, corners {len(t_ids)}")
    records = [{"side": j["side"], "end": j["end"], "host": j["host"]} for j in found]
    records += cluster_records
    for rid in gaps:
        for key in ("L", "R"):
            g = sorted(gaps[rid][key], key=lambda x: x["s0"])
            merged = []
            for x in g:
                if merged and x["s0"] <= merged[-1]["s1"]:
                    merged[-1]["s1"] = max(merged[-1]["s1"], x["s1"])
                else:
                    merged.append(dict(x))
            gaps[rid][key] = merged
    return gaps, corners, records


# ---------------------------------------------------------------------------- geometry
def _triangulate(poly):
    """Ear clipping for a simple polygon; returns index triangles (CCW)."""
    pts = list(poly)
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    idx = list(range(len(pts)))
    if area < 0:
        idx.reverse()

    def inside(p, a, b, c):
        d1 = (p[0] - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (p[1] - b[1])
        d2 = (p[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (p[1] - c[1])
        d3 = (p[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (p[1] - a[1])
        return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))

    tris, guard = [], 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for i in range(len(idx)):
            a, b, c = idx[i - 1], idx[i], idx[(i + 1) % len(idx)]
            pa, pb, pc = pts[a], pts[b], pts[c]
            cross = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0])
            if cross <= 1e-12:
                continue
            if any(inside(pts[o], pa, pb, pc) for o in idx if o not in (a, b, c)):
                continue
            tris.append((a, b, c))
            idx.pop(i)
            break
        else:
            break
    if len(idx) == 3:
        tris.append(tuple(idx))
    return tris


def _flat(poly, zf, verts, faces, uvs, dz=0.0):
    base = len(verts)
    for x, y in poly:
        verts.append((x, y, zf((x, y)) + dz))
        uvs.append((x, y))
    faces += [(base + a, base + b, base + c) for a, b, c in _triangulate(poly)]


def _wall(line, zf, dz0, dz1, verts, faces, uvs, flip=False):
    u = 0.0
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        L = math.hypot(bx - ax, by - ay)
        za, zb = zf((ax, ay)), zf((bx, by))
        i = len(verts)
        verts += [(ax, ay, za + dz0), (bx, by, zb + dz0), (bx, by, zb + dz1), (ax, ay, za + dz1)]
        uvs += [(u, za + dz0), (u + L, zb + dz0), (u + L, zb + dz1), (u, za + dz1)]
        faces.append((i, i + 1, i + 2, i + 3) if not flip else (i + 3, i + 2, i + 1, i))
        u += L


def _z_on(cl, p):
    return _project(cl, _cum(cl), p)[1][2]


def corner_geometry(corners, rds):
    """Merged geometry dicts: asphalt fillets, corner sidewalks (with skirts), curved kerb faces.
    Heights follow both roads: host surface height at the host kerb line, blending to the side road
    surface height one fillet radius away from it, so the joints have no steps."""
    road = {"verts": [], "faces": [], "uvs": []}
    walk = {"verts": [], "faces": [], "uvs": []}
    kerb = {"verts": [], "faces": [], "uvs": []}
    for c in corners:
        if c.get("kind") == "plate":                    # crossing plate: 6 mm under the meeting road surfaces
            def zp(P, c=c):
                num = den = 0.0
                inside = []
                for rid, end in c["members"]:
                    cl = rds[rid]["cl"]
                    _, foot, _, lat = _project(cl, _cum(cl), P)
                    z = foot[2]
                    if rid != c["host"]:
                        z += warp_offset({"side": rid, "end": end, "host": c["host"], "lift": -0.003}, rds, P)
                    if abs(lat) <= rds[rid]["half"] + 0.3:       # inside a road: never above it
                        inside.append(z)
                    w = 1.0 / (max(0.0, abs(lat) - rds[rid]["half"]) ** 2 + 0.05)
                    num += w * z
                    den += w
                return (min(inside) if inside else num / den) - 0.006
            _flat(c["poly"], zp, road["verts"], road["faces"], road["uvs"])
            continue
        hcl, scl = rds[c["host"]]["cl"], rds[c["side"]]["cl"]
        B, n, r = c["B"], c["n"], c["r"]

        rec = {"side": c["side"], "end": c["end"], "host": c["host"]}

        def zf(P, hcl=hcl, scl=scl, B=B, n=n, r=r, rec=rec):
            f = max(0.0, min(1.0, _dot(_sub(P, B), n) / r))
            zh = _z_on(hcl, P)
            if f <= 0:
                return zh
            zs = _z_on(scl, P) + warp_offset(rec, rds, P)
            return zh + (zs - zh) * _smooth(f)

        _flat(c["asphalt"], zf, road["verts"], road["faces"], road["uvs"])
        if "walk" in c:
            h = c["curb_h"]
            _flat(c["walk"], zf, walk["verts"], walk["faces"], walk["uvs"], dz=h)
            _wall(c["outer"], zf, h - 0.6, h, walk["verts"], walk["faces"], walk["uvs"])
            _wall(c["outer"], zf, h - 0.6, h, walk["verts"], walk["faces"], walk["uvs"], flip=True)
            # kerb face: walk the kerb line so the face looks towards the road (fillet side)
            line = c["kerb"]
            mid = c["asphalt"][0]
            (ax, ay), (bx, by) = line[len(line) // 2 - 1], line[len(line) // 2]
            nx, ny = -(by - ay), bx - ax                       # left of the walking direction
            flip = (mid[0] - ax) * nx + (mid[1] - ay) * ny > 0
            _wall(line, zf, -0.05, h, kerb["verts"], kerb["faces"], kerb["uvs"], flip=flip)
    return road, walk, kerb
