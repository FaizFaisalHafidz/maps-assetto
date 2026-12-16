"""
make_suni_signs.py: layout sign textures for the Suniaraja / Perintis round (2026-10-07, user photos 47-63): road direction
sign, street name plates, Kedaton banner, 'meet at braga' banner tower, KAI name board, PINTU sign. Own lettering only
(the photos are layout references, never pixels). Each sign = rects / texts / polygons in pixel coordinates (y down).

    D:\\Blender\\blender.exe -b --factory-startup --python scripts/tools/make_suni_signs.py [-- name ...]
Writes assets/textures/<name>_albedo.png (+ flat _normal / _roughness copied from bs_indomaret).
"""
import os
import shutil
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "assets", "textures")
F_BOLD = "C:/Windows/Fonts/arialbd.ttf"
F_BLACK = "C:/Windows/Fonts/ariblk.ttf"
F_SCRIPT = "C:/Windows/Fonts/segoesc.ttf"
F_SERIF = "C:/Windows/Fonts/georgiab.ttf"
W_, G_ = (255, 255, 255), (0, 110, 70)


def name_plate(txt):
    return {"size": (1024, 224), "items": [("rect", 0, 0, 1024, 224, G_), ("rect", 10, 10, 1014, 214, W_), ("rect", 18, 18, 1006, 206, G_),
                                           ("text", txt, 512, 112, 110, W_, F_BOLD)]}


def arrow(x0, y0, x1, y1, w=26, head=60):
    """Arrow polygon from (x0, y0) to (x1, y1) (straight), shaft width w, head length / half width head."""
    import math
    L = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux
    bx, by = x1 - ux * head, y1 - uy * head
    return ("poly", [(x0 + nx * w / 2, y0 + ny * w / 2), (bx + nx * w / 2, by + ny * w / 2), (bx + nx * head * 0.75, by + ny * head * 0.75),
                     (x1, y1), (bx - nx * head * 0.75, by - ny * head * 0.75), (bx - nx * w / 2, by - ny * w / 2),
                     (x0 - nx * w / 2, y0 - ny * w / 2)], W_)


def tower():
    """'meet at braga' banner tower (user photo 48): 4 x 4 panel grid, own lettering."""
    it = [("rect", 0, 0, 1024, 1024, (40, 40, 42))]
    cell = 256
    cells = {(0, 0): ((58, 58, 60), [("Cerita Braga", 0.42, 0.16, (230, 220, 200), F_SCRIPT), ("BRAGA . BANDUNG", 0.72, 0.07, (230, 230, 230), F_BOLD)]),
             (0, 1): ((150, 40, 60), [("lovehotel", 0.45, 0.2, (240, 200, 210), F_SERIF), ("braga bandung", 0.72, 0.08, (240, 200, 210), F_BOLD)]),
             (0, 2): ((150, 40, 60), []),
             (1, 0): ((215, 110, 60), [("meet at", 0.34, 0.17, W_, F_SCRIPT), ("braga", 0.64, 0.27, W_, F_SCRIPT)]),
             (1, 1): ((225, 190, 60), [("COFFEE", 0.5, 0.12, (150, 60, 40), F_BOLD)]),
             (1, 2): ((40, 150, 70), [("meet at", 0.34, 0.17, W_, F_SCRIPT), ("braga", 0.64, 0.27, W_, F_SCRIPT)]),
             (1, 3): ((200, 190, 170), [("XXI", 0.52, 0.28, (190, 150, 60), F_SERIF)]),
             (2, 0): ((50, 50, 52), [("meet at", 0.34, 0.17, W_, F_SCRIPT), ("braga", 0.64, 0.27, W_, F_SCRIPT)]),
             (2, 1): ((25, 25, 28), [("dosit", 0.45, 0.2, W_, F_BLACK), ("KARAOKE", 0.7, 0.08, (220, 60, 60), F_BOLD)]),
             (2, 2): ((215, 80, 90), [("meet at", 0.34, 0.17, W_, F_SCRIPT), ("braga", 0.64, 0.27, W_, F_SCRIPT)]),
             (2, 3): ((205, 190, 165), [("meet at", 0.34, 0.17, (60, 50, 40), F_SCRIPT), ("braga", 0.64, 0.27, (60, 50, 40), F_SCRIPT)]),
             (3, 0): ((60, 140, 160), [("WELLNESS", 0.4, 0.12, W_, F_BLACK), ("FIRST", 0.58, 0.12, (250, 220, 60), F_BLACK),
                                       ("FITNESS CLUB", 0.76, 0.07, W_, F_BOLD)]),
             (3, 1): ((22, 22, 24), [("Steak", 0.4, 0.15, (220, 190, 90), F_SCRIPT), ("STEAK HOUSE", 0.66, 0.07, (220, 190, 90), F_BOLD)]),
             (3, 2): ((22, 22, 24), [("Janji Jiwa", 0.38, 0.13, W_, F_SCRIPT), ("JIWA", 0.65, 0.18, W_, F_BOLD)])}
    for (r, c), (bg, texts) in cells.items():
        x0, y0 = c * cell, r * cell
        it.append(("rect", x0 + 6, y0 + 6, x0 + cell - 6, y0 + cell - 6, bg))
        if (r, c) == (3, 1):
            it.append(("ring", x0 + cell / 2, y0 + cell * 0.5, cell * 0.38, (220, 190, 90)))
        for txt, fy, fs, rgb, font in texts:
            cx = x0 + cell / 2 if (r, c) != (0, 1) else x0 + cell                      # lovehotel spans two panels
            it.append(("text", txt, cx, y0 + cell * fy, cell * fs, rgb, font))
    it.sort(key=lambda e: e[0] == "text")                                       # all panels first, then lettering
    return {"size": (1024, 1024), "items": it}


