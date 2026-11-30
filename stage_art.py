"""바닥과 벽을 그리고 투명 스프라이트로 개별 오브젝트를 배치한다."""

from pathlib import Path

import pico2d as pico


ART_ROOT = Path(__file__).resolve().parent / "assets" / "maps"
MATERIAL_SIZE = 48
MATERIAL_HALF = MATERIAL_SIZE // 2
MATERIAL_ROW = MATERIAL_SIZE + MATERIAL_HALF
FLOOR_VARIANTS = 8
SHADOW_ROW = 3 * MATERIAL_ROW
CARPET_CORNERS = ((-1, -1), (1, -1), (1, 1), (-1, 1))
SHADOW_SIDES = ((0, -1), (-1, 0), (1, 0), (0, 1))
STAGE_ART = {
    "야간 수장고": {
        "materials": 0,
        "palette": ((22, 27, 43), (40, 46, 66), (113, 94, 66), (176, 146, 80)),
        "lamp": (245, 184, 92),
        "exit": "vault-door",
    },
    "방음 실험실": {
        "materials": 1,
        "palette": ((18, 30, 47), (34, 52, 74), (70, 121, 137), (95, 176, 161)),
        "lamp": (117, 240, 222),
        "exit": "security-door",
    },
    "화물 분류장": {
        "materials": 2,
        "palette": ((23, 30, 46), (41, 50, 70), (123, 105, 70), (131, 167, 123)),
        "lamp": (241, 174, 75),
        "exit": "security-door",
    },
    "광학 검사실": {
        "materials": 1,
        "palette": ((22, 28, 48), (48, 56, 83), (102, 113, 161), (148, 164, 225)),
        "lamp": (179, 189, 250),
        "exit": "security-door",
    },
    "중앙 관제실": {
        "materials": 2,
        "palette": ((24, 30, 46), (47, 59, 73), (96, 127, 131), (116, 194, 174)),
        "lamp": (120, 221, 199),
        "exit": "security-door",
    },
}

