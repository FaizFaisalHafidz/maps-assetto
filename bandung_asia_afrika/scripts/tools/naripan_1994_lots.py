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
XS = [365, 380, 400, 420, 440, 460, 480, 500, 560, 580, 600, 625, 648, 712, 802, 892, 936]
NB = [102.9, 100.0, 96.2, 92.3, 88.2, 84.2, 80.1, 76.1, 64.3, 60.6, 56.9, 52.3, 48.4, 36.2, 18.9, 1.6, -7.1]     # north walk back edge y
SB = [88.9, 86.0, 82.1, 78.2, 74.1, 70.1, 66.0, 62.0, 50.3, 46.6, 42.9, 38.3, 34.4, 22.8, 5.5, -11.8, -20.6]      # south walk back edge y
ZS = [2.17, 2.19, 2.05, 1.86, 1.64, 1.37, 1.08, 0.76, -0.05, -0.21, -0.32, -0.45, -0.58, -1.11, -2.02, -3.48, -3.85]  # walk top z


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


def lot2(name, side, W, E, extra):
    """Hero lot (naripan_1994_styles, 2026-12-17): d = 0 on the measured facade / property line W..E (world, west and
    east end). walk_d = distance out to the back of the public walk at u = 0 / u = L."""
    line = NB if side == "N" else SB
    A, B = (E, W) if side == "N" else (W, E)
    L = math.dist(A, B)
    u = ((B[0] - A[0]) / L, (B[1] - A[1]) / L)
    N = (-u[1], u[0])
    assert (N[1] < 0) == (side == "N"), name
    wd = [round(((q[0] - q[0]) * N[0] + (interp(line, q[0]) - q[1]) * N[1]), 2) for q in (A, B)]
    gz = max(interp(ZS, W[0]), interp(ZS, E[0])) + 0.02
    d = OD([("name", name), ("A", [round(A[0], 2), round(A[1], 2)]), ("N", [round(N[0], 4), round(N[1], 4)]),
            ("length", round(L, 2)), ("gz", round(gz, 2)), ("lit_pct", 55), ("source", SRC2), ("uplights", True),
            ("weathering", False), ("group", "NARIPAN_1994"), ("side", side), ("x", [W[0], E[0]]), ("walk_d", wd),
            ("depth", 14.0), ("extras", False)])
    d.update(extra)
    lots.append(d)


SRC2 = "Street View 2024/2026 sv_1994e, hero pass 2026-12-17 (pano positions +2.5 m north); sizes ESTIMATED"
NBy = lambda x, off=0.0: [x, round(interp(NB, x) + off, 2)]
SBy = lambda x, off=0.0: [x, round(interp(SB, x) - off, 2)]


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
lot("NRP_CARPARK", "N", 443.0, 463.0, OD([("style", "parking_deck"), ("depth", 22.0), ("floors", 6), ("floor_h", 3.0)]),
    setback=18.0)                                                   # grey 6-storey car park behind Kopi Klepon (inventory #8)
lot("NRP_HOUSE_GREY_GATE", "N", 482.0, 494.0, villa([[6.0, 2.4]], house_u=[1.0, 11.0]))
# x 532..548: Jl. Saad north arm
lot("NRP_WARUNG_BASECAMP", "N", 549.0, 566.0, OD([("style", "warung_row"), ("depth", 4.0), ("eave", 2.4), ("ridge", 3.0),
    ("banners", []), ("trees", [[3.0, "shade_spreading"], [12.0, "shade_round"]])]))
# x 568..582: 1994 Coffee (build_braga_crossing.py, cafe_1994.json)
# Alfamart: same build as the Braga Alfamart (street_rows.json, user 2026-10-10: "beda kyk yang dibraga, gaada logo"):
# red / yellow fascia, real logo box sign, louvres above, logo pylon at the lot edge, flag banner, galon + boxes on the terrace

# ------------------------------------------------------------------------------------------- south side (heading 180)
lot("SRT_IDP", "S", 362.0, 377.0, shop([GL(), GL(), SH()], height=14.0, floors=4, wall="plaster_stained_white", upper=WIN(5),
    letters=[{"text": "idp IELTS", "u": 7.5, "z": 4.3, "size": 0.7, "slot": "sign_red", "out": 0.12}]))