SIGNS = {
    "rs_dir_viaduk": {"size": (1024, 768), "items": [
        ("rect", 0, 0, 1024, 768, W_), ("rect", 10, 10, 1014, 758, G_), ("rect", 22, 22, 1002, 746, W_), ("rect", 30, 30, 994, 738, G_),
        ("text", "GD. PAKUAN", 220, 90, 70, W_, F_BOLD), ("text", "STASIUN KA", 220, 165, 70, W_, F_BOLD), ("text", "BANDARA", 220, 240, 70, W_, F_BOLD),
        ("text", "BALAI KOTA", 800, 120, 70, W_, F_BOLD), ("text", "DAGO", 800, 195, 70, W_, F_BOLD),
        ("text", "PASAR BARU", 230, 640, 70, W_, F_BOLD), ("text", "TEGALLEGA", 230, 712, 70, W_, F_BOLD),
        ("rect", 430, 315, 462, 575, W_), ("rect", 560, 240, 592, 575, W_), ("rect", 430, 545, 592, 575, W_),
        arrow(446, 330, 110, 330), arrow(576, 255, 910, 255), arrow(446, 560, 110, 560),
        ("rect", 300, 425, 820, 450, (20, 20, 20))] + [("rect", 310 + k * 40, 405, 322 + k * 40, 470, (20, 20, 20)) for k in range(13)]
        + [("rect", 466, 440, 486, 480, (220, 30, 30))]},
    "rs_name_suniaraja": name_plate("JL. SUNIARAJA"),
    "rs_name_braga": name_plate("JL. BRAGA"),
    "rs_name_perintis": name_plate("JL. PERINTIS KEMERDEKAAN"),
    "rs_name_kebonjukut": name_plate("JL. KEBON JUKUT"),
    "kedaton_banner": {"size": (2048, 256), "items": [
        ("rect", 0, 0, 2048, 256, (226, 214, 180)), ("text", "BUSINESS HOTEL WITH", 320, 95, 54, (70, 50, 30), F_BLACK),
        ("text", "AFFORDABLE PRICES", 320, 170, 54, (70, 50, 30), F_BLACK),
        ("disc", 700, 128, 80, (90, 140, 170)), ("disc", 1250, 128, 80, (140, 110, 90)), ("disc", 1830, 128, 100, (170, 150, 130))]
        + [("rect", x - 150, y - 34, x + 150, y + 34, (75, 55, 40)) for x, y in ((960, 80), (960, 180), (1520, 70), (1520, 140), (1520, 210))]
        + [("text", t, x, y, 34, W_, F_BOLD) for t, x, y in (("GYM FITNESS CENTER", 960, 80), ("SWIMMING POOL", 960, 180),
                                                               ("MEETING PACKAGES", 1520, 70), ("BIRTHDAY PACKAGES", 1520, 140),
                                                               ("WEDDING PACKAGES", 1520, 210))]},
    "meet_braga_tower": tower(),
    "kai_name_board": {"size": (2048, 192), "items": [("rect", 0, 0, 2048, 192, (245, 245, 240)),
                                                      ("text", "PT KERETA API INDONESIA (PERSERO)", 1024, 96, 110, (60, 60, 70), F_BOLD)]},
    "pintu_masuk": {"size": (384, 512), "items": [("rect", 0, 0, 384, 512, W_), ("rect", 14, 14, 370, 498, (20, 80, 170)),
                                                  ("rect", 26, 26, 358, 486, W_), ("text", "PINTU", 192, 110, 90, (20, 80, 170), F_BLACK),
                                                  ("disc", 192, 320, 120, (20, 80, 170)), arrow(270, 320, 110, 320, 34, 70)]},
    # Braga detail round 1 (user photos: user_circlek_antara_corner_*, user_tiramisusu_*), own lettering
    "antara_sign": {"size": (1024, 256), "items": [
        ("rect", 0, 0, 1024, 256, (236, 236, 230)), ("poly", [(120, 150), (200, 60), (232, 60), (180, 120), (260, 120), (240, 150)], (214, 40, 40)),
        ("text", "ANTARA", 560, 105, 120, (40, 40, 44), F_BLACK), ("text", "KANTOR BERITA INDONESIA", 560, 178, 34, (60, 60, 64), F_BOLD),
        ("text", "BIRO JAWA BARAT", 560, 222, 40, (40, 40, 44), F_BOLD)]},
    "tiramisusu_banner": {"size": (2048, 768), "items": [
        ("rect", 0, 0, 2048, 768, (246, 246, 242)), ("disc", 260, 170, 150, (70, 110, 200)), ("disc", 470, 120, 90, (70, 110, 200)),
        ("disc", 1760, 210, 170, (200, 220, 240)), ("rect", 0, 640, 2048, 768, (120, 190, 90)),
        ("text", "Tiramisusu", 980, 420, 300, (226, 60, 52), F_BLACK, 1500),
        ("text", "by chocomory", 1720, 520, 90, (110, 60, 40), F_SCRIPT), ("rect", 560, 600, 1400, 720, (40, 130, 140)),
        ("text", "Makin Sombong, Makin Dingin", 980, 660, 60, W_, F_BOLD)]},
    "tiramisusu_round_snow": {"size": (512, 512), "items": [
        ("rect", 0, 0, 512, 512, (30, 120, 128)), ("disc", 256, 256, 245, (120, 120, 120)), ("disc", 256, 256, 232, W_),
        ("text", "Tiramisusu", 256, 170, 46, (200, 50, 50), F_BOLD), ("text", "Snow", 256, 260, 96, (40, 40, 60), F_SCRIPT),
        ("text", "Mountain", 256, 350, 80, (40, 40, 60), F_SCRIPT)]},
    "tiramisusu_round_cold": {"size": (768, 384), "items": [
        ("rect", 0, 0, 768, 384, (30, 120, 128)), ("disc", 150, 192, 140, (226, 60, 52)), ("disc", 150, 192, 100, (30, 120, 128)),
        ("text", "old", 330, 130, 90, W_, F_BLACK), ("text", "Creamy", 440, 230, 90, (226, 60, 52), F_BLACK),
        ("text", "Crunchy", 440, 320, 80, W_, F_BLACK)]},
    # Braga detail round 2 (user photos user_jumuso, user_nongkopi_dimsum, user_tahilalats), own lettering
    "jumuso_round": {"size": (512, 512), "items": [
        ("rect", 0, 0, 512, 512, (110, 210, 172)), ("disc", 256, 256, 236, (240, 248, 244)), ("disc", 256, 256, 210, (110, 210, 172)),
        ("text", "JUMUSO", 256, 256, 90, W_, F_BOLD, 380)]},
    "nongkopi_banner": {"size": (2048, 256), "items": [
        ("rect", 0, 0, 2048, 256, (196, 64, 128)), ("rect", 0, 236, 2048, 256, (140, 40, 90)),
        ("disc", 70, 120, 55, (240, 200, 60)), ("disc", 1975, 120, 55, (240, 200, 60)), ("disc", 92, 92, 22, (196, 64, 128)), ("disc", 1953, 92, 22, (196, 64, 128)),
        ("text", "NONGKOPI", 330, 70, 66, (250, 240, 220), F_BLACK), ("text", "CHAWABEE", 330, 140, 66, (250, 240, 220), F_BLACK),
        ("text", "JALAN BRAGA 31-33, BANDUNG", 330, 200, 30, (250, 240, 220), F_BOLD),
        ("text", "Thai Chicken Rice", 1050, 90, 86, (245, 215, 60), F_BLACK), ("text", "Dimsum", 1050, 185, 86, (245, 215, 60), F_BLACK),
        ("text", "* * *", 1050, 140, 40, (250, 240, 220), F_BOLD),
        ("text", "TLP / WA", 1730, 70, 34, (250, 240, 220), F_BOLD), ("text", "0812-1915-0951", 1730, 115, 36, (250, 240, 220), F_BOLD),
        ("text", "INSTAGRAM", 1730, 165, 30, (250, 240, 220), F_BOLD), ("text", "@nongkopibraga", 1730, 205, 30, (250, 240, 220), F_BOLD)]},
    "tahilalats_sign": {"size": (1024, 256), "items": [
        ("rect", 0, 0, 1024, 256, (226, 220, 206)), ("text", "toko", 512, 80, 70, (110, 110, 110), F_SCRIPT),
        ("text", "TAHILALATS", 512, 170, 92, (110, 110, 110), F_BLACK)]},
    "tahilalats_mural": {"size": (1024, 1024), "items": [
        ("rect", 0, 0, 1024, 1024, (70, 72, 76)), ("disc", 360, 330, 90, W_), ("disc", 360, 330, 80, (70, 72, 76)),
        ("disc", 640, 330, 90, W_), ("disc", 640, 330, 80, (70, 72, 76)),
        ("poly", [(300, 420), (420, 420), (440, 700), (280, 700)], W_), ("poly", [(310, 430), (410, 430), (428, 690), (292, 690)], (70, 72, 76)),
        ("poly", [(580, 420), (700, 420), (720, 700), (560, 700)], W_), ("poly", [(590, 430), (690, 430), (708, 690), (572, 690)], (70, 72, 76)),
        ("poly", [(250, 120), (290, 260), (210, 260)], W_), ("poly", [(760, 120), (800, 260), (720, 260)], W_),
        ("text", "toko", 512, 760, 70, W_, F_SCRIPT), ("text", "TAHILALATS", 512, 850, 96, W_, F_BLACK)]},
    "tahilalats_kiosk": {"size": (512, 1024), "items": [
        ("rect", 0, 0, 512, 1024, (230, 232, 236)), ("rect", 0, 0, 512, 90, (40, 90, 200)), ("text", "TOKO TAHILALATS", 256, 45, 40, W_, F_BLACK),
        ("rect", 260, 120, 500, 470, (232, 110, 50)), ("text", "SOFT", 380, 220, 60, W_, F_BLACK), ("text", "MILK", 380, 290, 60, W_, F_BLACK),
        ("text", "BUN", 380, 360, 60, W_, F_BLACK), ("rect", 20, 120, 240, 470, (190, 200, 210)), ("text", "ORDER", 130, 520, 50, (40, 90, 200), F_BLACK),
        ("rect", 30, 600, 150, 760, (240, 80, 80)), ("rect", 180, 620, 300, 780, (60, 160, 230)), ("rect", 330, 600, 470, 800, (250, 200, 60)),
        ("rect", 60, 820, 230, 990, (120, 200, 120)), ("rect", 280, 830, 460, 980, (200, 120, 200))]},
    # Braga detail round 3 (user photos user_mardika, user_terima_kost, user_suis_butcher, user_blue_neon_shop, user_goldbricks)
    "mardika_box": {"size": (1024, 384), "items": [
        ("rect", 0, 0, 1024, 384, (236, 234, 228)), ("text", "FOODCOURT", 512, 110, 70, (150, 110, 60), F_BOLD),
        ("text", "mardika", 512, 250, 170, (150, 110, 60), F_SERIF)]},
    "mardika_top": {"size": (2048, 384), "items": [
        ("rect", 0, 0, 2048, 384, (236, 226, 190)), ("text", "MARDIKA", 1024, 170, 150, (120, 100, 70), F_SERIF),
        ("text", "FOOD COURT", 1024, 300, 70, (120, 100, 70), F_SERIF)]},
    "terima_kost": {"size": (512, 384), "items": [
        ("rect", 0, 0, 512, 384, W_), ("rect", 10, 10, 502, 374, (20, 110, 80)), ("text", "TERIMA KOST", 256, 90, 64, W_, F_BLACK, 470),
        ("text", "BULANAN", 256, 180, 50, W_, F_BOLD), ("text", "0811-2258-671", 256, 280, 54, W_, F_BOLD, 470)]},
    "sate_banner": {"size": (2048, 384), "items": [
        ("rect", 0, 0, 2048, 384, (246, 240, 226)), ("rect", 0, 300, 2048, 384, (60, 150, 80)), ("disc", 300, 170, 140, (240, 160, 40)),
        ("text", "SATE AYAM", 1050, 150, 150, (220, 50, 40), F_BLACK), ("text", "SOTO  .  NASI GORENG  .  ES JERUK", 1050, 270, 60, (60, 60, 60), F_BOLD)]},
    "cupola_sign": {"size": (512, 256), "items": [
        ("rect", 0, 0, 512, 256, W_), ("text", "CUPOLA", 256, 100, 80, (40, 40, 40), F_BLACK), ("text", "COFFEE SHOP", 256, 190, 50, (40, 40, 40), F_BOLD)]},
    "neon_awning_a": {"size": (1024, 192), "items": [
        ("rect", 0, 0, 1024, 192, (40, 60, 90)), ("text", "JURNAL RISA", 512, 96, 92, (120, 200, 255), F_BOLD, 960)]},
    "neon_awning_b": {"size": (1024, 192), "items": [
        ("rect", 0, 0, 1024, 192, (40, 60, 90)), ("text", "MARTABAK DPR", 512, 96, 92, (120, 200, 255), F_BOLD, 960)]},
    "goldbricks_awning": {"size": (1024, 192), "items": [
        ("rect", 0, 0, 1024, 192, (22, 22, 24)), ("text", "GOLD BRICKS", 330, 100, 70, W_, F_SERIF), ("text", "GREY", 830, 100, 70, W_, F_SERIF)]},
    "popolaire_awning": {"size": (1024, 192), "items": [
        ("rect", 0, 0, 1024, 192, (34, 40, 36)), ("text", "Populair", 512, 80, 80, (220, 190, 120), F_SCRIPT), ("text", "Braga", 512, 150, 40, (220, 190, 120), F_BOLD)]},
    "ramen_bar_sign": {"size": (384, 768), "items": [
        ("rect", 0, 0, 384, 768, (200, 40, 40)), ("text", "WE ARE OPEN", 192, 80, 46, W_, F_BLACK, 360), ("disc", 192, 300, 130, W_),
        ("disc", 192, 300, 110, (200, 40, 40)), ("text", "SABA", 192, 300, 60, W_, F_BLACK), ("text", "RAMEN BAR", 192, 520, 58, W_, F_BLACK, 360),
        ("text", "11.00 - 00.00", 192, 610, 44, W_, F_BOLD)]},
    "heritage_plaque": {"size": (512, 384), "items": [
        ("rect", 0, 0, 512, 384, (180, 170, 140)), ("rect", 14, 14, 498, 370, (210, 200, 170)), ("text", "N.V. HELLEMANS", 256, 90, 44, (60, 50, 40), F_SERIF),
        ("text", "BANGUNAN CAGAR BUDAYA", 256, 170, 30, (60, 50, 40), F_BOLD), ("text", "KOTA BANDUNG", 256, 230, 30, (60, 50, 40), F_BOLD),
        ("rect", 120, 280, 392, 290, (60, 50, 40))]},
    # Braga detail round 4 (Street View survey 2026-10-07, see braga_south/README.md), own lettering
    "sambal_banner": {"size": (1024, 512), "items": [
        ("rect", 0, 0, 1024, 512, (250, 240, 200)), ("rect", 0, 0, 1024, 120, (200, 40, 40)),
        ("text", "SAMBAL PECEL BRAGA", 512, 62, 76, (250, 220, 60), F_BLACK, 980), ("disc", 160, 300, 120, (230, 120, 40)),
        ("disc", 512, 310, 90, (120, 170, 60)), ("disc", 860, 300, 120, (220, 60, 40)), ("rect", 0, 430, 1024, 512, (200, 40, 40)),
        ("text", "AYAM . LELE . NILA . USUS . KREMES", 512, 470, 44, W_, F_BLACK, 980)]},
    "green_braga_round": {"size": (512, 512), "items": [
        ("rect", 0, 0, 512, 512, (40, 120, 60)), ("disc", 256, 256, 240, W_), ("disc", 256, 256, 220, (40, 140, 70)),
        ("text", "green", 256, 220, 90, W_, F_SCRIPT), ("text", "BRAGA", 256, 320, 70, W_, F_BLACK)]},
    "concurrent_blade": {"size": (256, 1024), "items": [
        ("rect", 0, 0, 256, 1024, (240, 236, 226)), ("rect", 12, 12, 244, 1012, (190, 40, 40)),
        ("text", "CONCURRENT", 128, 512, 70, W_, F_BLACK, 980)]},
    "ayam_geprek_sign": {"size": (1024, 384), "items": [
        ("rect", 0, 0, 1024, 384, (210, 30, 30)), ("rect", 0, 300, 1024, 384, (250, 210, 40)),
        ("text", "AYAM GEPREK", 512, 110, 110, (250, 220, 60), F_BLACK, 960), ("text", "PANGERAN", 512, 220, 120, (250, 220, 60), F_BLACK, 960),
        ("text", "BUKA SETIAP HARI  .  PEDAS MANTAP", 512, 342, 40, (150, 20, 20), F_BOLD)]},
    "ayam_mural": {"size": (1024, 512), "items": [
        ("rect", 0, 0, 1024, 512, (240, 220, 160)), ("disc", 230, 260, 170, (230, 130, 40)), ("disc", 190, 200, 40, W_),
        ("poly", [(380, 200), (520, 260), (380, 320)], (220, 60, 40)), ("disc", 720, 300, 150, (80, 160, 90)),
        ("rect", 600, 80, 980, 140, (210, 30, 30)), ("text", "PEDAS!", 790, 110, 60, W_, F_BLACK)]},
    "el_coklat": {"size": (768, 256), "items": [
        ("rect", 0, 0, 768, 256, (90, 50, 30)), ("text", "EL COKLAT", 384, 110, 96, (240, 220, 190), F_SERIF, 720),
        ("text", "chocolate & coffee", 384, 200, 44, (240, 220, 190), F_SCRIPT)]},
    "limaraja_round": {"size": (512, 512), "items": [
        ("rect", 0, 0, 512, 512, (30, 60, 110)), ("disc", 256, 256, 240, W_), ("disc", 256, 256, 220, (30, 70, 130)),
        ("text", "limaraja", 256, 230, 90, W_, F_SCRIPT), ("text", "BRAGA", 256, 330, 50, W_, F_BOLD)]},
    "tiramisusu_cookie": {"size": (512, 512), "items": [
        ("rect", 0, 0, 512, 512, (20, 30, 34)), ("disc", 256, 256, 240, (120, 80, 60)), ("disc", 256, 256, 228, (150, 100, 72)),
        ("disc", 190, 210, 34, W_), ("disc", 320, 210, 34, W_), ("disc", 196, 214, 16, (20, 20, 20)), ("disc", 314, 214, 16, (20, 20, 20)),
        ("rect", 196, 290, 320, 330, (226, 60, 52)), ("rect", 176, 320, 340, 340, (30, 30, 30))]},
}


