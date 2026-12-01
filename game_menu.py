import os
from math import sin
from pathlib import Path
from textwrap import wrap

import pico2d as pico
from pico2d import pico2d as canvas

from animation import Actor, FRAME_COUNT
from game import (
    ABSORPTION_PATCH, ECHO_PLACEMENT_RANGE, FEATHER_SHOES, MAINTENANCE_DISGUISE,
    RECORDING_REEL, SOLID_TILES,
)
from stage_art import STAGE_ART
from stage_entry_art import draw_stage_entry_art


PAUSE_OPTIONS = ("계속하기", "조작법", "다시 시작", "타이틀로 돌아가기")
CONTROL_GROUPS = (
    ("이동과 진행", (
        ("WASD / 방향키", "한 칸 이동"),
        ("Space", "한 턴 대기"),
        ("F", "메모 읽기 / 서랍 열기 / 구역 이동"),
        ("Enter", "탈출 후 다음 스테이지로 진행"),
        ("Esc", "일시정지"),
        ("R", "현재 배치로 재시작"),
        ("T", "브리핑·첫 턴 전·결과에서 배치 변경"),
        ("H", "1스테이지 가이드 표시 전환"),
        ("1–5 / 6", "스테이지 / 테스트 맵 바로 가기"),
    )),
    ("발자국과 장비", (
        ("Q", "발자국 녹음 시작 / 종료"),
        ("E", "재생 위치 선택"),
        ("방향키 / Enter", "재생 시작점 이동 / 확정"),
        ("E / Esc", "재생 위치 선택 취소"),
        ("Z", "깃털 신발 사용 예약"),
        ("C", "정비 로봇 분장 사용 예약"),
        ("X", "현재 칸에 흡음 패치 설치"),
    )),
)
DEMO_CONTROLS = (("이동과 진행", (
    ("WASD / 방향키", "한 칸 이동"),
    ("Space", "한 턴 대기"),
    ("Esc", "일시정지"),
    ("R", "재시작"),
)),)
GOLD = (230, 189, 121)
CLEAR_CHIME = 0.76
CLEAR_DURATION = 1.85
GRADE_COLORS = {
    "S": (247, 207, 116),
    "A": (135, 226, 194),
    "B": (156, 195, 243),
    "C": (189, 198, 215),
}
GRADE_REACTIONS = {
    "S": "멋진 잠입!",
    "A": "깔끔한 탈출!",
    "B": "임무 완료!",
    "C": "다시 해볼까요?",
}
ITEM_GUIDES = {
    FEATHER_SHOES: (
        "깃털 신발", "Z", "이동하거나 대기하기 전에 사용을 예약합니다.",
        "발소리를 3턴간 없앱니다. 시야에 들어가면 경비가 볼 수 있습니다.",
    ),
    MAINTENANCE_DISGUISE: (
        "정비 로봇 분장", "C", "예약한 뒤 시야 밖에서 이동하거나 대기해 착용합니다.",
        "3턴간 새 시각 탐지를 막습니다. 발소리와 이미 시작된 추적은 남습니다.",
    ),
    ABSORPTION_PATCH: (
        "흡음 패치 2장", "X", "일반 바닥에 서서 현재 칸에 한 장을 붙입니다.",
        "붙인 칸은 스테이지를 다시 시작할 때까지 발소리가 나지 않습니다.",
    ),
    RECORDING_REEL: (
        "확장 릴", "Q", "릴은 획득 즉시 장착됩니다.",
        "한 번에 녹음할 수 있는 발자국 수가 한 걸음 늘어납니다.",
    ),
}


def draw_s_grade_glow(left, bottom, right, top, elapsed):
    pulse = (1 + sin(elapsed * 3.2)) / 2
    for inset, strength in ((5, 0.30), (3, 0.52), (1, 0.77)):
        brightness = strength * (0.60 + 0.40 * pulse)
        color = tuple(round(base + (gold - base) * brightness)
                      for base, gold in zip((29, 40, 52), GRADE_COLORS["S"]))
        pico.draw_rectangle(left - inset, bottom - inset, right + inset, top + inset, *color)
    for x, y, size in ((left + 9, top - 9, 2 + round(pulse * 3)),
                       (right - 8, bottom + 8, 2 + round((1 - pulse) * 3))):
        pico.draw_line(x - size, y, x + size, y, *GRADE_COLORS["S"])
        pico.draw_line(x, y - size, x, y + size, *GRADE_COLORS["S"])


