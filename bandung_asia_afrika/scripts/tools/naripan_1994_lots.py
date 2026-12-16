"""1994 detail pass, stages 1 + 2: Jl. Naripan both sides, x 360..630 (Street View May 2024, sv_1994 / sv_1994e).

Writes braga_row.json group NARIPAN_1994 and data/buildings/landmarks/naripan_1994_moved.json (OSM boxes replaced).
Sides checked on the 0 / 180 deg thumbnails (yaw = compass heading). Sizes ESTIMATED from the panos.
Walk back lines probed on output/phase5_test.blend (ROAD / SIDEWALK top) 2026-10-10.

    D:\\Blender\\5.2\\python\\bin\\python.exe scripts/tools/naripan_1994_lots.py
"""
import collections
import json
import math
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OD = collections.OrderedDict
SRC = "Street View 2024-05 Naripan survey (1994 detail pass, 2026-10-10); sizes ESTIMATED"
XS = [365, 380, 400, 420, 440, 460, 480, 500, 560, 580, 600, 625]
NB = [102.9, 100.0, 96.2, 92.3, 88.2, 84.2, 80.1, 76.1, 64.3, 60.6, 56.9, 52.3]     # north walk back edge y
SB = [88.9, 86.0, 82.1, 78.2, 74.1, 70.1, 66.0, 62.0, 50.3, 46.6, 42.9, 38.3]      # south walk back edge y
ZS = [2.17, 2.19, 2.05, 1.86, 1.64, 1.37, 1.08, 0.76, -0.05, -0.21, -0.32, -0.45]  # walk top z


def interp(ys, x):
    if x <= XS[0]:
        return ys[0] + (ys[1] - ys[0]) * (x - XS[0]) / (XS[1] - XS[0])
    for a, b, ya, yb in zip(XS, XS[1:], ys, ys[1:]):
        if a <= x <= b:
            return ya + (yb - ya) * (x - a) / (b - a)
    return ys[-1] + (ys[-1] - ys[-2]) * (x - XS[-1]) / (XS[-1] - XS[-2])


lots = []


def lot(name, side, x_west, x_east, extra, setback=0.0):
    """Fac lot on the walk back line; front faces the street. North: A = east end (u runs west); south: A = west end."""
    line = NB if side == "N" else SB
    W, E = (x_west, interp(line, x_west)), (x_east, interp(line, x_east))
    A, B = (E, W) if side == "N" else (W, E)
    L = math.dist(A, B)
    u = ((B[0] - A[0]) / L, (B[1] - A[1]) / L)
    N = (-u[1], u[0])                                                   # Fac: U = (N.y, -N.x) = u
    assert (N[1] < 0) == (side == "N"), name                            # front must face the street
    A = (A[0] - N[0] * setback, A[1] - N[1] * setback)
    gz = max(interp(ZS, x_west), interp(ZS, x_east)) + 0.02
    d = OD([("name", name), ("A", [round(A[0], 2), round(A[1], 2)]), ("N", [round(N[0], 4), round(N[1], 4)]),
            ("length", round(L, 2)), ("gz", round(gz, 2)), ("lit_pct", 45), ("source", SRC), ("uplights", True),
            ("weathering", True), ("group", "NARIPAN_1994"), ("side", side), ("x", [x_west, x_east])])
    d.update(extra)
    d["extras"] = d["style"] in ("shoprow", "fenced_villa", "lattice_block", "parking_deck")
    d["weathering"] = d["style"] == "shoprow" and not setback                          # grime runs on the footprint box: only true walls there
    lots.append(d)


GL = lambda f="metal_dark": {"w": 1, "kind": "glass", "frame": f, "interior": "cafe_interior_dark", "shelves": False}
SH = lambda: {"w": 1, "kind": "shutter", "slot": "shutter_grey", "rust": 0.3}       # clean: braga_grey has baked tags
WIN = lambda n: {"kind": "windows", "n": n, "frame": "metal_dark"}
shop = lambda units, **k: OD([("style", "shoprow"), ("depth", 14.0), ("units", units)] + list(k.items()))
villa = lambda gates, h=4.4, sb=5.0, fence="white", **k: OD([("style", "fenced_villa"), ("depth", 16.0), ("fence", fence),
                                                             ("gates", gates), ("setback", sb), ("height", h),
                                                             ("house_depth", 11.0), ("roof_rise", 2.8)] + list(k.items()))