def mat(rgb):
    m = bpy.data.materials.new("m")
    m.diffuse_color = (*[(c / 255.0) ** 2.2 for c in rgb], 1.0)
    return m


def render(name, cfg):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    W, H = cfg["size"]
    z = [0.0]

    def link(me, rgb):
        me.materials.append(mat(rgb))
        o = bpy.data.objects.new("o", me)
        sc.collection.objects.link(o)
        z[0] += 0.01
        o.location.z = z[0]
        return o
    for it in cfg["items"]:
        k = it[0]
        if k == "rect":
            _, x0, y0, x1, y1, rgb = it
            me = bpy.data.meshes.new("r")
            me.from_pydata([(x0, -y0, 0), (x1, -y0, 0), (x1, -y1, 0), (x0, -y1, 0)], [], [(0, 1, 2, 3)])
            link(me, rgb)
        elif k == "poly":
            me = bpy.data.meshes.new("p")
            pts = it[1]
            me.from_pydata([(x, -y, 0) for x, y in pts], [], [tuple(range(len(pts)))])
            link(me, it[2])
        elif k in ("disc", "ring"):
            import math
            _, cx, cy, r, rgb = it
            n = 48
            me = bpy.data.meshes.new("d")
            if k == "disc":
                me.from_pydata([(cx + r * math.cos(2 * math.pi * i / n), -cy + r * math.sin(2 * math.pi * i / n), 0) for i in range(n)], [], [tuple(range(n))])
            else:
                vs = [(cx + rr * math.cos(2 * math.pi * i / n), -cy + rr * math.sin(2 * math.pi * i / n), 0) for rr in (r, r * 0.92) for i in range(n)]
                me.from_pydata(vs, [], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])
            link(me, rgb)
        elif k == "text":
            _, txt, cx, cy, size, rgb, font = it[:7]
            cu = bpy.data.curves.new("t", "FONT")
            cu.body, cu.align_x, cu.align_y, cu.size = txt, "CENTER", "CENTER", size
            if os.path.isfile(font):
                cu.font = bpy.data.fonts.load(font, check_existing=True)
            o = link(cu, rgb)
            o.location.x, o.location.y = cx, -cy
            if len(it) > 7:                                                  # squeeze to a max width (condensed lettering)
                bpy.context.view_layer.update()
                dx = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).dimensions.x
                if dx > it[7]:
                    o.scale.x = it[7] / dx
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    cam.ortho_scale = max(W, H)
    co = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(co)
    co.location = (W / 2, -H / 2, 50)
    cam.clip_end = 100
    sc.camera = co
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "MATERIAL"
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = W, H
    cam.sensor_fit = "HORIZONTAL" if W >= H else "VERTICAL"
    sc.render.filepath = os.path.join(TEX, f"{name}_albedo.png")
    bpy.ops.render.render(write_still=True)
    for sfx in ("normal", "roughness"):
        shutil.copyfile(os.path.join(TEX, f"bs_indomaret_{sfx}.png"), os.path.join(TEX, f"{name}_{sfx}.png"))
    print("SIGN", name, W, H)


only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for nm, cfg in SIGNS.items():
    if not only or nm in only:
        render(nm, cfg)