# 각 구역의 바닥 범위와 그 위에 놓을 독립 오브젝트 (이름, 열, 행, 너비).
SCENERY = {
    "지상 전시실": (
        ((6, 0, 6, 2), (
            ("display-case", 6.72, 0.87, 1.67), ("draped-display", 8.16, 0.94, 1.12),
            ("archive-shelf", 9.65, 0.86, 1.6), ("bust", 11, 0.96, 0.72),
        )),
        ((5, 3, 2, 2), (("archive-shelf", 5.5, 3.27, 1.74), ("storage-trunk", 5.55, 4.13, 1.09))),
        ((8, 3, 2, 2), (("display-case", 8.5, 3.04, 1.75), ("ceramic-urn", 9, 4.03, 0.65))),
        ((5, 6, 2, 2), (("draped-display", 5.35, 6.35, 1.23), ("ceramic-urn", 6.1, 6.92, 0.68))),
        ((10, 6, 2, 2), (("archive-shelf", 10.5, 6.26, 1.71), ("storage-trunk", 10.65, 7.07, 1.14))),
        ((14, 6, 2, 2), (("archive-shelf", 14.5, 6.28, 1.65), ("bust", 14.2, 7.05, 0.65))),
        ((7, 9, 4, 2), (
            ("display-case", 7.7, 9.55, 1.86), ("draped-display", 9.36, 9.64, 1.17),
            ("storage-trunk", 10.35, 9.86, 0.91),
        )),
        ((17, 3, 2, 1), (("bust", 17.03, 3, 0.62), ("storage-trunk", 18.02, 3.05, 0.98))),
        ((14, 5, 4, 1), (
            ("display-case", 14.65, 5, 1.59), ("ceramic-urn", 15.97, 5, 0.65),
            ("draped-display", 17, 5, 1.03),
        )),
        ((18, 7, 2, 1), (("archive-shelf", 18.5, 7, 1.46),)),
        ((14, 10, 2, 1), (("storage-trunk", 14.5, 10, 1.19),)),
    ),
    "비밀 보관실": (
        ((4, 1, 3, 2), (("archive-shelf", 4.59, 1.62, 1.89), ("draped-display", 6, 1.85, 0.97))),
        ((8, 2, 3, 2), (("display-case", 8.74, 2.08, 1.63), ("ceramic-urn", 10.04, 3, 0.68))),
        ((2, 4, 3, 2), (("draped-display", 2.35, 4.62, 1.25), ("archive-shelf", 3.65, 5.02, 1.42))),
        ((8, 5, 3, 2), (("archive-shelf", 9.51, 5.04, 1.73), ("storage-trunk", 8.51, 6.04, 1.03))),
        ((12, 3, 2, 1), (("bust", 12.99, 3, 0.68),)),
        ((14, 4, 1, 1), (("ceramic-urn", 14, 4, 0.66),)),
    ),
    "지상 실험실": (
        ((5, 0, 8, 2), (
            ("scope-console", 5.74, 0.87, 1.71), ("monitor-speaker", 7, 0.94, 0.68),
            ("acoustic-dish", 8.43, 0.82, 1.51), ("monitor-speaker", 9.61, 0.94, 0.69),
            ("sample-chamber", 11.03, 0.86, 1.02), ("monitor-speaker", 12.06, 0.97, 0.66),
        )),
        ((5, 3, 6, 2), (
            ("sample-chamber", 5.42, 3.44, 1.08), ("monitor-speaker", 6.53, 3.56, 0.71),
            ("scope-console", 8.15, 3.51, 1.72), ("acoustic-dish", 9.91, 3.56, 1.43),
        )),
        ((7, 6, 3, 2), (("monitor-speaker", 7.21, 6.95, 0.62), ("acoustic-dish", 8.10, 6.04, 1.29))),
        ((7, 9, 4, 2), (
            ("scope-console", 7.72, 9.61, 1.74), ("sample-chamber", 9.35, 9.6, 1.05),
            ("monitor-speaker", 10.23, 9.73, 0.58),
        )),
        ((16, 3, 2, 1), (("scope-console", 16.43, 3, 1.16), ("monitor-speaker", 17.26, 3, 0.52))),
        ((16, 6, 2, 1), (("acoustic-dish", 16.52, 6, 1.0),)),
        ((16, 9, 2, 1), (("scope-console", 16.51, 9, 1.26),)),
    ),
    "지하 실험실": (
        ((4, 1, 3, 2), (("sample-chamber", 5.2, 1.53, 1.13), ("monitor-speaker", 6.17, 1.71, 0.68))),
        ((8, 2, 3, 2), (("acoustic-dish", 9.15, 2.54, 1.53), ("monitor-speaker", 8.11, 2.82, 0.68))),
        ((4, 4, 3, 2), (("scope-console", 4.8, 4.61, 1.67), ("monitor-speaker", 6.06, 4.78, 0.69))),
        ((8, 5, 3, 2), (("scope-console", 9.5, 5.12, 1.6), ("sample-chamber", 9.72, 6.03, 0.73))),
        ((13, 3, 2, 1), (("sample-chamber", 13.52, 3, 0.71), ("monitor-speaker", 14.22, 3, 0.52))),
        ((14, 5, 1, 1), (("monitor-speaker", 14, 5, 0.61),)),
    ),
    "지상 분류장": (
        ((3, 0, 6, 2), (
            ("dock-shutter", 3.51, 0.82, 1.93), ("dock-shutter", 5.5, 0.82, 1.93),
            ("dock-shutter", 7.49, 0.82, 1.93),
        )),
        ((14, 4, 4, 1), (
            ("forklift", 15.16, 4, 2.07), ("oil-drum", 16.44, 4, 0.62), ("oil-drum", 17.14, 4, 0.66),
        )),
        ((18, 8, 1, 1), (("oil-drum", 17.89, 8, 0.63), ("oil-drum", 18.19, 8.08, 0.45))),
    ),
    "지하 하역장": (
        ((14, 3, 2, 1), (("oil-drum", 14.16, 3, 0.69), ("strapped-crate", 15, 3, 0.97))),
    ),
    "검사 통로": (
        ((3, 2, 2, 1), (("display-case", 3.5, 2, 1.65),)),
        ((9, 2, 3, 1), (("sample-chamber", 9.55, 2, 0.95), ("scope-console", 10.95, 2, 1.35))),
        ((13, 2, 3, 1), (("archive-shelf", 13.6, 2, 1.72), ("ceramic-urn", 14.94, 2, 0.66))),
        ((9, 4, 4, 1), (("monitor-speaker", 9.15, 4, 0.65), ("acoustic-dish", 10.58, 4, 1.75),
                        ("sample-chamber", 12.03, 4, 0.85))),
        ((4, 6, 4, 1), (("draped-display", 4.63, 6, 1.35), ("display-case", 6.35, 6, 1.62))),
        ((16, 6, 2, 1), (("storage-trunk", 16.5, 6, 1.43),)),
        ((3, 8, 5, 1), (("archive-shelf", 3.7, 8, 1.8), ("storage-trunk", 5.42, 8, 1.15),
                         ("display-case", 6.9, 8, 1.55))),
    ),
    "신호 관제 구역": (
        ((4, 4, 4, 1), (("scope-console", 4.45, 4, 1.5), ("monitor-speaker", 5.7, 4, 0.65),
                        ("scope-console", 6.78, 4, 1.34))),
        ((9, 4, 7, 1), (("archive-shelf", 9.55, 4, 1.65), ("scope-console", 11.4, 4, 1.72),
                        ("sample-chamber", 13, 4, 0.96), ("monitor-speaker", 14.16, 4, 0.7),
                        ("oil-drum", 15.1, 4, 0.68))),
        ((16, 1, 3, 2), (("acoustic-dish", 16.6, 1.3, 1.6), ("sample-chamber", 18, 1.83, 0.96))),
        ((19, 6, 3, 1), (("scope-console", 19.65, 6, 1.6), ("monitor-speaker", 21.05, 6, 0.68))),
        ((7, 7, 5, 1), (("wood-crate", 7.18, 7, 0.95), ("archive-shelf", 8.78, 7, 1.8),
                        ("storage-trunk", 10.57, 7, 1.15))),
        ((5, 11, 2, 1), (("strapped-crate", 5.03, 11, 0.92), ("oil-drum", 6.05, 11, 0.68))),
        ((11, 10, 4, 1), (("archive-shelf", 11.55, 10, 1.8), ("scope-console", 13.45, 10, 1.85))),
    ),
}