mart = lambda brand: {"w": 1, "kind": "mart", "brand": brand, "door": "right", "frame": "metal_box_grey", "back": 11.0,
                      "lintel": 0.4, "awning": {"kind": "slab", "depth": 1.4, "slot": "sign_blue" if brand == "indomaret" else "sign_red"}}

# ------------------------------------------------------------------------------------------- north side (heading 0)
lot("NRP_CORNER_A_SIDE", "N", 367.0, 378.5, shop([SH(), GL("paint_green_aged"), {"w": 1, "kind": "glass", "frame": "paint_green_aged",
    "interior": "window_lit_warm", "shelves": False}], height=14.0, floors=4,
    wall="plaster_stained_white", depth=13.0, upper=dict(WIN(4), glass="window_glass"), stripes=[["concrete_stained", 3.85, 4.25]],
    letters=[{"text": "WARTEG", "u": 8.0, "z": 2.75, "size": 0.42, "slot": "sign_red", "out": 0.12}]))   # Naripan face of the NE corner block; the rounded corner is NARIPAN_FRONT_CORNER_ARC (build_braga_crossing)
lot("NRP_BIOTEST_FENCE", "N", 379.0, 421.0, OD([("style", "gate_fence"), ("depth", 0.5), ("gates", [[9.0, 15.0], [27.0, 33.0]])]))
lot("NRP_BIOTEST", "N", 379.0, 421.0, shop([GL(), GL(), GL(), GL(), GL()], height=8.6, floors=2, wall="plaster_white_aged", depth=24.0,
    upper=dict(WIN(10), u0=1.0, u1=1.0), front_pad=12.0, pad_slot="sidewalk_andesite",
    letters=[{"text": "Biotest", "u": 14.0, "z": 6.1, "size": 1.05, "slot": "sign_red", "out": 0.08}]), setback=12.0)
lot("NRP_FRIGIA_AC", "N", 422.0, 441.0, shop([SH(), GL(), GL(), GL()], height=7.8, floors=2, wall="plaster_stained_white",
    upper=WIN(6), stripes=[["sign_blue", 3.3, 3.5], ["sign_red", 3.5, 3.6]],
    letters=[{"text": "PT. FRIGIA AC", "u": 15.5, "z": 2.75, "size": 0.38, "slot": "sign_blue", "out": 0.1}]))
lot("NRP_KOPI_KLEPON", "N", 442.0, 462.0, villa([[4.0, 2.4], [15.0, 2.4]], h=4.6, sb=6.0, house_u=[2.0, 18.0], roof_rise=3.4,
    trees=[[3.0, "shade_round"]],
    letters=[{"text": "KOPI KLEPON", "u": 10.0, "z": 3.3, "size": 0.45, "slot": "cafe_logo_gold", "out": 0.1}]))
lot("NRP_CARPARK", "N", 443.0, 463.0, OD([("style", "parking_deck"), ("depth", 22.0), ("floors", 6), ("floor_h", 3.0)]),
    setback=18.0)                                                   # grey 6-storey car park behind Kopi Klepon (inventory #8)
lot("NRP_N49", "N", 466.0, 481.0, shop([GL(), SH()], height=14.0, floors=4, wall="plaster_dark_grey", upper=dict(WIN(4), u0=0.6, u1=0.6),
    letters=[{"text": "N49", "u": 5.0, "z": 10.5, "size": 1.2, "slot": "plaster_white_aged", "out": 0.1}]))
lot("NRP_HOUSE_GREY_GATE", "N", 482.0, 494.0, villa([[6.0, 2.4]], house_u=[1.0, 11.0]))
lot("NRP_KIOSK_WORKSHOP", "N", 495.0, 508.0, OD([("style", "warung_row"), ("depth", 4.0), ("eave", 2.4), ("ridge", 3.0),
    ("banners", []), ("trees", [[4.0, "shade_spreading"]])]))
lot("NRP_BARBER_STB", "N", 509.0, 531.0, villa([[7.0, 2.4], [14.0, 2.4]], h=4.2, sb=4.0, house_u=[1.0, 21.0]))
# x 532..548: Jl. Saad north arm
lot("NRP_WARUNG_BASECAMP", "N", 549.0, 566.0, OD([("style", "warung_row"), ("depth", 4.0), ("eave", 2.4), ("ridge", 3.0),
    ("banners", []), ("trees", [[3.0, "shade_spreading"], [12.0, "shade_round"]])]))
