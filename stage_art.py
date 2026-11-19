"""원본 픽셀아트에서 바닥, 벽, 장비 영역을 잘라 맵에 배치한다."""

from pathlib import Path

import pico2d as pico


ART_ROOT = Path(__file__).resolve().parent / "assets" / "maps"
STAGE_ART = {
    "야간 수장고": {
        "file": "night-vault.png",
        "tiles": {
            ".": ((213, 801, 42, 42), (305, 802, 42, 42), (1028, 802, 42, 42)),
            "~": ((344, 264, 52, 52), (405, 264, 52, 52)),
            "#": ((310, 350, 53, 53), (486, 350, 53, 53), (623, 350, 53, 53)),
        },
        "props": tuple(
            ((x, 3), (3, 3), region)
            for x, region in (
                (3, (282, 354, 403, 401)),
                (7, (810, 354, 454, 401)),
                (11, (282, 354, 403, 401)),
            )
        ),
        "exit": (46, 511, 60, 142),
    },
    "방음 실험실": {
        "file": "soundproof-lab.png",
        "tiles": {
            ".": ((222, 301, 42, 42), (432, 301, 42, 42), (1040, 301, 42, 42)),
            "#": ((268, 472, 64, 64), (531, 480, 64, 64), (957, 485, 64, 64)),
        },
        "props": (
            ((5.5, 2), (10, 1), (216, 64, 328, 179)),
            ((7, 4), (11, 1), (602, 64, 331, 179)),
            ((7, 6), (11, 1), (1009, 64, 343, 179)),
        ),
        "exit": (78, 247, 126, 169),
    },
    "화물 분류장": {
        "file": "cargo-sorting.png",
        "tiles": {
            ".": ((442, 675, 44, 44), (523, 307, 40, 40), (922, 674, 44, 44)),
            "#": ((1015, 767, 49, 49), (1144, 811, 48, 48)),
        },
        "props": tuple(
            ((x, y), (3, 2), region)
            for y in (2.5, 5.5)
            for x, region in (
                (3, (313, 361, 270, 278)),
                (7, (600, 361, 270, 278)),
                (11, (900, 361, 270, 278)),
            )
        ),
        "exit": (39, 417, 73, 140),
    },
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

    def draw_tile(self, stage, tile, cell, x, y, size):
        design = STAGE_ART.get(stage)
        if design is None:
            return
        material = "." if tile in "EB" else tile
        regions = design["tiles"].get(material)
        if material == "~" and not regions:
            stage = "야간 수장고"
            regions = STAGE_ART[stage]["tiles"]["~"]
        if regions:
            column, row = cell
            index = (column * 7 + row * 11 + (column ^ row)) % len(regions)
            self.draw_region(stage, regions[index], x, y, size, size)

    def draw_props(self, stage, center, size):
        design = STAGE_ART.get(stage)
        if design is None:
            return
        for cell, dimensions, region in design["props"]:
            width, height = dimensions
            self.draw_region(stage, region, *center(cell), width * size, height * size)

    def draw_exit(self, stage, x, y, size):
        design = STAGE_ART.get(stage)
        if design is None:
            return False
        self.draw_region(stage, design["exit"], x, y, size, size)
        return True