class MenuView:
    def __init__(self, title_path):
        self.title_image = pico.load_image(str(title_path))
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        bold_font = str(fonts / "malgunbd.ttf")
        self.heading = pico.load_font(bold_font, 41)
        self.option = pico.load_font(bold_font, 18)
        self.caption = pico.load_font(str(fonts / "malgun.ttf"), 13)

    def draw_title(self):
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        pico.draw_rectangle(0, 0, width - 1, height - 1, 8, 13, 23, filled=True)
        scale = min(width / self.title_image.w, height / self.title_image.h)
        self.title_image.draw(width / 2, height / 2, round(self.title_image.w * scale),
                             round(self.title_image.h * scale))

    def draw_stage_clear(self, game, elapsed, view):
        self.dim_board()
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        left, right = width // 2 - 330, width // 2 + 330
        bottom, top = height // 2 - 151, height // 2 + 151
        dark, wall, edge, accent = STAGE_ART[game.name]["palette"]
        floor = bottom + 60
        pico.draw_rectangle(left, bottom, right, top, *dark, filled=True)
        pico.draw_rectangle(left, floor - 23, right, floor + 113, *wall, filled=True)
        for x in range(left + 40, right, 112):
            pico.draw_line(x, floor, x, floor + 108, *dark)
        pico.draw_line(left, floor - 23, right, floor - 23, *edge)
        pico.draw_line(left, floor, right, floor, *edge)

        door_x = right - 105
        view.art.draw_exit(game.name, door_x, floor + 48, 114)
        approach = min(1, elapsed / 0.68)
        leave = min(1, max(0, (elapsed - 1.15) / 0.54))
        player_x = left + 90 + 224 * approach + (door_x - left - 314) * leave
        if leave < 1:
            walking = approach < 1 or leave > 0
            frame = int(elapsed / 0.10) % FRAME_COUNT if walking else None
            facing = (1, 0) if walking else (0, 1)
            pico.draw_rectangle(player_x - 25, floor - 9, player_x + 25, floor - 3, *dark, filled=True)
            view.sprites.player(Actor((0, 0), facing, frame), player_x, floor + 29, 118)
            lift = min(1, max(0, (elapsed - 0.68) / 0.16)) * (1 - leave)
            bottle_x, bottle_y = player_x + 34, floor + 28 + 42 * lift
            if lift > 0:
                for scale in (1.4, 2):
                    radius = round(scale * (11 + 8 * lift))
                    pico.draw_circle(bottle_x, bottle_y, radius, *edge)
            view.sprites.images["sound-bottle"].draw(bottle_x, bottle_y, 32, 35)
        pico.draw_rectangle(left, bottom, right, top, *accent)
        self.caption.draw(left + 26, top - 25, game.name, accent)
        self.heading.draw(left + 23, top - 66, "탈출 성공", (246, 245, 239))
        self.caption.draw(right - 141, bottom + 19, "Space  건너뛰기", (214, 227, 229))

    def draw_stage_entry(self, game, previous, number, elapsed, view):
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        pico.draw_rectangle(0, 0, width - 1, height - 1, 9, 15, 25, filled=True)
        left = max(28, (width - 812) // 2)
        right = width - left
        slide = round(20 * (1 - min(1, elapsed / 0.38)) ** 3)
        center = height // 2 - slide
        top, bottom = center + 260, center - 260
        x = left + 25
        pico.draw_rectangle(left, bottom, right, top, 18, 29, 43, filled=True)
        scene_bottom = top - 209
        accent = draw_stage_entry_art(game.name, view.art, left, right, scene_bottom, top - 44, elapsed)
        pico.draw_rectangle(left, bottom, right, top, 70, 91, 109)
        pico.draw_rectangle(left, top - 44, right, top, 27, 41, 55, filled=True)
        pico.draw_line(left, top, right, top, *accent)
        self.caption.draw(x, top - 22, f"{previous.name} 탈출 성공", (207, 225, 231))
        grade = previous.clear_grade
        score = f"{grade}등급   /   {previous.turn}턴" if grade else f"{previous.turn}턴"
        grade_color = GRADE_COLORS.get(grade, GOLD)
        if grade is not None:
            self.option.draw(x + 254, top - 22, GRADE_REACTIONS[grade], grade_color)
        if grade == "S":
            pico.draw_rectangle(right - 170, top - 37, right - 14, top - 7, 51, 43, 31, filled=True)
            draw_s_grade_glow(right - 170, top - 37, right - 14, top - 7, elapsed)
        self.option.draw(right - 154, top - 22, score, grade_color)
        self.caption.draw(x, top - 95, f"다음 구역   /   스테이지 {number:02}", accent)
        self.heading.draw(x - 2, top - 137, game.name, (246, 245, 239))
        pico.draw_line(left, scene_bottom, right, scene_bottom, 62, 81, 99)

        map_left = right - 307
        self.caption.draw(x, scene_bottom - 23, "감지된 경비", (157, 189, 198))
        self.draw_guard_cards(game.guards, x, map_left - 18, scene_bottom - 38, elapsed, view.sprites)
        if game.entry_warning:
            self.caption.draw(x, scene_bottom - 150, game.entry_warning, (252, 216, 151))
        self.option.draw(x, scene_bottom - 187, "잠입 단서", (181, 216, 220))
        line = ""
        y = scene_bottom - 213
        for word in game.entry_hint.split():
            candidate = f"{line} {word}".strip()
            if line and len(candidate) * 12 > map_left - x - 18:
                self.caption.draw(x, y, line, (205, 219, 229))
                line, y = word, y - 18
            else:
                line = candidate
        self.caption.draw(x, y, line, (205, 219, 229))
        progress = min(1, max(0, (elapsed - 0.30) / 0.92))
        self.draw_stage_map(game, map_left, scene_bottom - 38, progress, accent)
        pico.draw_line(x, bottom + 50, right - 25, bottom + 50, 62, 81, 99)
        if grade == "C":
            self.caption.draw(x, bottom + 24, "R  이전 스테이지 재도전", grade_color)
        if game.can_change_layout:
            layout_label = f"T  배치 {game.layout_number}/2   ·   S {game.grade_limits[0][1]}턴 이하"
            self.caption.draw(x + 245, bottom + 24, layout_label, (207, 225, 231))
        pico.draw_rectangle(right - 214, bottom + 9, right - 25, bottom + 40, *accent, filled=True)
        self.caption.draw(right - 191, bottom + 24, "ENTER / SPACE  진입", (12, 24, 34))

    def draw_guard_cards(self, guards, left, right, top, elapsed, sprites):
        profiles = (
            ("hearing", "청각형", "발소리 추적", (241, 179, 108)),
            ("visual", "시각형", "정면 시야 탐지", (157, 205, 249)),
            ("hybrid", "복합형", "시야와 발소리", (200, 156, 248)),
        )
        visible_profiles = [(kind, name, behavior, color, count) for kind, name, behavior, color in profiles
                            if (count := sum(guard.kind == kind for guard in guards))]
        if not visible_profiles:
            return
        card_width = min(228, (right - left + 10) // len(visible_profiles) - 10)
        compact = len(visible_profiles) > 2
        icon_x, icon_size, text_x = (25, 48, 48) if compact else (41, 71, 79)
        for index, (asset, name, behavior, color, count) in enumerate(visible_profiles):
            time = elapsed - 0.1 - index * 0.15
            if time < 0:
                continue
            reveal = min(1, time / 0.3)
            y = top - round(12 * (1 - reveal) ** 2)
            x = left + index * (card_width + 10)
            pico.draw_rectangle(x, y - 88, x + card_width, y, 13, 24, 37, filled=True)
            pico.draw_rectangle(x, y - 88, x + card_width, y, 63, 85, 103)
            pico.draw_line(x, y, x + round(card_width * reveal), y, *color)
            if reveal < 1:
                sprites.frame(f"{asset}-guard-walk", x + icon_x, y - 44, icon_size, min(3, int(reveal * 4)))
            else:
                sprites.frame(f"{asset}-guard-idle", x + icon_x, y - 44, icon_size)
            label_font = self.caption if compact else self.option
            label_font.draw(x + text_x, y - 33, f"{name} {count}대", color)
            self.caption.draw(x + text_x, y - 60, behavior, (181, 199, 214))

    def draw_stage_map(self, game, left, top, progress, accent):
        width, height = 282, 204
        right = left + width
        self.caption.draw(left, top + 15, "지상 배치도" if len(game.areas) > 1 else "구역 배치도", (157, 189, 198))
        pico.draw_rectangle(left, top - height, right, top, 11, 22, 34, filled=True)
        pico.draw_rectangle(left, top - height, right, top, 62, 88, 99)
        tile_map = game.map
        step = min((width - 22) // tile_map.width, (height - 18) // tile_map.height)
        grid_width = tile_map.width * step
        grid_left = left + (width - grid_width) // 2
        grid_top = top - (height - tile_map.height * step) // 2
        scan_x = grid_left + round(grid_width * progress)
        for row, tiles in enumerate(tile_map.tiles):
            y = grid_top - (row + 1) * step
            for col, tile in enumerate(tiles):
                if tile in SOLID_TILES:
                    continue
                x = grid_left + col * step
                color = (24, 47, 58)
                if x < scan_x:
                    color = (156, 196, 182) if tile == "~" else (73, 128, 138)
                pico.draw_rectangle(x, y, x + step - 2, y + step - 2, *color, filled=True)
                if (col, row) == game.start and progress == 1:
                    pico.draw_rectangle(x - 1, y - 1, x + step - 1, y + step - 1, *accent)
        if progress < 1:
            pico.draw_line(scan_x, top - height + 7, scan_x, top - 7, *accent)
        pico.draw_line(left, top - height, left + round(width * progress), top - height, *accent)

    def dim_board(self):
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        # Pico2D는 기본적으로 사각형의 알파를 혼합하지 않는다.
        pico.SDL_SetRenderDrawBlendMode(canvas.renderer, pico.SDL_BLENDMODE_BLEND)
        try:
            pico.draw_rectangle(0, 0, width - 1, height - 1, 7, 13, 23, 178, filled=True)
        finally:
            pico.SDL_SetRenderDrawBlendMode(canvas.renderer, pico.SDL_BLENDMODE_NONE)

    def draw_cabinet_note(self, text):
        self.dim_board()
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        left, right = width // 2 - 310, width // 2 + 310
        bottom, top = height // 2 - 102, height // 2 + 102
        x = left + 26
        pico.draw_rectangle(left, bottom, right, top, 36, 29, 28, filled=True)
        pico.draw_rectangle(left, bottom, right, top, 178, 137, 86)
        pico.draw_line(left, top, right, top, *GOLD)
        self.heading.draw(x - 2, top - 44, "서랍 속 메모", (250, 232, 195))
        for index, line in enumerate(wrap(text, width=34)):
            self.option.draw(x, top - 92 - index * 27, line, (239, 215, 172))
        pico.draw_line(x, bottom + 45, right - 26, bottom + 45, 96, 75, 52)
        self.caption.draw(x, bottom + 23, "ENTER / SPACE  계속", (243, 224, 194))

    def draw_item_guide(self, item, sprites):
        title, key, instruction, effect = ITEM_GUIDES[item]
        self.dim_board()
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        left, right = width // 2 - 290, width // 2 + 290
        bottom, top = height // 2 - 130, height // 2 + 130
        x = left + 26
        pico.draw_rectangle(left, bottom, right, top, 18, 29, 43, filled=True)
        pico.draw_rectangle(left, bottom, right, top, 70, 108, 112)
        pico.draw_line(left, top, right, top, 126, 219, 195)
        self.caption.draw(x, top - 28, "장비 획득", (126, 219, 195))
        self.heading.draw(x - 2, top - 65, title, (246, 245, 239))
        sprites.draw_item(item, right - 67, top - 55, 82)
        pico.draw_rectangle(x, top - 135, x + 29, top - 105, 45, 80, 82, filled=True)
        self.option.draw(x + 9, top - 120, key, (211, 249, 232))
        self.option.draw(x + 42, top - 120, instruction, (226, 238, 237))
        self.caption.draw(x, top - 162, effect, (162, 192, 202))
        pico.draw_line(x, bottom + 50, right - 26, bottom + 50, 62, 81, 99)
        self.caption.draw(x, bottom + 25, "ENTER / SPACE  계속", (244, 245, 238))

    def draw_recording_guide(self, limit, sprites):
        self.dim_board()
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        left, right = width // 2 - 371, width // 2 + 371
        bottom, top = height // 2 - 182, height // 2 + 182
        accent = (193, 168, 248)
        ink = (235, 234, 248)
        x = left + 26
        pico.draw_rectangle(left, bottom, right, top, 18, 27, 43, filled=True)
        pico.draw_rectangle(left, bottom, right, top, 83, 80, 125)
        pico.draw_line(left, top, right, top, *accent)
        self.heading.draw(x - 2, top - 44, "발자국 녹음과 재생", ink)
        self.caption.draw(x, top - 81, "저장한 발자국을 다른 곳에서 재생해 청각형 경비를 유인하세요.", (185, 198, 218))

        steps = (
            ("Q", "녹음을 켜고 이동", f"최대 {limit}걸음. Q를 다시 누르거나 한도에 닿으면 녹음이 끝나요."),
            ("E", "재생 위치 선택", f"방향키로 통로를 따라 최대 {ECHO_PLACEMENT_RANGE}칸 안에서 시작점을 골라요."),
            ("Enter", "확정하면 첫 가짜 발소리", "이동하거나 대기할 때마다 다음 가짜 발소리가 이어져요."),
        )
        for index, (key, title, body) in enumerate(steps):
            y = top - 124 - index * 57
            pico.draw_rectangle(x, y - 12, x + 56, y + 12, 52, 42, 82, filled=True)
            self.caption.draw(x + (10 if key == "Enter" else 22), y, key, accent)
            self.option.draw(x + 67, y, title, ink)
            self.caption.draw(x + 67, y - 22, body, (181, 194, 216))

        example_x, example_y = right - 210, top - 257
        self.draw_recording_example(example_x, example_y, sprites)
        pico.draw_line(x, bottom + 52, right - 26, bottom + 52, 61, 71, 95)
        self.caption.draw(x, bottom + 26, "벽에 막힌 이동과 대기는 녹음되지 않아요.", (181, 194, 216))
        self.caption.draw(right - 162, bottom + 26, "ENTER / SPACE  계속", ink)

    def draw_recording_example(self, x, y, sprites):
        size = 47
        path = (148, 125, 217)
        sound = (129, 226, 245)
        self.caption.draw(x, y + 121, "예시   → ↑   ·   2턴 재생", (208, 195, 243))
        for row in range(2):
            for col in range(3):
                left, bottom = x + col * size, y + row * size
                pico.draw_rectangle(left, bottom, left + size - 2, bottom + size - 2,
                                    31, 44, 63, filled=True)
        start_x, next_x, base_y = x + size * 1.5 - 1, x + size * 2.5 - 1, y + size / 2 - 1
        for cx, cy, color in ((start_x, base_y, path), (next_x, base_y, sound), (next_x, base_y + size, sound)):
            pico.draw_rectangle(cx - 20, cy - 20, cx + 20, cy + 20, *color)
        pico.draw_line(start_x + 15, base_y, next_x - 13, base_y, *path)
        pico.draw_line(next_x, base_y + 14, next_x, base_y + size - 14, *path)
        sprites.player(Actor((0, 0), (1, 0)), x + size / 2, base_y, 43)
        self.caption.draw(start_x - 12, base_y, "시작", path)
        for index, (step_y, direction) in enumerate(((base_y, (1, 0)), (base_y + size, (0, -1))), start=1):
            sprites.draw_footprint(next_x - 2, step_y + 1, 34, sound, direction)
            self.caption.draw(next_x + 11, step_y - 10, str(index), sound)
        self.caption.draw(x, y - 19, "① 확정한 턴   ② 다음 턴", sound)

    def draw_pause(self, location, selected):
        self.dim_board()
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        left, right = width // 2 - 176, width // 2 + 176
        bottom, top = height // 2 - 190, height // 2 + 190
        pico.draw_rectangle(left - 5, bottom - 5, right + 5, top + 5, 9, 15, 24, filled=True)
        pico.draw_rectangle(left, bottom, right, top, 18, 29, 43, filled=True)
        pico.draw_rectangle(left, bottom, right, top, 97, 121, 117)
        pico.draw_rectangle(left, top - 2, right, top, *GOLD, filled=True)
        x = left + 26
        self.heading.draw(x, top - 51, "일시정지", (245, 245, 239))
        self.caption.draw(x, top - 87, location, (165, 184, 186))

        for index, label in enumerate(PAUSE_OPTIONS):
            y = top - 140 - index * 50
            active = index == selected
            shade = GOLD if active else (27, 39, 52)
            border = (247, 219, 156) if active else (61, 77, 87)
            ink = (32, 36, 40) if active else (220, 230, 226)
            pico.draw_rectangle(x, y - 22, right - 26, y + 22, *shade, filled=True)
            pico.draw_rectangle(x, y - 22, right - 26, y + 22, *border)
            self.option.draw(x + (32 if active else 14), y, label, ink)
            if active:
                pico.draw_line(x + 14, y + 4, x + 20, y, *ink)
                pico.draw_line(x + 20, y, x + 14, y - 4, *ink)
                self.caption.draw(right - 80, y, "ENTER", ink)

        pico.draw_line(x, bottom + 49, right - 26, bottom + 49, 57, 75, 84)
        self.caption.draw(x, bottom + 26, "↑ ↓  선택", (165, 184, 186))
        self.caption.draw(right - 119, bottom + 26, "ESC  계속하기", (165, 184, 186))

    def draw_controls(self, week1_demo):
        self.dim_board()
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        half_width = min(384 if not week1_demo else 220, width // 2 - 28)
        half_height = 219 if not week1_demo else 147
        left, right = width // 2 - half_width, width // 2 + half_width
        bottom, top = height // 2 - half_height, height // 2 + half_height
        x = left + 26
        pico.draw_rectangle(left, bottom, right, top, 18, 29, 43, filled=True)
        pico.draw_rectangle(left, bottom, right, top, 97, 121, 117)
        pico.draw_rectangle(left, top - 2, right, top, *GOLD, filled=True)
        self.heading.draw(x, top - 43, "조작법", (245, 245, 239))
        pico.draw_line(x, top - 71, right - 26, top - 71, 57, 75, 84)

        groups = DEMO_CONTROLS if week1_demo else CONTROL_GROUPS
        for index, (heading, rows) in enumerate(groups):
            column = x + index * half_width
            self.option.draw(column, top - 99, heading, GOLD)
            for row, (key, action) in enumerate(rows):
                y = top - 131 - row * 29
                pico.draw_rectangle(column, y - 11, column + 104, y + 12, 32, 46, 59, filled=True)
                self.caption.draw(column + 8, y, key, (224, 236, 231))
                self.caption.draw(column + 115, y, action, (204, 216, 226))
        pico.draw_line(x, bottom + 52, right - 26, bottom + 52, 57, 75, 84)
        self.caption.draw(x, bottom + 25, "ESC / ENTER  메뉴로 돌아가기", (185, 204, 211))