# x 568..582: 1994 Coffee (build_braga_crossing.py, cafe_1994.json)
lot("NRP_HOUSE_SLAT", "N", 583.0, 597.0, villa([[6.0, 2.4]], house_u=[1.0, 13.0], sb=4.0))
# Alfamart: same build as the Braga Alfamart (street_rows.json, user 2026-10-10: "beda kyk yang dibraga, gaada logo"):
# red / yellow fascia, real logo box sign, louvres above, logo pylon at the lot edge, flag banner, galon + boxes on the terrace
lot("NRP_ALFAMART", "N", 597.0, 610.0, shop([
    {"w": 1, "kind": "mart", "brand": "alfamart", "door": "left", "frame": "metal_box_grey", "back": 11.0, "terrace": [[0.6, "boxes"]]},
    {"w": 1, "kind": "mart", "brand": "alfamart", "door": "right", "frame": "metal_box_grey", "back": 11.0, "terrace": [[1.2, "galon"]]}],
    height=8.4, floors=2, gf=3.4, wall="plaster_stained_white", pier=0.6, upper={"kind": "none"}, depth=14.0,
    louvers=[[0.2, 12.8, 5.15, 6.6, "metal_dark"]], fascia_segments=[[0.3, 12.7, 4.25, 5.1, "sign_red", "paint_yellow"]],
    signs=[{"u": 6.5, "z": 4.72, "w": 2.5, "h": 0.8, "mat": "logo_alfamart", "box": "plaster_white_aged", "out": 0.45}],
    props=[{"type": "pylon", "u": 0.6, "d": 7.0, "w": 3.0, "h": 1.5, "z": 5.4, "mat": "logo_alfamart", "round": True},
           {"type": "flag_banner", "u": 12.4, "d": 1.2, "slot": "sign_red"}],
    pipe=True, front_pad=8.0, pad_slot="sidewalk_andesite"), setback=8.0)
lot("NRP_KALAM_HIDUP", "N", 610.0, 628.0, shop([GL(), GL("window_frame_white"), SH()], height=6.2, floors=1, wall="plaster_stained_white",
    stripes=[["sign_blue", 4.6, 4.9], ["sign_red", 5.6, 5.9]],
    letters=[{"text": "Kalam Hidup", "u": 10.0, "z": 4.95, "size": 0.55, "slot": "sign_red", "out": 0.1},
             {"text": "KH", "u": 16.0, "z": 5.2, "size": 0.8, "slot": "sign_red", "out": 0.1}]))

# ------------------------------------------------------------------------------------------- south side (heading 180)
lot("SRT_IDP", "S", 362.0, 377.0, shop([GL(), GL(), SH()], height=14.0, floors=4, wall="plaster_stained_white", upper=WIN(5),
    letters=[{"text": "idp IELTS", "u": 7.5, "z": 4.3, "size": 0.7, "slot": "sign_red", "out": 0.12}]))
lot("SRT_ACC", "S", 378.0, 407.0, shop([GL(), GL(), GL(), GL()], height=11.0, floors=3, wall="plaster_white_aged", depth=20.0,
    upper=WIN(9), front_pad=10.0, pad_slot="sidewalk_andesite",
    letters=[{"text": "ACC", "u": 9.0, "z": 4.2, "size": 0.6, "slot": "sign_blue", "out": 0.1}]), setback=10.0)
lot("SRT_WARUNG_W", "S", 408.0, 431.0, OD([("style", "warung_row"), ("depth", 4.0), ("eave", 2.4), ("ridge", 3.0),
    ("banners", []), ("trees", [[3.0, "shade_spreading"], [11.0, "shade_round"], [19.0, "shade_spreading"]])]))
lot("SRT_BARA", "S", 432.0, 454.0, OD([("style", "a_frame_resto"), ("depth", 20.0), ("height", 9.0), ("setback", 7.0),
    ("letters", [{"text": "BARA", "u": 11.0, "z": 6.4, "size": 1.0, "slot": "sign_red", "out": 0.12}])]))
