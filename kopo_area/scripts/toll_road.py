"""Tol Padaleunyi from Simpang Susun Kopo to GTO Moh. Toha (user 2026-12-16: "untuk toll dibuat jalan sampai ke gto moh
toha, untuk nanti siapa tau kita akan membuat lebih panjang"). OSM motorway / motorway_link ways (data/osm/kopo.osm +
mohtoha.osm) as network roads (road_net), so merges and gores come out of the overlay:
- heights: OSM bridge ways at H_BR (Kopo Sayati under the twin decks, SV s760_back / toll_bridge_back; trumpet ramps over
  the mainline), every other node GRADE down from the nearest bridge along the network (embankments), else ground;
- bridge ways in a second (upper) network so they never merge with the road below; seams at the deck ends stay open;
- grass median / embankment verges, W-beam guardrail on every outer paved edge, deck slab + parapets + abutments.
ponytail: profile from bridges only (no DEM / survey); a long-way extension (Padalarang / Cileunyi) = raise X_MIN / X_MAX."""
import heapq
import math

from road_net import Net, resample, normals

H_BR, GRADE, DECK = 7.0, 0.04, 1.8                         # deck top over a road below, ramp grade, deck depth
X_MIN, X_MAX = -1300.0, 3310.0                             # west of the Kopo trumpet .. just past the GTO Moh Toha booths
LANE = 3.6
KEEP_AKSES = {"46141320", "255737210", "46141363", "46141329"}   # Jl. Akses Tol Kopo pieces west of the modelled route
CUT = {"46141320": ((-279.0, 139.0), "head"), "255737210": ((-262.0, 130.0), "tail")}   # meet the route / entry link
BOOTHS = [(3193.0, -146.0), (3267.0, -103.0)]              # Gerbang Tol Moh Toha (OSM toll_booth): entry, exit carriageway


def select(nd, ways):
    """Toll ways inside the crop -> [(id, tags, [node ids])]"""
    out = []
    for t, refs in ways:
        if t.get("highway") not in ("motorway", "motorway_link"):
            continue
        wid = t.get("@id")
        if t.get("name") == "Jalan Akses Tol Kopo" and wid not in KEEP_AKSES:
            continue                                                # east of the trumpet: build_kopo's route + entry link
        refs = [r for r in refs if r in nd and X_MIN <= nd[r][0] <= X_MAX]
        if wid in CUT:
            p, keep = CUT[wid]
            k = min(range(len(refs)), key=lambda i: math.dist(nd[refs[i]], p))
            refs = refs[:k + 1] if keep == "head" else refs[k:]
        if len(refs) >= 2 and not any(w == wid for w, _, _ in out):
            out.append((wid, t, refs))
    return out


def heights(nd, sel):
    """Network distance of every node to the nearest bridge node (bridge nodes 0)."""
    adj = {}
    for wid, t, refs in sel:
        for a, b in zip(refs, refs[1:]):
            L = math.dist(nd[a], nd[b])
            adj.setdefault(a, []).append((b, L))
            adj.setdefault(b, []).append((a, L))
    dist, pq = {}, [(0.0, r) for wid, t, refs in sel if t.get("bridge") == "yes" for r in refs]
    heapq.heapify(pq)
    while pq:
        d, u = heapq.heappop(pq)
        if u in dist:
            continue
        dist[u] = d
        for v, L in adj.get(u, ()):
            if v not in dist:
                heapq.heappush(pq, (d + L, v))
    return {u: dist.get(u, 1e9) for u in adj}, adj


def section(t):
    """(left edge, right edge) offsets from the OSM line, right of travel positive (Indonesia drives on the left)."""
    w = int((t.get("lanes") or "1").split(";")[0]) * LANE
    if t.get("highway") == "motorway":
        return -(w / 2 + 3.0), w / 2 + 0.8                      # outer shoulder left, median shoulder right
    if t.get("oneway") == "no":
        return -(w / 2 + 1.0), w / 2 + 1.0
    return -(w / 2 + 2.0), w / 2 + 1.0