lot("SRT_ACC", "S", 378.0, 407.0, shop([GL(), GL(), GL(), GL()], height=11.0, floors=3, wall="plaster_white_aged", depth=20.0,
    upper=WIN(9), front_pad=10.0, pad_slot="sidewalk_andesite",
    letters=[{"text": "ACC", "u": 9.0, "z": 4.2, "size": 0.6, "slot": "sign_blue", "out": 0.1}]), setback=10.0)
lot("SRT_WARUNG_W", "S", 408.0, 431.0, OD([("style", "warung_row"), ("depth", 4.0), ("eave", 2.4), ("ridge", 3.0),
    ("banners", [OD([("u", 7.0), ("z", 1.85), ("w", 3.0), ("h", 0.94), ("mat", "n94g_lontong_kari")])]),
    ("trees", [[3.0, "shade_spreading"], [11.0, "shade_round"], [19.0, "shade_spreading"]])]))
lot("SRT_BARA", "S", 432.0, 454.0, OD([("style", "a_frame_resto"), ("depth", 20.0), ("height", 9.0), ("setback", 7.0),
    ("letters", [{"text": "BARA", "u": 11.0, "z": 6.4, "size": 1.0, "slot": "sign_red", "out": 0.12}])]))
lot("SRT_HOUSE_RED", "S", 455.0, 468.0, villa([[8.0, 2.4]], house_u=[1.0, 12.0], sb=4.0))
lot("SRT_LATTICE", "S", 487.0, 503.0, OD([("style", "lattice_block"), ("depth", 14.0), ("height", 8.0)]))
# x 521..541: Jl. Saad south arm
# Indomaret (ground floor of Citra Griya): Braga Indomaret build (braga_row BS_E_INDOMARET) + logo pylon, galon, ATM

# ------------------------------------------------------------------------------- hero pass 2026-12-17 (x 549..646)
H = lambda st, **k: OD([("style", st)] + list(k.items()))
lot2("NRP_RAISED_HOUSE", "N", NBy(549.0, 4.3), NBy(566.0, 4.3), H("n94_raised_house", raise_=1.9, house_setback=6.0))
lot2("NRP_GABLE_HOUSE", "N", [582.0, 60.4], [593.0, 58.4], H("n94_gable_house", gate=[2.0, 6.2], house_u=[0.8, 8.8],
                                                              house_setback=6.0, carport_w=2.1))
lot2("NRP_GREY_SHED", "N", NBy(592.6), NBy(598.0), H("n94_grey_shed", house_setback=10.0))
lot2("NRP_ALFAMART", "N", NBy(598.0), NBy(607.0), H("n94_alfamart", house_setback=15.0, pylon_u=2.6, pylon_d=1.0))
lot2("NRP_KALAM_HIDUP", "N", [607.0, 62.8], [628.0, 58.6], H("n94_kalam_hidup", west_w=7.0, setback_w=9.6, setback_e=6.5))
lot2("NRP_HOUSE69", "N", [628.0, 58.6], [646.0, 55.0], H("n94_house69", house_setback=6.0))
lot2("SRT_CITRA_GRIYA", "S", [539.5, 41.5], [554.5, 38.7], H("s94_citra_griya", indo_u=[1.0, 9.4]))
lot2("SRT_GLASS_DARK", "S", [554.5, 39.35], [564.5, 37.45], H("s94_glass_dark"))
lot2("SRT_DUNIA", "S", [564.5, 38.2], [577.0, 35.8], H("s94_dunia", banner_u=0.8))
lot2("SRT_GREY_SHUTTER", "S", [577.0, 35.8], [581.0, 35.0], H("s94_grey_shutter"))
lot2("SRT_CLASSIC", "S", [581.0, 34.1], [592.0, 32.0], H("s94_classic"))
lot2("SRT_MONEY_CHANGER", "S", [592.0, 32.0], [600.0, 30.5], H("s94_money_changer"))
lot2("SRT_HOUSES_E", "S", [601.0, 31.0], [616.0, 28.2], H("s94_houses_e", house_setback=4.0, garden=False))
lot2("SRT_GARDEN_CITY", "S", [624.0, 29.6], [646.0, 25.5], H("s94_houses_e", house_setback=5.0))