lot("SRT_HOUSE_RED", "S", 455.0, 468.0, villa([[8.0, 2.4]], house_u=[1.0, 12.0], sb=4.0))
lot("SRT_DIETGO", "S", 469.0, 486.0, shop([GL("sign_green"), GL("sign_green"), GL()], height=13.2, floors=4, wall="plaster_stained_white",
    upper=dict(WIN(4), cols=2), stripes=[["sign_green", 3.4, 4.0]],
    letters=[{"text": "dietGO", "u": 6.0, "z": 3.45, "size": 0.45, "slot": "plaster_white_aged", "out": 0.16}]))
lot("SRT_LATTICE", "S", 487.0, 503.0, OD([("style", "lattice_block"), ("depth", 14.0), ("height", 8.0)]))
lot("SRT_HOUSE_GRAFFITI", "S", 504.0, 520.0, villa([[5.0, 2.4], [11.0, 2.4]], h=4.0, sb=4.0, house_u=[1.0, 15.0]))
# x 521..541: Jl. Saad south arm
# Indomaret (ground floor of Citra Griya): Braga Indomaret build (braga_row BS_E_INDOMARET) + logo pylon, galon, ATM
lot("SRT_INDOMARET_CITRA", "S", 542.0, 556.0, shop([
    {"w": 1, "kind": "mart", "brand": "indomaret", "door": "right", "frame": "metal_box_grey", "back": 12.0, "lintel": 0.4,
     "awning": {"kind": "slab", "depth": 1.4, "slot": "sign_blue"}, "terrace": [[1.0, "galon"], [9.0, "boxes"]]}],
    height=14.0, floors=4, wall="plaster_stained_white", upper=WIN(4),
    stripes=[["sign_red", 5.1, 5.6], ["sign_blue", 5.6, 6.1], ["sign_board_yellow", 6.1, 6.5]],
    signs=[{"u": 7.0, "z": 4.35, "w": 2.6, "h": 0.91, "mat": "logo_indomaret", "box": "plaster_white_aged", "out": 0.25}],
    props=[{"type": "pylon", "u": 13.0, "d": 4.6, "w": 2.6, "h": 1.3, "z": 5.0, "mat": "logo_indomaret", "round": False}],
    letters=[{"text": "CITRA GRIYA", "u": 7.0, "z": 9.0, "size": 0.5, "slot": "paint_teal", "out": 0.1}],
    pipe=True, front_pad=5.0, pad_slot="sidewalk_andesite"), setback=5.0)
lot("SRT_GLASS_DARK", "S", 557.0, 566.0, shop([SH(), SH()], height=11.0, floors=3, wall="plaster_dark_grey", upper=WIN(3)))
lot("SRT_DUNIA", "S", 567.0, 582.0, shop([SH(), SH(), GL()], height=10.5, floors=3, wall="plaster_stained_white", upper=WIN(5),
    letters=[{"text": "DUNIA", "u": 7.5, "z": 3.6, "size": 0.55, "slot": "metal_dark", "out": 0.1}]))
lot("SRT_CLASSIC", "S", 583.0, 600.0, shop([GL(), GL("window_frame_dark_wood"), GL()], height=8.0, floors=2, wall="plaster_stained_white",
    upper=WIN(5), letters=[{"text": "Classic", "u": 8.5, "z": 3.4, "size": 0.6, "slot": "plaster_white_aged", "out": 0.1}],
    front_pad=4.0, pad_slot="sidewalk_andesite"), setback=4.0)
lot("SRT_MONEY_CHANGER", "S", 601.0, 612.0, shop([GL(), SH()], height=7.0, floors=2, wall="plaster_dark_grey", upper=WIN(3),
    letters=[{"text": "MONEY CHANGER", "u": 5.5, "z": 3.3, "size": 0.32, "slot": "plaster_white_aged", "out": 0.1}]))
lot("SRT_HOUSES_E", "S", 613.0, 628.0, villa([[7.0, 2.4]], house_u=[1.0, 14.0]))

if __name__ == "__main__":
    p = os.path.join(ROOT, "data", "braga_crossing", "braga_row.json")
    D = json.load(open(p, encoding="utf-8"), object_pairs_hook=OD)
    D["buildings"] = [b for b in D["buildings"] if b.get("group") != "NARIPAN_1994"] + lots
    json.dump(D, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(len(lots), "lots")