CRATE_SPRITES = ("wood-crate", "strapped-crate")


def bay_cells(bounds):
    left, top, width, height = bounds
    return ((col, row) for row in range(top, top + height) for col in range(left, left + width))


def draw_clip(image, region, x, y, width, height):
    left, top, source_width, source_height = region
    image.clip_draw(
        left, image.h - top - source_height, source_width, source_height,
        x, y, width, height,
    )


class StageArt:
    def __init__(self):
        object_names = {*CRATE_SPRITES, *(stage["exit"] for stage in STAGE_ART.values())}
        object_names.update(name for bays in SCENERY.values() for _, objects in bays for name, *_ in objects)
        self.objects = {name: pico.load_image(str(ART_ROOT / "objects" / f"{name}.png"))
                        for name in sorted(object_names)}
        self.materials = pico.load_image(str(ART_ROOT / "floor-materials.png"))

    def draw_object(self, name, x, y, width):
        sprite = self.objects[name]
        sprite.draw(x, y, width, round(width * sprite.h / sprite.w))

    def draw_map(self, stage, area, tile_map, cell_position, size):
        design = STAGE_ART[stage]
        dark, wall, edge, _ = design["palette"]
        material_top = design["materials"] * MATERIAL_ROW
        wall_top = tuple(channel + 12 for channel in wall)
        bays = tuple((bounds, objects) for bounds, objects in SCENERY.get(area, ())
                     if all(tile_map.tile(cell) in "#CV" for cell in bay_cells(bounds))
                     and bounds[0] + bounds[2] <= tile_map.width
                     and bounds[1] + bounds[3] <= tile_map.height)
        fixture_floor = {cell for bounds, _ in bays for cell in bay_cells(bounds)}
        walls = {(col, row) for row, cells in enumerate(tile_map.tiles)
                 for col, tile in enumerate(cells) if tile == "#" and (col, row) not in fixture_floor}
        objects = [(name, x, y, width) for _, props in bays for name, x, y, width in props]
        for row, cells in enumerate(tile_map.tiles):
            for col, tile in enumerate(cells):
                cell = (col, row)
                x, y = cell_position(cell)
                if cell in walls:
                    lamp = design["lamp"] if row + 1 < tile_map.height else None
                    self.draw_wall(walls, cell, x, y, size, dark, wall, edge, wall_top, lamp)
                    continue

                self.draw_floor(col, row, x, y, size, material_top)
                if tile == "~":
                    self.draw_carpet(tile_map, col, row, x, y, size, material_top + MATERIAL_SIZE)
                elif (tile == "." and row % 3 == 1 and col % 5 == 2
                      and (col, row - 1) in walls):
                    self.draw_floor_grate(x + size // 2, y + size - 8, dark, wall_top)
                self.draw_floor_shadows(walls, col, row, x, y, size)
                if cell in fixture_floor:
                    self.draw_platform_edge(tile_map, cell, x, y, size, dark, edge)
                elif tile == "C":
                    variant = (col * 3 + row) % 5
                    crate = CRATE_SPRITES[0 if variant < 3 else 1]
                    offset = (variant - 2) * 0.02
                    objects.append((crate, col + offset, row - offset, 0.97 + abs(offset)))

        for name, col, row, width in sorted(objects, key=lambda prop: prop[2]):
            x, y = cell_position((col, row))
            self.draw_object(name, x + size / 2, y + size / 2, round(width * size))

    def draw_wall(self, walls, cell, x, y, size, dark, wall, edge, wall_top, lamp):
        col, row = cell
        right, top = x + size - 1, y + size - 1
        pico.draw_rectangle(x, y, right, top, *wall, filled=True)
        if (col, row - 1) not in walls:
            pico.draw_line(x, top, right, top, *wall_top)
            pico.draw_line(x, top - 1, right, top - 1, *dark)
        if (col, row + 1) not in walls:
            face = y + size // 4
            pico.draw_rectangle(x, y, right, face, *dark, filled=True)
            pico.draw_line(x, face, right, face, *edge)
            pico.draw_line(x, face + 1, right, face + 1, *wall_top)
            pico.draw_line(x, y + 2, right, y + 2, *wall)
            if lamp is not None and (col + 3 * row) % 6 == 0:
                self.draw_wall_light(x + size // 2, y + size // 8, lamp)
        if (col + 1, row) not in walls:
            pico.draw_line(right, y, right, top, *edge)
        if (col - 1, row) not in walls:
            pico.draw_line(x, y, x, top, *edge)

    def draw_platform_edge(self, tile_map, cell, x, y, size, dark, edge):
        col, row = cell
        right, top = x + size - 1, y + size - 1
        # 좁은 턱만 두어 전시 공간과 실제 이동 통로가 구분된다.
        sides = (
            ((col, row - 1), (x, top, right, top), (x, top - 1, right, top - 1)),
            ((col - 1, row), (x, y, x, top), (x + 1, y, x + 1, top)),
            ((col + 1, row), (right, y, right, top), (right - 1, y, right - 1, top)),
            ((col, row + 1), (x, y, right, y), (x, y + 1, right, y + 1)),
        )
        for neighbor, outline, bevel in sides:
            if tile_map.tile(neighbor) not in "#CVG":
                pico.draw_line(*outline, *dark)
                pico.draw_line(*bevel, *edge)
        if row == 0:
            pico.draw_rectangle(x, top - 4, right, top, *dark, filled=True)
            pico.draw_line(x, top - 4, right, top - 4, *edge)

    def draw_floor(self, col, row, x, y, size, material_top):
        index = (col * 17 + row * 31 + col * row * 3 + (col // 3) * 5) % FLOOR_VARIANTS
        region = (index * MATERIAL_SIZE, material_top, MATERIAL_SIZE, MATERIAL_SIZE)
        draw_clip(self.materials, region, x + size / 2, y + size / 2, size, size)

    def draw_floor_shadows(self, walls, col, row, x, y, size):
        for side, (dx, dy) in enumerate(SHADOW_SIDES):
            if (col + dx, row + dy) in walls:
                region = (side * MATERIAL_SIZE, SHADOW_ROW, MATERIAL_SIZE, MATERIAL_SIZE)
                draw_clip(self.materials, region, x + size / 2, y + size / 2, size, size)

    def draw_wall_light(self, x, y, color):
        glow = tuple(channel * 2 // 5 for channel in color)
        pico.draw_rectangle(x - 9, y - 3, x + 9, y + 3, *glow, filled=True)
        pico.draw_rectangle(x - 7, y - 1, x + 7, y + 1, *color, filled=True)
        pico.draw_line(x - 5, y + 1, x + 5, y + 1, 252, 247, 213)

    def draw_floor_grate(self, x, y, dark, rim):
        pico.draw_rectangle(x - 8, y - 4, x + 8, y + 4, *dark, filled=True)
        pico.draw_rectangle(x - 8, y - 4, x + 8, y + 4, *rim)
        for offset in range(-5, 6, 3):
            pico.draw_line(x + offset, y - 2, x + offset, y + 2, *rim)

    def draw_carpet(self, tile_map, col, row, x, y, size, material_top):
        half = size // 2
        for corner, (dx, dy) in enumerate(CARPET_CORNERS):
            horizontal = tile_map.tile((col + dx, row)) == "~"
            vertical = tile_map.tile((col, row + dy)) == "~"
            shape = int(horizontal) + 2 * int(vertical)
            # 두 변이 이어져도 대각선 칸이 비어 있으면 안쪽 모서리가 드러난다.
            if shape == 3 and tile_map.tile((col + dx, row + dy)) != "~":
                shape = 4
            atlas_x = (shape * len(CARPET_CORNERS) + corner) * MATERIAL_HALF
            region = (atlas_x, material_top, MATERIAL_HALF, MATERIAL_HALF)
            left = x if dx < 0 else x + half
            bottom = y + half if dy < 0 else y
            width = half if dx < 0 else size - half
            height = size - half if dy < 0 else half
            draw_clip(self.materials, region, left + width / 2, bottom + height / 2, width, height)

    def draw_exit(self, stage, x, y, size):
        design = STAGE_ART.get(stage)
        if design is None:
            return False
        self.draw_object(design["exit"], x, y, size)
        return True