class Toll:
    def __init__(self, nd, ways, net, Geo, plaza_halves):
        self.Geo, self.up = Geo, Net()
        sel = select(nd, ways)
        dn, adj = heights(nd, sel)
        self.roads, self.grid, self.seams, self.prof = [], {}, [], {}
        for j, (wid, t, refs) in enumerate(sel):
            rid = 1000 + j
            pl = [nd[r] for r in refs]
            cum = [0.0]
            for a, b in zip(pl, pl[1:]):
                cum.append(cum[-1] + math.dist(a, b))
            pts = resample(pl, 2.0)
            nv = normals(pts)
            zs, acc, k = [], 0.0, 0                                 # z from the network distance of each sample
            for i, p in enumerate(pts):
                acc += math.dist(pts[i - 1], p) if i else 0.0
                while k < len(cum) - 2 and cum[k + 1] < acc:
                    k += 1
                d = 0.0 if t.get("bridge") == "yes" else min(dn[refs[k]] + max(0.0, acc - cum[k]),
                                                             dn[refs[k + 1]] + max(0.0, cum[k + 1] - acc))
                zs.append(max(0.0, H_BR - GRADE * d))
            lo, hi = section(t)
            L_, R_ = [lo] * len(pts), [hi] * len(pts)
            gate = booth = None
            for bi, (b, plaza_half) in enumerate(zip(BOOTHS, plaza_halves)):                                        # GTO plaza: widen to the booth span, 25 m flat + 35 m taper
                kb = min(range(len(pts)), key=lambda i: math.dist(pts[i], b))
                if math.dist(pts[kb], b) < 4.0:
                    gate, booth = kb, bi
                    for i in range(len(pts)):
                        r = abs(i - kb) * 2.0
                        f = 1.0 if r <= 25 else max(0.0, 1.0 - (r - 25) / 35.0)
                        L_[i] = min(L_[i], lo + (-plaza_half - lo) * f)
                        R_[i] = max(R_[i], hi + (plaza_half - hi) * f)
            bridge = t.get("bridge") == "yes"
            tgt = self.up if bridge else net
            ver = 0.0 if bridge else max(3.0, 1.7 * max(zs) + 1.0)  # embankment slope ~30 deg
            P = lambda i, o: (pts[i][0] + nv[i][0] * o, pts[i][1] + nv[i][1] * o)
            for i in range(len(pts) - 1):
                cls = "concrete" if booth == 0 and abs(i - gate) * 2.0 < 110.0 else "asphalt"   # entry plaza: rigid (SV in_back)
                tgt.quad(cls, rid, P(i, L_[i]), P(i + 1, L_[i + 1]), P(i + 1, R_[i + 1]), P(i, R_[i]))
                if ver:
                    tgt.quad("verge", rid, P(i, L_[i] - ver), P(i + 1, L_[i + 1] - ver), P(i + 1, L_[i + 1]), P(i, L_[i]))
                    tgt.quad("verge", rid, P(i, R_[i]), P(i + 1, R_[i + 1]), P(i + 1, R_[i + 1] + ver), P(i, R_[i] + ver))
            for i, p in enumerate(pts):
                self.grid.setdefault((int(p[0] // 10), int(p[1] // 10)), []).append((i, rid))
            self.prof[rid] = (pts, zs)
            if bridge:
                for i, j_ in ((0, 1), (len(pts) - 1, len(pts) - 2)):
                    tv = ((pts[j_][0] - pts[i][0]), (pts[j_][1] - pts[i][1]))
                    Lt = math.hypot(*tv) or 1.0
                    self.seams.append((pts[i], (tv[0] / Lt, tv[1] / Lt), nv[i], L_[i], R_[i]))
            self.roads.append({"id": wid, "t": t, "pts": pts, "nv": nv, "zs": zs, "L": L_, "R": R_, "rid": rid,
                               "bridge": bridge, "gate": gate, "booth": booth, "ends": (refs[0], refs[-1])})
        self.mouths = []                                            # dead ends (crop: every way at e leaves the same way)
        for r in self.roads:
            for e, i, j_ in ((r["ends"][0], 0, 2), (r["ends"][1], len(r["pts"]) - 1, len(r["pts"]) - 3)):
                if r["id"] in CUT:
                    continue
                out = [(nd[v][0] - nd[e][0], nd[v][1] - nd[e][1]) for v, _ in adj.get(e, ())]
                out = [(dx / (math.hypot(dx, dy) or 1), dy / (math.hypot(dx, dy) or 1)) for dx, dy in out]
                if any(u[0] * w[0] + u[1] * w[1] < 0.5 for u in out for w in out):
                    continue                                        # the road goes on through e: not a dead end
                p = r["pts"]
                d = (p[j_][0] - p[i][0], p[j_][1] - p[i][1])
                L = math.hypot(*d) or 1.0
                self.mouths.append({"c": (p[i][0] + d[0] / L * 2, p[i][1] + d[1] / L * 2), "dir": (d[0] / L, d[1] / L),
                                    "w": r["R"][i] - r["L"][i], "name": "toll end " + r["id"], "z": r["zs"][i]})
        print("TOLL ways", len(sel), "bridges", sum(r["bridge"] for r in self.roads), "max z", round(max(max(r["zs"]) for r in self.roads), 1),
              "ends closed", len(self.mouths))

    def zf(self, rid, p):
        """Height of toll road rid at p: projected onto its nearest centreline segment, linear (ring search, 10 m grid)."""
        return self._proj(rid, p)[0] if rid >= 1000 else 0.0

    def zv(self, rid, p):
        """Verge (embankment) height at p: road height falling 1:1.7 from the carriageway edge, ground at the toe."""
        if rid < 1000:
            return 0.0
        z, o, j = self._proj(rid, p)
        r = self.roads[rid - 1000]
        edge = r["R"][j] if o > 0 else -r["L"][j]
        return max(0.0, z - max(0.0, abs(o) - edge) / 1.7)

    def _proj(self, rid, p):
        """-> (road height, signed lateral offset right of travel, segment index) at p."""
        pts, zs = self.prof[rid]
        gx, gy = int(p[0] // 10), int(p[1] // 10)
        for r_ in range(4):
            best = None
            for dx in range(-r_, r_ + 1):
                for dy in range(-r_, r_ + 1):
                    for i, rr in self.grid.get((gx + dx, gy + dy), ()):
                        if rr != rid:
                            continue
                        for j in (i - 1, i):
                            if 0 <= j < len(pts) - 1:
                                a, b = pts[j], pts[j + 1]
                                L2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 or 1e-9
                                t = max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / L2))
                                q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                                d = math.dist(p, q)
                                if best is None or d < best[0]:
                                    o = ((p[0] - q[0]) * (b[1] - a[1]) - (p[1] - q[1]) * (b[0] - a[0])) / math.sqrt(L2)
                                    best = (d, zs[j] + (zs[j + 1] - zs[j]) * t, o, j)
            if best:
                return best[1:]
        return 0.0, 0.0, 0

    def seam(self, A, B):
        """Edge lies on a deck end line (ground road meets bridge deck): keep it open."""
        m = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
        L = math.dist(A, B) or 1.0
        for p, t, n, lo, hi in self.seams:
            d = (m[0] - p[0], m[1] - p[1])
            if (abs(d[0] * t[0] + d[1] * t[1]) < 1.0 and lo - 1.0 <= d[0] * n[0] + d[1] * n[1] <= hi + 1.0
                    and abs((B[0] - A[0]) * t[0] + (B[1] - A[1]) * t[1]) / L < 0.5):
                return True
        return False

    def marks(self, surf, surf_up):
        """Edge lines + lane dashes (3 m paint / 5 m gap), clipped to each road's own carriageway."""
        g, rid_f = self.Geo(["road_paint_white"]), []
        for r in self.roads:
            pts, nv, zs = r["pts"], r["nv"], r["zs"]
            lo, hi = section(r["t"])
            n_l = int((r["t"].get("lanes") or "1").split(";")[0])
            two_way = r["t"].get("oneway") == "no"
            mw = r["t"].get("highway") == "motorway"
            sh_l, sh_r = (3.0, 0.8) if mw else ((1.0, 1.0) if two_way else (2.0, 1.0))
            P = lambda i, o, z: (pts[i][0] + nv[i][0] * o, pts[i][1] + nv[i][1] * o, z)
            for i in range(len(pts) - 1):
                if r["gate"] is not None and abs(i - r["gate"]) * 2.0 < 70.0:
                    continue                                        # plaza: no lane lines (booth lanes fan out)
                lines = [(lo + sh_l, 0.15), (hi - sh_r, 0.15)]
                for k in range(1, n_l):
                    o = lo + sh_l + k * LANE
                    if two_way and k == n_l // 2:
                        lines += [(o - 0.15, 0.12), (o + 0.15, 0.12)]   # double solid centre line
                    elif (i * 2.0) % 8.0 < 3.0:
                        lines.append((o, 0.12))
                z0, z1 = zs[i] + 0.012, zs[i + 1] + 0.012
                for o, w in lines:
                    g.quad("road_paint_white", P(i, o - w / 2, z0), P(i, o + w / 2, z0), P(i + 1, o + w / 2, z1), P(i + 1, o - w / 2, z1))
                    rid_f.append((r["rid"], r["bridge"]))
        keep = [k for k, f in enumerate(g.f)
                if rid_f[k][0] in (surf_up if rid_f[k][1] else surf).owners(
                    (sum(g.v[i][0] for i in f) / 4, sum(g.v[i][1] for i in f) / 4))]
        g.f, g.mi = [g.f[k] for k in keep], [g.mi[k] for k in keep]
        return g

    def extras(self, surf, route_pl):
        """W-beam guardrails on outer toll edges, deck slab / fascias / parapets, abutments (mural under Kopo Sayati)."""
        from structures import seg_proj
        g = self.Geo(["steel_painted_grey", "concrete_stained", "mural_bandoeng", "concrete_wall_rough"])
        for A, B, za, zb, rid in surf.edges:                        # decks have parapets instead
            if rid < 1000 or math.dist(A, B) < 0.05:
                continue
            g.quad("steel_painted_grey", (*A, za + 0.45), (*B, zb + 0.45), (*B, zb + 0.8), (*A, za + 0.8))
            g.quad("steel_painted_grey", (*B, zb + 0.45), (*A, za + 0.45), (*A, za + 0.8), (*B, zb + 0.8))
        for r in self.roads:
            if not r["bridge"]:
                continue
            pts, nv, zs, L_, R_ = r["pts"], r["nv"], r["zs"], r["L"], r["R"]
            P = lambda i, o, z: (pts[i][0] + nv[i][0] * o, pts[i][1] + nv[i][1] * o, z)
            for i in range(len(pts) - 1):
                g.quad("concrete_stained", P(i + 1, L_[i + 1] - 0.3, zs[i + 1] - DECK), P(i, L_[i] - 0.3, zs[i] - DECK),
                       P(i, R_[i] + 0.3, zs[i] - DECK), P(i + 1, R_[i + 1] + 0.3, zs[i + 1] - DECK))
                for o_, sg in ((L_, -1), (R_, 1)):                  # parapet: outer fascia, inner face, top
                    a0, a1 = o_[i] + sg * 0.3, o_[i + 1] + sg * 0.3
                    for q in ([P(i, a0, zs[i] - DECK), P(i + 1, a1, zs[i + 1] - DECK), P(i + 1, a1, zs[i + 1] + 1.0), P(i, a0, zs[i] + 1.0)],
                              [P(i + 1, o_[i + 1], zs[i + 1]), P(i, o_[i], zs[i]), P(i, o_[i], zs[i] + 1.0), P(i + 1, o_[i + 1], zs[i + 1] + 1.0)]):
                        g.quad("concrete_stained", *(q if sg < 0 else [q[1], q[0], q[3], q[2]]))
                    top = [P(i, o_[i], zs[i] + 1.0), P(i + 1, o_[i + 1], zs[i + 1] + 1.0), P(i + 1, a1, zs[i + 1] + 1.0), P(i, a0, zs[i] + 1.0)]
                    g.quad("concrete_stained", *(top if sg > 0 else top[::-1]))
            for i in (0, len(pts) - 1):                             # abutment wall under each deck end, both faces
                sl = "mural_bandoeng" if seg_proj(pts[i], route_pl)[0] < 40.0 else "concrete_wall_rough"
                a, b = P(i, L_[i] - 3.0, 0.0), P(i, R_[i] + 3.0, 0.0)
                z = zs[i] - DECK
                g.quad(sl, (*a[:2], -0.3), (*b[:2], -0.3), (*b[:2], z), (*a[:2], z))
                g.quad(sl, (*b[:2], -0.3), (*a[:2], -0.3), (*a[:2], z), (*b[:2], z))
            for i in range(15, len(pts) - 15, 15):                  # long decks: pier pairs every 30 m, off the roads below
                if seg_proj(pts[i], route_pl)[0] < 15.0 or surf.owners(pts[i]):
                    continue
                for o in ((L_[i] + R_[i]) / 2 - 3.5, (L_[i] + R_[i]) / 2 + 3.5):
                    q0 = P(i, o, 0.0)
                    sq = ((-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6))
                    for a, b in zip(sq, sq[1:] + sq[:1]):
                        g.quad("concrete_stained", (q0[0] + a[0], q0[1] + a[1], -0.3), (q0[0] + b[0], q0[1] + b[1], -0.3),
                               (q0[0] + b[0], q0[1] + b[1], zs[i] - DECK), (q0[0] + a[0], q0[1] + a[1], zs[i] - DECK))
        return g

    def gates(self):
        """GTO Moh Toha booth lines: (booth index, centre, travel direction)."""
        out = []
        for r in self.roads:
            k = r["gate"]
            if k is None:
                continue
            pts, nv = r["pts"], r["nv"]
            a, c = pts[max(0, k - 2)], pts[min(len(pts) - 1, k + 2)]
            L = math.dist(a, c) or 1.0
            o = (r["L"][k] + r["R"][k]) / 2
            out.append((r["booth"], (pts[k][0] + nv[k][0] * o, pts[k][1] + nv[k][1] * o), ((c[0] - a[0]) / L, (c[1] - a[1]) / L)))
        return sorted(out)
