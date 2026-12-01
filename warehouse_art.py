"""Pixel sprites and scenery for the warehouse board."""

from math import cos, sin
from random import Random

INK = "#121415"
CREAM = "#f1e4c5"
GOLD = "#e0b36a"
MUTED = "#b8ad93"
CROWN_NAMES = (
    "Greed", "Sloth", "Pride", "Wrath", "Envy", "Gluttony", "Lust",
    "Charity", "Diligence", "Humility", "Chastity", "Temperance",
    "Patience", "Kindness",
)
JEWELS = (
    "#dca34f", "#8186c1", "#d6a5e9", "#e85242", "#89c066", "#cd8059", "#e87397",
    "#8dc9ae", "#75a6c2", "#bbb5a5", "#84ced9", "#b9a2cb", "#7e9acf", "#eea382",
)
# The crown stays above each five-pixel heraldic emblem.
CROWN_EMBLEMS = (
    ("..#..", ".###.", "##.##", ".###.", "..#.."),  # Greed, coin
    ("..##.", ".##..", ".##..", ".###.", "..###"),  # Sloth, moon
    ("..#..", ".###.", "#####", "..#..", "..#.."),  # Pride, peak
    ("...#.", "..##.", ".###.", "###..", ".#..."),  # Wrath, lightning
    (".....", ".###.", "##.##", ".###.", "....."),  # Envy, eye
    ("#...#", "#####", ".###.", "..#..", ".###."),  # Gluttony, goblet
    (".#.#.", "#####", "#####", ".###.", "..#.."),  # Lust, heart
    ("..#..", ".###.", "#####", "#.#.#", "..#.."),  # Charity, open hands
    ("..##.", ".###.", "..##.", ".##..", "##..."),  # Diligence, hammer
    (".###.", "..#..", "..#..", ".###.", "#####"),  # Humility, kneeling
    (".###.", ".#.#.", "#####", "##.##", "#####"),  # Chastity, lock
    ("#####", "#.#.#", "#####", "..#..", ".###."),  # Temperance, scales
    ("#####", ".###.", "..#..", ".#.#.", "#####"),  # Patience, hourglass
    ("..#..", "#.#.#", ".###.", "#.#.#", "..#.."),  # Kindness, flower
)


def crown_emblem(canvas, x, y, name, scale, tag):
    index = CROWN_NAMES.index(name)
    for row, line in enumerate(CROWN_EMBLEMS[index]):
        for col, pixel in enumerate(line):
            if pixel == "#":
                left, top = x + col * scale, y + row * scale
                canvas.create_rectangle(left, top, left + scale, top + scale,
                                        fill=JEWELS[index], outline="#635049", tags=tag)


SPRITES = {
    "Rock": (
        ".....22211......", "...223333211....", "..23344333211...",
        ".2334443322221..", ".23443332221111.", "2333333222211111",
        "2333222221122111", "2322211111221111", ".22111111221111.",
        "..211111111111..", "....11111111....",
    ),
    "Paper": (
        "..11111111......", "..144444321.....", "..1433334321....",
        "..14343443321...", "..143333444431..", "..144444333331..",
        "..143333334431..", "..144444333331..", "..143333444431..",
        "..144444444431..", "..122222222221..",
    ),
    "Scissors": (
        ".21.........12..", ".243.......342..", "..243.....342...",
        "...243...342....", "....243.342.....", ".....24442......",
        "......252.......", ".....32.23......", "...332...233....",
        "..32.2...2.23...", "..3222...2223...", "...22.....22....",
    ),
    "Wildcard": (
        ".......3........", "......343.......", "......343.......",
        ".....34443......", ".33334444433333.", "..344455544443..",
        "...344555443....", "....3445443.....", "...344333443....",
        "...343...343....", "..33.......33...",
    ),
    "Crown": (
        ".......4........", "......434.......", "..4...434...4...",
        ".343..434..343..", ".343.43j34.343..", ".324434j344232..",
        "..324444444232..", "..324j4j4j423...", "...324444423....",
        "...344444443....", "...111111111....",
    ),
    "Back": (
        ".......2........", "......232.......", ".....23.32......",
        "....23...32.....", "...23..2..32....", "..23..242..32...",
        "...23..2..32....", "....23...32.....", ".....23.32......",
        "......232.......", ".......2........",
    ),
}
PALETTES = {
    "Rock": ("#352c29", "#55483c", "#87765e", "#bdac91", "#e7d6ae"),
    "Paper": ("#695241", "#a58762", "#c5ac83", "#e7d5a9", "#fff1c8"),
    "Scissors": ("#302f35", "#616773", "#a1a8ab", "#e0e4d8", "#ffcc80"),
    "Wildcard": ("#412624", "#704034", "#b36344", "#e4a563", "#fff0b6"),
    "Crown": ("#422d25", "#755033", "#b88248", "#f1c877", "#fff3ae"),
    "Back": ("#26282a", "#605848", "#8e7959", "#d3ac73", "#f4dbab"),
}


