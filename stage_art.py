"""원본 픽셀아트에서 바닥, 벽, 장비 영역을 잘라 맵에 배치한다."""

from pathlib import Path

import pico2d as pico


ART_ROOT = Path(__file__).resolve().parent / "assets" / "maps"
STAGE_ART = {
    "야간 수장고": {
        "file": "night-vault.png",
        "floor": ((213, 801, 42, 42), (305, 802, 42, 42), (1028, 802, 42, 42)),
        "palette": ((31, 36, 55), (46, 51, 74), (111, 89, 56), (53, 123, 96), (190, 152, 77)),
        "props": (
            ((7, 0.5), (5, 2), (210, 88, 309, 151)),
            ((10.5, 0.5), (2, 2), (576, 87, 167, 151)),
            ((5.5, 3.5), (2, 2), (307, 434, 191, 190)),
            ((8.5, 3.5), (2, 2), (847, 432, 191, 190)),
            ((5.5, 6.5), (2, 2), (492, 446, 170, 180)),
            ((10.5, 6.5), (2, 2), (1013, 441, 109, 197)),
            ((14.5, 6.5), (2, 2), (1369, 747, 104, 183)),
            ((8.5, 9.5), (4, 2), (902, 782, 199, 147)),
        ),
        "exit": (46, 511, 60, 142),
    },
    "방음 실험실": {
        "file": "soundproof-lab.png",
        "floor": ((222, 301, 42, 42), (432, 301, 42, 42), (1040, 301, 42, 42)),
        "palette": ((26, 36, 55), (42, 61, 82), (84, 146, 160), (39, 117, 114), (100, 190, 171)),
        "props": (
            ((6, 0.5), (3, 2), (236, 73, 286, 160)),
            ((10, 0.5), (3, 2), (615, 75, 305, 155)),
            ((6, 3.5), (3, 2), (1028, 74, 309, 159)),
            ((10, 3.5), (3, 2), (231, 796, 285, 172)),
            ((8, 6.5), (3, 2), (618, 795, 320, 185)),
            ((8.5, 9.5), (4, 2), (1024, 796, 318, 170)),
        ),
        "exit": (78, 247, 126, 169),
    },
    "화물 분류장": {
        "file": "cargo-sorting.png",
        "floor": ((442, 675, 44, 44), (523, 307, 40, 40), (922, 674, 44, 44)),
        "palette": ((30, 37, 54), (45, 54, 75), (131, 112, 72), (48, 116, 106), (136, 172, 123)),
        "crate": ((364, 364, 69, 73), (598, 370, 67, 73), (910, 363, 72, 74), (994, 519, 100, 83)),
        "props": (
            ((5.5, 0.5), (6, 2), (510, 38, 554, 205)),
            ((4, 3.5), (3, 2), (360, 363, 219, 234)),
            ((10, 3.5), (3, 2), (606, 362, 237, 227)),
            ((4, 6.5), (3, 2), (899, 374, 233, 233)),
            ((10, 6.5), (3, 2), (359, 373, 223, 219)),
            ((14.5, 5.5), (2, 2), (927, 377, 196, 221)),
            ((7.5, 10), (4, 1), (744, 937, 230, 62)),
        ),
        "exit": (39, 417, 73, 140),
    },
}

ANNEX_PROPS = {
    "비밀 보관실": (
        ((5, 1.5), (3, 2), (300, 435, 194, 176)),
        ((9, 2.5), (3, 2), (845, 435, 199, 179)),
        ((3, 4.5), (3, 2), (486, 439, 175, 206)),
        ((9, 5.5), (3, 2), (289, 660, 282, 128)),
    ),
    "지하 실험실": (
        ((5, 1.5), (3, 2), (1028, 74, 309, 159)),
        ((9, 2.5), (3, 2), (615, 75, 305, 155)),
        ((5, 4.5), (3, 2), (231, 796, 285, 172)),
        ((9, 5.5), (3, 2), (618, 795, 320, 185)),
    ),
    "연결 하역장": (
        ((5.5, 2), (2, 3), (358, 362, 142, 256)),
        ((8.5, 2.5), (2, 2), (895, 372, 175, 212)),
        ((4.5, 5.5), (4, 2), (470, 457, 270, 159)),
        ((9.5, 5.5), (4, 2), (897, 446, 240, 181)),
    ),
}


class StageArt:
    def __init__(self):
        self.images = {
            name: pico.load_image(str(ART_ROOT / design["file"]))
            for name, design in STAGE_ART.items()
        }

    def draw_region(self, stage, region, x, y, width, height):
        image = self.images[stage]
        left, top, source_width, source_height = region
        image.clip_draw(
            left, image.h - top - source_height, source_width, source_height,
            x, y, width, height,
        )

    def draw_tiles(self, stage, tile_map, cell_position, size):
        design = STAGE_ART[stage]
        dark, wall, edge, carpet, trim = design["palette"]
        for row, cells in enumerate(tile_map.tiles):
            for col, tile in enumerate(cells):
                x, y = cell_position((col, row))
                right, top = x + size - 1, y + size - 1
                if tile in "#V":
                    pico.draw_rectangle(x, y, right, top, *wall, filled=True)
                    pico.draw_line(x, top, right, top, *dark)
                    if tile_map.tile((col, row + 1)) not in "#V":
                        pico.draw_rectangle(x, y, right, y + 13, *dark, filled=True)
                        pico.draw_line(x, y + 13, right, y + 13, *edge)
                        pico.draw_line(x + 3, y + 7, right - 3, y + 7, *wall)
                    if tile_map.tile((col + 1, row)) not in "#V":
                        pico.draw_line(right, y, right, top, *edge)
                    if tile_map.tile((col - 1, row)) not in "#V":
                        pico.draw_line(x, y, x, top, *edge)
                    continue

                regions = design["crate" if tile == "C" else "floor"]
                index = (col * 7 + row * 11 + (col ^ row)) % len(regions)
                self.draw_region(stage, regions[index], x + size / 2, y + size / 2, size, size)
                pico.draw_rectangle(x, y, right, top, *dark)
                if tile == "~":
                    self.draw_carpet(tile_map, col, row, x, y, size, carpet, trim)

    def draw_carpet(self, tile_map, col, row, x, y, size, carpet, trim):
        left = x if tile_map.tile((col - 1, row)) == "~" else x + 4
        right = x + size - (1 if tile_map.tile((col + 1, row)) == "~" else 5)
        low = y if tile_map.tile((col, row + 1)) == "~" else y + 4
        high = y + size - (1 if tile_map.tile((col, row - 1)) == "~" else 5)
        pico.draw_rectangle(left, low, right, high, *carpet, filled=True)
        for yy in range(int(low) + 3, int(high), 6):
            pico.draw_line(left + 1, yy, right - 1, yy, *(channel * 9 // 10 for channel in carpet))
        if left > x:
            pico.draw_line(left, low, left, high, *trim)
        if right < x + size - 1:
            pico.draw_line(right, low, right, high, *trim)
        if low > y:
            pico.draw_line(left, low, right, low, *trim)
        if high < y + size - 1:
            pico.draw_line(left, high, right, high, *trim)

    def draw_props(self, stage, center, size, *, annex=None):
        props = STAGE_ART[stage]["props"] if annex is None else ANNEX_PROPS[annex]
        for cell, dimensions, region in props:
            width, height = dimensions
            self.draw_region(stage, region, *center(cell), width * size - 4, height * size - 4)

    def draw_exit(self, stage, x, y, size):
        design = STAGE_ART.get(stage)
        if design is None:
            return False
        self.draw_region(stage, design["exit"], x, y, size, size)
        return True