lot2("NRP_BIOTEST", "N", NBy(379.0), NBy(421.0), H("n94_biotest", house_setback=16.0))
lot2("NRP_FRIGIA_AC", "N", NBy(422.0), NBy(441.0), H("n94_frigia", west_w=8.0, house_setback=4.5))
lot2("NRP_KOPI_KLEPON", "N", NBy(442.0), NBy(462.0), H("n94_kopi_klepon", house_setback=7.0))
lot2("NRP_N49", "N", NBy(466.0), NBy(481.0), H("n94_n49", house_setback=6.0, gold_u=[3.0, 9.6]))
lot2("NRP_KIOSK_WORKSHOP", "N", NBy(495.0), NBy(508.0), H("n94_workshop", house_setback=6.5))
lot2("NRP_BARBER_STB", "N", NBy(509.0), NBy(531.0), H("n94_barber_stb", house_setback=4.0, barber_w=10.0))
lot2("SRT_DIETGO", "S", SBy(469.0), SBy(486.0), H("s94_dietgo", house_setback=5.0))
lot2("SRT_HOUSE_GRAFFITI", "S", SBy(504.0), SBy(520.0), H("s94_graffiti_house", house_setback=4.0))

# ------------------------------------------- east extension to Jl. Embong + view toward Jl. Sunda (user 2026-12-17)
# Street View Oct 2026 (data/references/sv_1994f); walk back lines x 648..936 probed on output/phase5_test.blend.
# Hero lots up to the Embong junction (x ~700, barrier); beyond it simpler Braga-pipeline lots so the view down to the
# Sunda / Veteran crossing (x ~968) is not empty.
lot2("NRP_RENTAL", "N", NBy(646.0), NBy(652.5), H("n94_rental_garage"))
lot2("NRP_GREY_VILLA", "N", NBy(652.5), NBy(667.0), H("n94_grey_villa", house_setback=4.5))
lot2("NRP_BROWN_HOUSE", "N", NBy(667.0), NBy(683.0), H("n94_brown_house", house_setback=5.0))
lot2("NRP_PALM_HOUSE", "N", NBy(683.0), NBy(697.3), H("n94_palm_house", house_setback=6.0))
# x 697.5..705.5: one-way lane north
lot2("NRP_CORNER_BLOCK", "N", NBy(705.8), NBy(722.0), H("n94_corner_block"))
lot2("SRT_JNE", "S", SBy(646.5, 3.5), SBy(664.0, 3.5), H("s94_jne", jne_w=8.5))
lot2("SRT_SHOPS_E", "S", SBy(664.0, 4.5), SBy(680.0, 4.5), H("s94_shops_e"))
lot2("SRT_MADAME", "S", SBy(680.0, 5.0), SBy(692.8, 5.0), H("s94_madame", tower_r=2.4))
# x 693..701: Jl. Embong
lot2("SRT_GREEN_WALL", "S", SBy(701.5), SBy(738.0), H("s94_green_wall", side_d=14.0))
LT = lambda t, u, z, size, slot, out=0.12: {"text": t, "u": u, "z": z, "size": size, "slot": slot, "out": out}
lot("NRP_CCB", "N", 722.5, 741.0, shop([GL(), GL(), GL()], height=11.0, floors=3, wall="plaster_white_aged", upper=WIN(6),
    letters=[LT("CCB", 9.0, 4.3, 0.7, "sign_blue")]))
lot("NRP_MURNI_TEGUH", "N", 742.0, 800.0, shop([GL(), GL(), GL(), GL(), GL(), GL()], height=20.0, floors=6, depth=30.0,
    wall="plaster_white_aged", upper=dict(WIN(16), glass="window_glass"),
    letters=[LT("MURNI TEGUH", 30.0, 4.4, 1.0, "sign_blue"), LT("IGD", 44.0, 4.4, 0.9, "sign_red")]), setback=9.0)
