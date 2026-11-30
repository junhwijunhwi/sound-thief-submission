import os
from math import cos, sin, tau
from pathlib import Path

import pico2d as pico
from pico2d import pico2d as sdl

from animation import CAPTURE_TIME, PICKUP_TIME, frame_index
from basement_light import BasementLight
from game import (
    ABSORPTION_PATCH, BOTTLES, FEATHER_SHOES, HEARING_RANGE, MAINTENANCE_DISGUISE,
    PORTALS, TOOLS, VisualGuard,
)
from game_menu import GRADE_COLORS, GRADE_REACTIONS, draw_s_grade_glow
from stage_art import STAGE_ART, StageArt


ROOT = Path(__file__).resolve().parent
TILE_SIZE = 48
MARGIN = 28
MAP_BOTTOM = 110
MAP_TOP_MARGIN = 70
MAX_CANVAS_SIZE = (920, 710)
SPRITE_SIZE = 48
WAVE_POINTS = tuple((cos(tau * i / 96), sin(tau * i / 96)) for i in range(97))
GUIDE_COLOR = (130, 244, 216)
COLORS = {
    "#": (39, 49, 69),
    ".": (79, 90, 110),
    "~": (37, 101, 91),
    "E": (43, 105, 149),
    "B": (79, 90, 110),
    "C": (117, 79, 52),
}
TOOL_MARKS = {
    "L": ("확장 릴", (239, 188, 102)),
    "P": ("패치", (122, 229, 198)),
    "K": ("레버", (235, 169, 91)),
}
ITEM_MARKS = {
    FEATHER_SHOES: ("신발", (147, 231, 193)),
    MAINTENANCE_DISGUISE: ("분장", (178, 206, 248)),
    ABSORPTION_PATCH: TOOL_MARKS["P"],
}
CABINET_COLORS = {
    "야간 수장고": ((83, 56, 42), (139, 95, 61), (219, 173, 102)),
    "방음 실험실": ((42, 63, 79), (83, 118, 132), (132, 211, 211)),
    "화물 분류장": ((91, 60, 38), (151, 106, 62), (226, 166, 85)),
}


class Sprites:
    def __init__(self):
        names = (
            "player-idle", "player-walk-front", "player-walk-right", "player-walk-back",
            "hearing-guard-idle", "hearing-guard-walk", "hearing-guard-walk-back", "sound-bottle",
            "player-pickup", "hearing-guard-capture",
            "visual-guard-idle", "visual-guard-walk", "visual-guard-walk-back",
        )
        self.images = {
            name: pico.load_image(str(ROOT / "assets" / "sprites" / f"{name}.png"))
            for name in names
        }

    def frame(self, name, x, y, size, index=0, bottom=0, flip=False):
        self.images[name].clip_composite_draw(
            index * SPRITE_SIZE, bottom, SPRITE_SIZE, SPRITE_SIZE,
            0, "h" if flip else "", x, y, size, size,
        )

    def player(self, actor, x, y, size):
        horizontal, vertical = actor.facing
        index = actor.frame if actor.frame is not None else 1
        if vertical < 0:
            self.frame("player-walk-back", x, y, size, index)
        elif actor.frame is not None or not horizontal:
            direction = "right" if horizontal else "front"
            self.frame(f"player-walk-{direction}", x, y, size, index, flip=horizontal < 0)
        else:
            self.frame("player-idle", x, y, size, flip=horizontal < 0)

    def guard(self, actor, x, y, size, *, visual=False):
        prefix = "visual-guard" if visual else "hearing-guard"
        horizontal, vertical = actor.facing
        index = actor.frame if actor.frame is not None else 1
        if vertical < 0:
            self.frame(f"{prefix}-walk-back", x, y, size, index)
        elif actor.frame is None and horizontal:
            self.frame(f"{prefix}-idle", x, y, size, flip=horizontal < 0)
        else:
            self.frame(f"{prefix}-walk", x, y, size, index,
                       bottom=0 if horizontal else SPRITE_SIZE, flip=horizontal < 0)