def sprite(canvas, x, y, name, scale, tag="", jewel="#9b5748"):
    palette = dict(zip("12345", PALETTES[name]))
    palette["j"] = jewel
    for row, line in enumerate(SPRITES[name]):
        for col, shade in enumerate(line):
            if shade in palette:
                left, top = x + col * scale, y + row * scale
                canvas.create_rectangle(left, top, left + scale, top + scale,
                                        width=0, fill=palette[shade], tags=tag)


def tabletop(canvas):
    """A top-down felt board and the gunman's hand at the right edge."""
    rect = canvas.create_rectangle
    rng = Random(126)
    rect(0, 0, 1000, 620, fill="#19191d", width=0, tags="scene")
    for y in range(0, 620, 44):
        rect(0, y, 1000, y + 42, fill=("#352b2a" if y % 88 else "#302726"),
             width=0, tags="scene")
        for _ in range(35):
            x, row = rng.randrange(960), y + rng.randrange(40)
            rect(x, row, x + rng.randrange(8, 40), row + 2, fill="#3e302d",
                 width=0, tags="scene")
    for inset, color in ((0, "#221b22"), (8, "#846152"), (13, "#45343b"),
                         (21, "#203335"), (25, "#243a3b")):
        rect(28 + inset, 59 + inset, 970 - inset, 579 - inset, fill=color,
             width=0, tags="scene")
    for _ in range(1400):
        x, y = rng.randrange(55, 943), rng.randrange(86, 553)
        rect(x, y, x + 2, y + 2, fill=rng.choice(("#283e3e", "#263b3b", "#2a4141")),
             width=0, tags="scene")
    for y in (196, 438):
        canvas.create_line(88, y, 917, y, fill="#59736a", width=2, dash=(5, 6), tags="scene")
    draw_gun(canvas)


def gun_point(x, y, angle, recoil=0):
    """Transform a point on the illustrated gun around the hand."""
    dx, dy = x - 935 + recoil, y - 290
    return (935 + dx * cos(angle) - dy * sin(angle),
            290 + dx * sin(angle) + dy * cos(angle))


def draw_gun(canvas, angle=0, recoil=0, tag="idle-gun"):
    shapes = (
        ("#21272a", (1015, 252, 971, 252, 948, 268, 934, 294, 961, 328, 1015, 335)),
        ("#85594a", (955, 268, 937, 265, 916, 277, 904, 294, 922, 317, 946, 318, 966, 298)),
        ("#b47b5e", (950, 273, 933, 272, 925, 284, 945, 294, 956, 284)),
        ("#1b222a", (928, 285, 923, 266, 850, 266, 850, 282, 905, 282, 912, 304, 926, 302)),
        ("#72777a", (854, 268, 921, 268, 921, 273, 854, 273)),
    )
    for color, coords in shapes:
        points = [point for x, y in zip(coords[::2], coords[1::2])
                  for point in gun_point(x, y, angle, recoil)]
        canvas.create_polygon(*points, fill=color, tags=tag)