lot("NRP_CHURCH_SD", "N", 801.0, 824.0, OD([("style", "a_frame_resto"), ("depth", 18.0), ("height", 10.0), ("setback", 6.0)]))
lot("NRP_BRI", "N", 826.0, 846.0, shop([GL(), GL(), GL()], height=10.0, floors=3, wall="plaster_white_aged", upper=dict(WIN(6), glass="window_glass"),
    letters=[LT("BRI", 10.0, 4.2, 0.8, "sign_blue")]), setback=6.0)
lot("NRP_HOUSE_850", "N", 847.0, 867.0, villa([[5.0, 2.6]], house_u=[1.0, 18.0]))
lot("NRP_SHOPS_870", "N", 868.0, 889.0, shop([SH(), GL(), SH(), GL()], height=10.0, floors=3, wall="plaster_stained_white", upper=WIN(6)))
lot("NRP_TABURAI", "N", 890.0, 904.0, shop([GL(), GL()], height=5.0, floors=1, wall="plaster_white_aged",
    letters=[LT("WARUNG TABURAI", 7.0, 3.6, 0.5, "sign_red")]))
lot("NRP_NOBU", "N", 905.0, 922.0, shop([GL(), GL(), GL()], height=11.0, floors=3, wall="plaster_white_aged", upper=dict(WIN(5), glass="window_glass"),
    letters=[LT("NOBU NATIONAL BANK", 8.5, 4.2, 0.55, "sign_red")]))
lot("NRP_OLD_HOUSES_E", "N", 923.0, 943.0, villa([[4.0, 2.4]], house_u=[1.0, 19.0]))
lot("NRP_LOTEK_CORNER", "N", 944.0, 962.0, shop([GL(), SH(), SH(), GL()], height=7.5, floors=2, wall="plaster_white_aged", upper=WIN(5)))
lot("SRT_SUZUKI", "S", 740.0, 760.0, shop([GL(), GL(), GL()], height=8.0, floors=2, wall="plaster_white_aged",
    letters=[LT("SUZUKI", 10.0, 4.4, 0.7, "sign_blue")]), setback=6.0)
lot("SRT_MAYBANK", "S", 761.0, 782.0, shop([GL(), GL(), SH()], height=9.0, floors=2, wall="plaster_white_aged",
    letters=[LT("Maybank Finance", 7.0, 3.7, 0.55, "lettering_dark")], stripes=[["paint_yellow", 3.4, 4.3]]), setback=7.0)
lot("SRT_SHOP_RED_E", "S", 783.0, 807.0, shop([SH(), SH(), GL(), SH()], height=11.0, floors=3, wall="plaster_white_aged", upper=WIN(7)))
lot("SRT_INA_COOKIES", "S", 808.0, 830.0, shop([GL(), SH()], height=5.5, floors=1, wall="plaster_cream_aged",
    letters=[LT("ina COOKIES", 11.0, 3.7, 0.55, "sign_red")]), setback=5.0)
lot("SRT_WIJAYA", "S", 831.0, 852.0, shop([GL(), GL(), GL()], height=10.0, floors=2, wall="plaster_grey",
    letters=[LT("WIJAYA MANDIRI MOTOR", 10.5, 6.5, 0.6, "sign_red")]), setback=6.0)
lot("SRT_OLD_856", "S", 853.0, 872.0, villa([[3.0, 2.4]], house_u=[1.0, 18.0]))
lot("SRT_ROW_875", "S", 873.0, 904.0, shop([SH(), GL(), SH(), GL(), SH(), GL()], height=13.0, floors=4, wall="plaster_white_aged", upper=WIN(10)))
lot("SRT_LAROSA", "S", 905.0, 925.0, shop([SH(), SH(), SH()], height=13.0, floors=4, wall="plaster_stained_white", upper=WIN(6),
    letters=[LT("LAROSA", 6.0, 7.0, 0.7, "sign_red")]))
lot("SRT_KINGLAND", "S", 926.0, 944.0, shop([SH(), GL(), SH()], height=11.0, floors=3, wall="concrete_stained", upper=WIN(5)))

if __name__ == "__main__":
    p = os.path.join(ROOT, "data", "braga_crossing", "braga_row.json")
    D = json.load(open(p, encoding="utf-8"), object_pairs_hook=OD)
    D["buildings"] = [b for b in D["buildings"] if b.get("group") != "NARIPAN_1994"] + lots
    json.dump(D, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(len(lots), "lots")