class PlayView:
    def __init__(self):
        self.tile_size = TILE_SIZE
        self.map_top = MAP_BOTTOM
        self.map_left = MARGIN
        self.sprites = Sprites()
        self.art = StageArt()
        self.basement_light = BasementLight()
        font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "malgun.ttf"
        self.font = pico.load_font(str(font_path), 17)
        self.small_font = pico.load_font(str(font_path), 13)
        self.marker_font = pico.load_font(str(font_path), 11)
        self.title_font = pico.load_font(str(font_path), 28)

    def close(self):
        self.basement_light.close()

    def cell_position(self, cell):
        x, y = cell
        return self.map_left + x * self.tile_size, self.map_top - (y + 1) * self.tile_size

    def center(self, cell):
        x, y = self.cell_position(cell)
        return x + self.tile_size / 2, y + self.tile_size / 2

    def draw_exit(self, stage, cell):
        if self.art.draw_exit(stage, *self.center(cell), self.tile_size):
            return
        x, y = self.center(cell)
        pico.draw_rectangle(x - 15, y - 15, x + 15, y + 15, 32, 96, 165, filled=True)
        self.font.draw(x - 9, y, "출", (255, 255, 255))

    def draw_board(self, scene):
        game, animation = scene.game, scene.animation
        can_interact = game.result is None and not scene.placing_echo and animation is None
        clue_nearby = can_interact and game.can_read_clue()
        hatch_nearby = can_interact and game.can_reveal_hatch()
        on_stairs = game.at_open_portal
        selected = (game.nearby_container(scene.player.facing)
                    if can_interact and not (clue_nearby or hatch_nearby or on_stairs) else None)
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        board_height = height - MAP_BOTTOM - MAP_TOP_MARGIN
        self.tile_size = size = min(TILE_SIZE, (width - 2 * MARGIN) // game.map.width,
                                    board_height // game.map.height)
        map_width, map_height = game.map.width * size, game.map.height * size
        self.map_left = (width - map_width) // 2
        map_bottom = MAP_BOTTOM + (board_height - map_height) // 2
        self.map_top = map_bottom + map_height
        pico.draw_rectangle(
            0, 0, width - 1, height - 1, 12, 18, 28, filled=True,
        )
        pico.draw_rectangle(self.map_left - 3, map_bottom - 3,
                            self.map_left + map_width + 2, self.map_top + 2, 47, 58, 71)
        if game.name in STAGE_ART:
            self.art.draw_map(game.name, game.area.name, game.map, self.cell_position, size)
        else:
            for y, row in enumerate(game.map.tiles):
                for x, tile in enumerate(row):
                    left, bottom = self.cell_position((x, y))
                    pico.draw_rectangle(left, bottom, left + size - 2, bottom + size - 2,
                                        *COLORS.get(tile, COLORS["."]), filled=True)
        for y, row in enumerate(game.map.tiles):
            for x, tile in enumerate(row):
                cell = (x, y)
                if tile == "E":
                    self.draw_exit(game.name, cell)
                    if game.has_bottle:
                        left, bottom = self.cell_position(cell)
                        pico.draw_rectangle(left + 2, bottom + 2, left + size - 3, bottom + size - 3,
                                            98, 234, 188)
                elif tile in BOTTLES:
                    arriving = (animation is not None and animation.picked_up and cell == game.player
                                and scene.elapsed < animation.player.duration)
                    self.draw_bottle(cell, cell not in game.area.collected or arriving)
                elif tile in PORTALS:
                    self.draw_portal(cell, game.area.hatch_revealed, game.area_index, hatch_nearby,
                                     locked=game.portal_locked)
                elif tile in TOOLS and cell not in game.area.collected:
                    label, color = TOOL_MARKS[tile]
                    self.draw_marker(cell, label, color)
                elif tile == "G":
                    self.draw_gate(cell)
                elif tile == "V":
                    self.draw_container(game.name, cell, cell in game.area.opened_containers,
                                        cell == selected, game.area_index != 0)
                elif cell in game.area.patches:
                    self.draw_marker(cell, "무음", (123, 211, 176))
        for guard in game.guards:
            if isinstance(guard, VisualGuard):
                color = (249, 118, 111) if guard.last_seen is not None else (247, 203, 106)
                for cell in guard.sight(game.map):
                    x, y = self.cell_position(cell)
                    pico.draw_rectangle(x + 2, y + 2, x + size - 3, y + size - 3,
                                        *color, 55, filled=True)
                    pico.draw_rectangle(x + 2, y + 2, x + size - 3, y + size - 3, *color, 165)
        # Keep map prompts readable over the sight overlay.
        if game.area.clue_cell is not None:
            self.draw_clue(game.area.clue_cell, clue_nearby)
        for cell, item in game.area.items.items():
            if cell not in game.area.collected:
                label, color = ITEM_MARKS[item]
                self.draw_marker(cell, label, color)

    def draw_bottle(self, cell, visible):
        x, y = self.center(cell)
        pico.draw_rectangle(x - 16, y - 16, x + 16, y + 14, 29, 29, 37, filled=True)
        rim = (195, 148, 72) if visible else (100, 87, 67)
        pico.draw_rectangle(x - 14, y - 14, x + 14, y + 12, *rim)
        pico.draw_rectangle(x - 11, y - 15, x + 11, y - 10, 81, 61, 43, filled=True)
        pico.draw_line(x - 8, y - 10, x + 8, y - 10, *rim)
        if visible:
            self.sprites.images["sound-bottle"].draw(x, y + 2)

    def draw_marker(self, cell, label, color):
        x, y = self.center(cell)
        text_width = sum(3 if char == " " else 11 for char in label)
        half_width = (text_width + 5) // 2
        pico.draw_rectangle(x - half_width, y - 8, x + half_width, y + 8, 18, 28, 38, filled=True)
        pico.draw_rectangle(x - half_width, y - 8, x + half_width, y + 8, *color)
        self.marker_font.draw(x - text_width / 2, y, label, color)

    def draw_clue(self, cell, highlighted):
        x, y = self.center(cell)
        pico.draw_rectangle(x - 10, y - 13, x + 10, y + 10, 27, 30, 39, filled=True)
        pico.draw_rectangle(x - 10, y - 10, x + 8, y + 12, 224, 206, 160, filled=True)
        pico.draw_rectangle(x - 4, y + 9, x + 2, y + 13, 130, 114, 91, filled=True)
        pico.draw_line(x - 6, y - 8, x - 1, y - 8, 183, 114, 81)
        for offset in (-5, 0, 5):
            pico.draw_line(x - 6, y + offset, x + 4, y + offset, 112, 91, 64)
        if highlighted:
            self.small_font.draw(x - 17, y + 19, "F 메모", (255, 222, 151))

    def draw_portal(self, cell, revealed, underground, highlighted=False, *, locked=False):
        x, y = self.center(cell)
        if not revealed:
            pico.draw_line(x - 13, y - 3, x + 8, y + 6, 198, 165, 101)
            pico.draw_line(x - 9, y - 9, x + 11, y - 1, 198, 165, 101)
            if highlighted:
                pico.draw_rectangle(x - 17, y - 13, x + 17, y + 10, 255, 222, 151)
                self.small_font.draw(x - 17, y + 19, "F 조사", (255, 222, 151))
            return
        pico.draw_rectangle(x - 18, y - 18, x + 18, y + 18, 13, 24, 33, filled=True)
        frame_color = (177, 125, 69) if locked else (109, 177, 170)
        pico.draw_rectangle(x - 18, y - 18, x + 18, y + 18, *frame_color)
        pico.draw_line(x - 16, y + 16, x + 16, y + 16, 61, 98, 108)
        for step in range(4):
            half_width = 8 + 2 * step
            tread = y - 4 - step * 3
            pico.draw_line(x - half_width, tread, x + half_width, tread, 99, 151, 152)
        if locked:
            self.marker_font.draw(x - 15, y + 8, "F 잠김", (246, 197, 119))
        else:
            self.small_font.draw(x - 10, y + 8, "F ↑" if underground else "F ↓", (179, 245, 229))

    def draw_gate(self, cell):
        x, y = self.center(cell)
        pico.draw_rectangle(x - 18, y - 18, x + 18, y + 18, 41, 47, 58, filled=True)
        pico.draw_rectangle(x - 18, y - 18, x + 18, y + 18, 110, 122, 134)
        for offset in range(-13, 16, 5):
            pico.draw_line(x - 16, y + offset, x + 16, y + offset, 84, 94, 108)
            pico.draw_line(x - 16, y + offset - 1, x + 16, y + offset - 1, 27, 33, 43)
        for offset in range(-14, 15, 7):
            pico.draw_line(x + offset, y - 16, x + offset + 2, y - 13, 193, 139, 64)
        self.draw_marker(cell, "닫힘", (231, 186, 103))

    def draw_container(self, stage, cell, opened, selected, annex):
        x, y = self.center(cell)
        cabinet, lid, metal = CABINET_COLORS.get(stage, CABINET_COLORS["방음 실험실"])
        if stage == "화물 분류장" and not annex:
            cabinet, lid, metal = (60, 65, 75), (100, 106, 112), (230, 177, 106)
        shadow = (20, 24, 34)
        pico.draw_rectangle(x - 18, y - 17, x + 18, y + 15, *shadow, filled=True)
        pico.draw_rectangle(x - 16, y - 13, x + 16, y + 13, *cabinet, filled=True)
        pico.draw_rectangle(x - 16, y + 9, x + 16, y + 13, *lid, filled=True)
        pico.draw_line(x - 14, y + 12, x + 14, y + 12, *metal)
        pico.draw_line(x - 15, y - 13, x + 15, y - 13, *lid)
        for side in (-13, 13):
            pico.draw_rectangle(x + side - 1, y - 16, x + side + 1, y - 12, *lid, filled=True)
        if opened:
            pico.draw_rectangle(x - 13, y - 8, x + 13, y + 8, *shadow, filled=True)
            pico.draw_rectangle(x - 11, y - 5, x + 11, y + 6, *cabinet)
            pico.draw_rectangle(x - 15, y - 12, x + 15, y - 7, *lid, filled=True)
        elif stage == "화물 분류장" and annex:
            for plank in (-7, -1, 5):
                pico.draw_line(x - 14, y + plank, x + 14, y + plank, *shadow)
            pico.draw_line(x - 14, y - 10, x + 14, y + 7, *lid)
            pico.draw_line(x + 14, y - 10, x - 14, y + 7, *lid)
            pico.draw_rectangle(x - 4, y - 5, x + 4, y, *metal, filled=True)
        elif stage == "방음 실험실":
            pico.draw_rectangle(x - 12, y - 9, x + 12, y + 6, *shadow, filled=True)
            for panel in (-5, 3):
                pico.draw_rectangle(x - 10, y + panel - 3, x + 10, y + panel + 2, *lid)
                pico.draw_line(x - 4, y + panel, x + 2, y + panel, *metal)
            pico.draw_rectangle(x + 12, y + 2, x + 14, y + 4, *metal, filled=True)
        else:
            for panel in (-6, 4):
                pico.draw_rectangle(x - 13, y + panel - 4, x + 13, y + panel + 3, *lid)
                pico.draw_line(x - 4, y + panel, x + 4, y + panel, *metal)
        if selected:
            pico.draw_rectangle(x - 19, y - 18, x + 19, y + 18, *metal)
            pico.draw_rectangle(x - 7, y + 9, x + 7, y + 19, *shadow, filled=True)
            self.marker_font.draw(x - 3, y + 14, "F", metal)

    def draw_ring(self, x, y, radius, color, alpha):
        center_y = pico.get_canvas_height() - 1 - y
        points = (sdl.SDL_Point * len(WAVE_POINTS))(
            *(sdl.SDL_Point(round(x + u * radius), round(center_y + v * radius))
              for u, v in WAVE_POINTS)
        )
        sdl.SDL_SetRenderDrawColor(sdl.renderer, *color, alpha)
        sdl.SDL_RenderDrawLines(sdl.renderer, points, len(points))

    def draw_sound_wave(self, origin, area, color, elapsed):
        # 원은 최대 반경, 작은 점은 벽을 피해 실제로 소리가 닿은 칸이다.
        for cell in area:
            x, y = self.center(cell)
            pico.draw_circle(x, y, 2, *color, 155, filled=True)
        x, y = self.center(origin)
        radius = HEARING_RANGE * self.tile_size
        self.draw_ring(x, y, radius, color, 225)
        self.draw_ring(x, y, radius - 2, color, 91)
        if elapsed is not None and elapsed < 0.26:
            progress = elapsed / 0.26
            self.draw_ring(x, y, radius * (0.15 + 0.85 * progress), color,
                           round(182 * (1.0 - progress)))

    def draw_effects(self, scene, player, guards):
        game = scene.game
        width, height = game.map.width * self.tile_size, game.map.height * self.tile_size
        board = sdl.to_sdl_rect(self.map_left, self.map_top - height, width, height)
        if game.underground:
            self.basement_light.draw(game.map.width, game.map.height, board,
                                     player, guards, game.has_flashlight)
        sdl.SDL_RenderSetClipRect(sdl.renderer, board)
        try:
            if game.underground:
                for guard in guards:
                    self.basement_light.draw_guard_glow(*self.center(guard.cell), self.tile_size)
            elapsed = scene.elapsed if scene.animation is not None else None
            sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_BLEND)
            try:
                if game.sound_origin is not None:
                    self.draw_sound_wave(game.sound_origin, game.sound_area - game.echo_area,
                                         (196, 150, 252), elapsed)
                if game.echo_area:
                    self.draw_sound_wave(game.footsteps.last_echo, game.echo_area,
                                         (105, 234, 251), elapsed)
                guide = scene.guide_hint
                if guide is not None and guide.target is not None:
                    self.draw_guide_marker(guide.target, scene.guide_time)
            finally:
                sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_NONE)
            if game.footsteps is not None:
                self.draw_footsteps(scene)
        finally:
            sdl.SDL_RenderSetClipRect(sdl.renderer, None)

    def draw_footsteps(self, scene):
        game = scene.game
        footsteps = game.footsteps
        if scene.placing_echo:
            valid = game.can_place_echo(scene.echo_start)
            color = (214, 166, 255) if valid else (255, 117, 128)
            path = footsteps.preview(scene.echo_start)
            for start, end in zip(path, path[1:]):
                pico.draw_line(*self.center(start), *self.center(end), *color)
            for index, cell in enumerate(path):
                x, y = self.center(cell)
                pico.draw_rectangle(x - 13, y - 13, x + 13, y + 13, 28, 22, 43, filled=True)
                pico.draw_rectangle(x - 13, y - 13, x + 13, y + 13, *color)
                self.font.draw(x - 5, y, "◎" if index == 0 else str(index), color)
        elif game.echo_area:
            x, y = self.center(footsteps.last_echo)
            pico.draw_circle(x, y, 15, 118, 234, 241)
            self.font.draw(x - 7, y, "♪", (174, 250, 255))

    def draw_guide_marker(self, cell, now):
        x, y = self.center(cell)
        pulse = 0.5 + 0.5 * sin(now * 5.5)
        edge = self.tile_size / 2 - 3
        alpha = round(148 + pulse * 102)
        pico.draw_rectangle(x - edge, y - edge, x + edge, y + edge, *GUIDE_COLOR,
                            round(14 + pulse * 25), filled=True)
        for dx in (-1, 1):
            for dy in (-1, 1):
                cx, cy = x + edge * dx, y + edge * dy
                pico.draw_line(cx, cy, cx - 8 * dx, cy, *GUIDE_COLOR, alpha)
                pico.draw_line(cx, cy, cx, cy - 8 * dy, *GUIDE_COLOR, alpha)

        tip = y + edge + 4 + 6 * pulse
        pico.draw_line(x - 7, tip + 7, x, tip, 8, 25, 32)
        pico.draw_line(x + 7, tip + 7, x, tip, 8, 25, 32)
        pico.draw_line(x - 6, tip + 8, x, tip + 1, *GUIDE_COLOR, alpha)
        pico.draw_line(x + 6, tip + 8, x, tip + 1, *GUIDE_COLOR, alpha)

    def draw_guide_prompt(self, hint, now):
        left, y = MARGIN + 14, 53
        key_width = 17 + sum(4 if char == " " else 8 if char.isascii() else 14 for char in hint.keys)
        pressed = sin(now * 5.5) > 0.65
        bottom = y - (11 if pressed else 9)
        key_color = GUIDE_COLOR if pressed else (69, 150, 144)
        pico.draw_rectangle(left, bottom - 2, left + key_width, bottom + 18,
                            12, 23, 34, filled=True)
        pico.draw_rectangle(left, bottom, left + key_width, bottom + 19,
                            24, 56, 62, filled=True)
        pico.draw_rectangle(left, bottom, left + key_width, bottom + 19, *key_color)
        self.small_font.draw(left + 8, bottom + 10, hint.keys, (237, 253, 246))
        self.font.draw(left + key_width + 13, y, hint.text, (211, 239, 230))

    def draw_actors(self, scene):
        game, animation, elapsed = scene.game, scene.animation, scene.elapsed
        size = self.tile_size
        player, guards = scene.player, scene.guards
        pickup_frame = capture_frame = None
        if animation is not None:
            player = animation.player.pose(elapsed)
            guards = [walk.pose(elapsed - animation.guard_start) for walk in animation.guards]
            if animation.picked_up and animation.player.duration <= elapsed < animation.guard_start:
                pickup_frame = frame_index(elapsed - animation.player.duration, PICKUP_TIME)
            if animation.captured and elapsed >= animation.capture_start:
                capture_frame = frame_index(elapsed - animation.capture_start, CAPTURE_TIME)
        visible_player = player if game.result != "실패" or animation is not None else None
        self.draw_effects(scene, visible_player, guards)
        if game.result != "실패" or animation is not None:
            if pickup_frame is None:
                self.sprites.player(player, *self.center(player.cell), size)
            else:
                self.sprites.frame("player-pickup", *self.center(player.cell),
                                   size, pickup_frame, flip=player.facing[0] < 0)
            if game.disguise_turns:
                x, y = self.center(player.cell)
                pico.draw_rectangle(x - 7, y + 12, x + 7, y + 17, 114, 218, 199, filled=True)
        for index, guard in enumerate(guards):
            visual_guard = game.guards[index]
            visual = isinstance(visual_guard, VisualGuard)
            if capture_frame is None or game.captured_by != index or visual:
                self.sprites.guard(guard, *self.center(guard.cell), size, visual=visual)
                if len(guards) > 1:
                    x, y = self.center(guard.cell)
                    pico.draw_rectangle(x - 9, y - 19, x + 8, y - 9, 21, 24, 34, filled=True)
                    self.small_font.draw(x - 4, y - 15, str(index + 1), (255, 220, 153))
            else:
                flip = guard.facing[0] < 0
                if animation.guards[index].duration == 0:
                    flip = animation.player.start[0] < guard.cell[0]
                self.sprites.frame("hearing-guard-capture", *self.center(guard.cell), size, capture_frame, flip=flip)


    def draw_clear_summary(self, scene, grade):
        game = scene.game
        x = MARGIN + 14
        color = GRADE_COLORS[grade]
        pico.draw_rectangle(x, 22, x + 76, 87, 14, 23, 35, filled=True)
        if grade == "S":
            draw_s_grade_glow(x, 22, x + 76, 87, scene.guide_time)
        pico.draw_rectangle(x, 22, x + 76, 87, *color)
        self.title_font.draw(x + 29, 63, grade, color)
        self.marker_font.draw(x + 28, 35, "등급", color)

        text_x = x + 94
        self.font.draw(text_x, 75, f"탈출 성공   ·   {game.turn}턴", (249, 250, 252))
        self.font.draw(pico.get_canvas_width() - MARGIN - 155, 75, GRADE_REACTIONS[grade], color)
        thresholds = "   ·   ".join(f"{label} {limit}턴 이하" for label, limit in game.grade_limits)
        self.small_font.draw(text_x, 51, thresholds, (168, 192, 209))
        controls = "R  다시 시작"
        if scene.has_next_stage():
            controls += "     Enter  다음 구역 브리핑"
        if game.can_change_layout:
            controls += "     T  배치 변경"
        self.small_font.draw(text_x, 28, controls, (240, 242, 246))

    def draw_hud(self, scene):
        game, animation = scene.game, scene.animation
        right = pico.get_canvas_width() - MARGIN
        top = pico.get_canvas_height() - 12
        stage = STAGE_ART.get(game.name)
        accent = stage["palette"][-1] if stage else (105, 178, 173)
        pico.draw_rectangle(MARGIN, top - 53, right, top, 22, 29, 44, filled=True)
        pico.draw_rectangle(MARGIN, 12, right, 97, 22, 29, 44, filled=True)
        pico.draw_line(MARGIN, top - 53, right, top - 53, *accent)
        pico.draw_line(MARGIN, 97, right, 97, *accent)
        title = game.name if not game.area_index else f"{game.name} · {game.area.name}"
        self.title_font.draw(MARGIN + 14, top - 24, title, (249, 250, 252))
        if game.alternate_layout is not None:
            self.small_font.draw(right - 427, top - 22, f"배치 {game.layout_number}/2", accent)
        if not scene.week1_demo:
            for number, label in enumerate(scene.map_labels, start=1):
                x = right - 356 + (number - 1) * 59
                selected = game is scene.maps[number - 1]
                color = accent if selected else (151, 166, 189)
                if selected:
                    pico.draw_line(x, top - 35, x + 52, top - 35, *accent)
                self.small_font.draw(x, top - 22, f"{number}  {label}", color)
        briefing = game.notice or game.briefing
        if animation is not None and animation.picked_up and scene.elapsed < animation.player.duration:
            briefing = game.briefing
        self.small_font.draw(MARGIN + 14, top - 44, briefing, (224, 208, 169) if game.notice else (163, 181, 201))
        grade = game.clear_grade
        if grade is not None and animation is None:
            self.draw_clear_summary(scene, grade)
            return
        guard_status = "  ·  ".join(
            (f"{index}번 " if len(game.guards) > 1 else "")
            + (f"시각형 {guard.mode}" if isinstance(guard, VisualGuard) else f"경비 {guard.mode}")
            for index, guard in enumerate(game.guards, start=1)
        )
        if game.has_bottle:
            objective = "출구로 복귀"
        elif game.portal_locked:
            objective = "서랍에서 손전등 찾기"
        elif game.underground:
            objective = "소리 병 회수 · 손전등 켜짐"
        elif game.requires_flashlight:
            objective = "지하로 내려가기"
        else:
            objective = "소리 병 회수"
        status = f"{game.turn:02}턴   |   {objective}   |   {guard_status}"
        if game.result == "성공" and animation is None:
            status = f"{game.turn}턴 만에 탈출 성공   |   R로 다시 시작"
            if scene.has_next_stage():
                status += "   |   Enter 다음 구역 브리핑"
        elif game.result == "실패" and animation is None:
            status = "경비에게 잡혔습니다   |   R로 재도전"
            if game.can_change_layout:
                status += "   |   T  배치 변경"
        elif game.blocked:
            status += "   |   벽에 막힘"
        self.font.draw(MARGIN + 14, 79, status, (249, 250, 252))
        hint = "초록 카펫  무음    ·    보라색 원  발소리 범위"
        if game.footsteps is not None:
            steps = game.footsteps
            arrows = {(0, -1): "↑", (1, 0): "→", (0, 1): "↓", (-1, 0): "←"}
            route = " ".join(arrows[direction] for direction in steps.directions) or "없음"
            hint = f"Q  {'녹음 중' if steps.recording else '녹음'}   {route}   ·   최대 {steps.limit}칸"
            if steps.remaining:
                hint += f"    |    재생 {len(steps.remaining)}턴 남음"
            elif steps.directions and not steps.recording:
                hint += "    |    E  재생 위치 선택"
        if scene.placing_echo:
            hint = "방향키  시작 칸 선택    Enter  배치    Esc  취소"
            if not game.can_place_echo(scene.echo_start):
                hint += "   |   배치 불가"
        guide = scene.guide_hint
        if guide is not None:
            self.draw_guide_prompt(guide, scene.guide_time)
        else:
            self.font.draw(MARGIN + 14, 53, hint, (192, 165, 243))
        if game.patch_supply:
            self.small_font.draw(right - 246, 53, f"X  흡음 패치   {game.patch_supply}장", (116, 218, 199))
        has_disguise = game.disguise_supply or game.disguises_left or game.disguise_turns
        if game.shoe_supply or game.shoes_left or game.shoe_turns:
            shoe = f"무음 {game.shoe_turns}턴 남음" if game.shoe_turns else f"남은 사용 {game.shoes_left}회"
            if game.shoes_ready:
                shoe = "준비됨 · 다음 이동/대기부터"
            shoe_y = 79 if game.patch_supply or has_disguise else 53
            self.small_font.draw(right - 246, shoe_y, f"Z  깃털 신발   {shoe}", (116, 218, 199))
        if has_disguise:
            disguise = f"{game.disguise_turns}턴 남음" if game.disguise_turns else f"{game.disguises_left}회"
            if game.disguise_ready:
                disguise = "예약 · 시야 밖에서 착용"
            self.small_font.draw(right - 246, 53, f"C  정비 로봇 분장   {disguise}", (116, 218, 199))
        escape = "종료" if scene.week1_demo and not scene.show_title else "일시정지"
        controls = f"WASD / 방향키  이동    Space  대기    R  재시작    Esc  {escape}"
        if len(game.areas) > 1 or game.area.clue_cell is not None:
            controls += "    F  조사 / 열기 / 이동"
        if game.can_change_layout and game.result is None:
            controls += "    T  배치 변경"
        self.small_font.draw(MARGIN + 14, 27, controls, (163, 181, 201))
        if scene.in_first_stage:
            toggle = "H  가이드 숨기기" if scene.guide.enabled else "H  가이드 보기"
            self.small_font.draw(right - 121, 27, toggle, (141, 202, 189))
        elif any(isinstance(guard, VisualGuard) for guard in game.guards):
            self.small_font.draw(right - 183, 27, "노란 칸  시각형 경비 시야", (247, 203, 106))
        elif stage:
            self.small_font.draw(right - 244, 27, "보라색 실제   ·   하늘색 가짜 발소리", (163, 181, 201))
