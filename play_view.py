import os
from ctypes import byref, c_int
from math import cos, sin, tau
from pathlib import Path

import pico2d as pico
from pico2d import pico2d as sdl

from animation import CAPTURE_TIME, PICKUP_TIME, frame_index
from basement_light import BasementLight
from game import (
    ABSORPTION_PATCH, BOTTLES, ECHO_PLACEMENT_RANGE, FEATHER_SHOES, HEARING_RANGE, MAINTENANCE_DISGUISE,
    PORTALS, RECORDING_REEL, TOOLS, VisualGuard,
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
FOOTPRINT_ANGLES = {(0, -1): 0, (1, 0): -tau / 4, (0, 1): tau / 2, (-1, 0): tau / 4}
COLORS = {
    "#": (39, 49, 69),
    ".": (79, 90, 110),
    "~": (37, 101, 91),
    "E": (43, 105, 149),
    "B": (79, 90, 110),
    "C": (117, 79, 52),
}
ITEM_SPRITES = {
    FEATHER_SHOES: "item-feather-shoes",
    ABSORPTION_PATCH: "item-absorption-patch",
    MAINTENANCE_DISGUISE: "item-maintenance-disguise",
    RECORDING_REEL: "item-recording-reel",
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
            "player-pickup", "hearing-guard-capture", "echo-footprints", "basement-hatch",
            "silenced-floor", "dock-lever", "closed-shutter",
            "visual-guard-idle", "visual-guard-walk", "visual-guard-walk-back",
            "hybrid-guard-idle", "hybrid-guard-walk", "hybrid-guard-walk-back",
            *ITEM_SPRITES.values(),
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

    def draw_item(self, item, x, y, size):
        self.images[ITEM_SPRITES[item]].draw(x, y, size, size)

    def draw_footprint(self, x, y, size, color, direction=(0, -1)):
        image = self.images["echo-footprints"]
        sdl.SDL_SetTextureColorMod(image.texture, *color)
        try:
            image.clip_composite_draw(0, 0, image.w, image.h, FOOTPRINT_ANGLES[direction], "",
                                      x, y, size, size)
        finally:
            sdl.SDL_SetTextureColorMod(image.texture, 255, 255, 255)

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

    def guard(self, actor, x, y, size, *, kind="hearing"):
        prefix = f"{kind}-guard"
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
                    self.art.draw_exit(game.name, *self.center(cell), size)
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
                elif tile == "K":
                    self.sprites.frame("dock-lever", *self.center(cell), size,
                                       flip=cell in game.area.collected)
                elif tile in TOOLS and cell not in game.area.collected:
                    item = ABSORPTION_PATCH if tile == "P" else tile
                    self.sprites.draw_item(item, *self.center(cell), round(size * 0.9))
                elif tile == "G":
                    self.sprites.frame("closed-shutter", *self.center(cell), size)
                elif tile == "V":
                    self.draw_container(game.name, cell, cell in game.area.opened_containers,
                                        cell == selected, game.area_index != 0)
                elif cell in game.area.patches:
                    self.sprites.frame("silenced-floor", *self.center(cell), size)
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_BLEND)
        try:
            for guard in game.guards:
                if not isinstance(guard, VisualGuard):
                    continue
                color = (200, 156, 248) if guard.kind == "hybrid" else (247, 203, 106)
                if guard.last_seen is not None:
                    color = (249, 118, 111)
                for cell in guard.sight(game.map):
                    x, y = self.cell_position(cell)
                    pico.draw_rectangle(x + 2, y + 2, x + size - 3, y + size - 3,
                                        *color, 55, filled=True)
                    pico.draw_rectangle(x + 2, y + 2, x + size - 3, y + size - 3, *color, 165)
        finally:
            sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_NONE)
        # Keep the clues and equipment visible over the sight overlay.
        if game.area.clue_cell is not None:
            self.draw_clue(game.area.clue_cell, clue_nearby)
        for cell, item in game.area.items.items():
            if cell not in game.area.collected:
                self.sprites.draw_item(item, *self.center(cell), round(size * 0.9))

    def draw_bottle(self, cell, visible):
        x, y = self.center(cell)
        pico.draw_rectangle(x - 16, y - 16, x + 16, y + 14, 29, 29, 37, filled=True)
        rim = (195, 148, 72) if visible else (100, 87, 67)
        pico.draw_rectangle(x - 14, y - 14, x + 14, y + 12, *rim)
        pico.draw_rectangle(x - 11, y - 15, x + 11, y - 10, 81, 61, 43, filled=True)
        pico.draw_line(x - 8, y - 10, x + 8, y - 10, *rim)
        if visible:
            self.sprites.images["sound-bottle"].draw(x, y + 2)

    def draw_clue(self, cell, highlighted):
        x, y = self.center(cell)
        rim = (255, 223, 148) if highlighted else (200, 161, 98)
        pico.draw_rectangle(x - 15, y - 17, x + 15, y + 15, 30, 26, 27, filled=True)
        pico.draw_rectangle(x - 14, y - 16, x + 14, y + 14, *rim)
        pico.draw_rectangle(x - 11, y - 13, x + 11, y + 11, 248, 225, 175, filled=True)
        pico.draw_rectangle(x - 4, y + 9, x + 4, y + 15, 137, 105, 70, filled=True)
        pico.draw_line(x - 7, y - 9, x - 1, y - 9, 180, 100, 65)
        for offset in (-4, 1, 6):
            pico.draw_line(x - 7, y + offset, x + 6, y + offset, 104, 76, 53)
        if highlighted:
            pico.draw_rectangle(x - 30, y + 16, x + 30, y + 34, 39, 29, 22, filled=True)
            pico.draw_rectangle(x - 30, y + 16, x + 30, y + 34, *rim)
            self.small_font.draw(x - 18, y + 25, "F  메모", rim)

    def draw_portal(self, cell, revealed, underground, highlighted=False, *, locked=False):
        x, y = self.center(cell)
        if not revealed:
            pico.draw_line(x - 13, y - 3, x + 8, y + 6, 198, 165, 101)
            pico.draw_line(x - 9, y - 9, x + 11, y - 1, 198, 165, 101)
            if highlighted:
                pico.draw_rectangle(x - 17, y - 13, x + 17, y + 10, 255, 222, 151)
                self.small_font.draw(x - 17, y + 19, "F 조사", (255, 222, 151))
            return
        self.sprites.frame("basement-hatch", x, y, self.tile_size)
        if locked:
            label, color, half_width = "F 잠김", (246, 197, 119), 19
        else:
            label, color, half_width = ("F ↑" if underground else "F ↓"), (179, 245, 229), 12
        top = y + self.tile_size // 2
        pico.draw_rectangle(x - half_width, top - 5, x + half_width, top + 10, 15, 23, 31, filled=True)
        pico.draw_rectangle(x - half_width, top - 5, x + half_width, top + 10, *color)
        self.marker_font.draw(x - half_width + 4, top + 2, label, color)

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
            for cell in game.echo_reach():
                if cell == game.player:
                    continue
                x, y = self.cell_position(cell)
                edge = self.tile_size - 4
                pico.draw_rectangle(x + 3, y + 3, x + edge, y + edge, 84, 150, 149)
            valid = game.can_place_echo(scene.echo_start)
            color = (214, 166, 255) if valid else (255, 117, 128)
            path = footsteps.preview(scene.echo_start)
            segments = tuple(zip(path, path[1:]))
            for start, end in segments:
                pico.draw_line(*self.center(start), *self.center(end), *color)
            x, y = self.center(path[0])
            pico.draw_circle(x, y, 11, *color)
            pico.draw_circle(x, y, 4, *color, filled=True)
            for index, (start, end) in enumerate(segments, start=1):
                x, y = self.center(end)
                direction = (end[0] - start[0], end[1] - start[1])
                self.sprites.draw_footprint(x - 1, y + 1, round(self.tile_size * 0.72), color, direction)
                pico.draw_rectangle(x + 6, y - 16, x + 18, y - 4, 25, 22, 42, filled=True)
                self.marker_font.draw(x + 9, y - 10, str(index), color)
        elif game.echo_area:
            x, y = self.center(footsteps.last_echo)
            color = (147, 249, 255)
            radius = round(self.tile_size * 0.42)
            pico.draw_circle(x, y, radius, *color)
            self.sprites.draw_footprint(x, y, round(self.tile_size * 0.76), color)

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
            kind = game.guards[index].kind
            if capture_frame is None or game.captured_by != index or kind != "hearing":
                self.sprites.guard(guard, *self.center(guard.cell), size, kind=kind)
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
            self.small_font.draw(right - 74, top - 22, f"배치 {game.layout_number}/2", accent)
        notice = game.notice
        if animation is not None and animation.picked_up and scene.elapsed < animation.player.duration:
            notice = ""
        if notice and (notice == game.area.clue_text or notice in game.area.container_notes.values()):
            ink = (255, 228, 176)
            pico.draw_rectangle(MARGIN + 9, top - 53, right - 9, top - 33, 61, 49, 39, filled=True)
            pico.draw_rectangle(MARGIN + 9, top - 53, MARGIN + 12, top - 33, *ink, filled=True)
            text_width = c_int()
            sdl.TTF_SizeUTF8(self.font.font, notice.encode("utf-8"), byref(text_width), None)
            font = self.font if text_width.value <= right - MARGIN - 33 else self.small_font
            font.draw(MARGIN + 20, top - 43, notice, ink)
        elif notice:
            self.small_font.draw(MARGIN + 14, top - 43, notice, (224, 208, 169))
        elif game.result is None and game.can_read_clue():
            x = MARGIN + 9
            pico.draw_rectangle(x, top - 53, x + 94, top - 33, 59, 46, 33, filled=True)
            pico.draw_rectangle(x, top - 53, x + 94, top - 33, 250, 208, 134)
            self.small_font.draw(x + 9, top - 43, "F  메모 읽기", (255, 234, 188))
        grade = game.clear_grade
        if grade is not None and animation is None:
            self.draw_clear_summary(scene, grade)
            return
        many_guards = len(game.guards) > 2
        short_modes = {"시각 추적": "추적", "마지막 위치 조사": "위치 조사", "순찰 복귀": "복귀"}
        guard_status = "  ·  ".join(
            f"{index} {guard.label[:-1]} {short_modes.get(guard.mode, guard.mode)}" if many_guards else
            (f"{index}번 " if len(game.guards) > 1 else "")
            + (f"{guard.label} {guard.mode}" if isinstance(guard, VisualGuard) else f"경비 {guard.mode}")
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
        status_font = self.small_font if many_guards and game.result is None else self.font
        status_font.draw(MARGIN + 14, 79, status, (249, 250, 252))
        hint = ""
        if game.footsteps is not None:
            steps = game.footsteps
            arrows = {(0, -1): "↑", (1, 0): "→", (0, 1): "↓", (-1, 0): "←"}
            route = " ".join(arrows[direction] for direction in steps.directions)
            if steps.recording:
                hint = f"녹음 중   {len(steps.directions)}/{steps.limit}걸음   {route}".rstrip()
            elif steps.remaining:
                hint = f"가짜 발소리 재생 · {len(steps.remaining)}턴 남음"
            elif route:
                hint = f"녹음 저장   {route}   ·   E  재생 위치 선택"
        if scene.placing_echo:
            hint = f"방향키  {ECHO_PLACEMENT_RANGE}칸 안에서 시작점 선택    Enter  배치    E / Esc  취소"
            if not game.can_place_echo(scene.echo_start):
                hint += "   |   배치 불가"
        guide = scene.guide_hint
        if guide is not None:
            self.draw_guide_prompt(guide, scene.guide_time)
        elif hint:
            self.font.draw(MARGIN + 14, 53, hint, (192, 165, 243))
        gear = []
        if game.patch_supply:
            gear.append(f"흡음 패치 {game.patch_supply}장")
        if game.shoes_left or game.shoe_turns:
            shoe = f"무음 {game.shoe_turns}턴" if game.shoe_turns else f"{game.shoes_left}회"
            if game.shoes_ready:
                shoe = "사용 예약"
            gear.append(f"깃털 신발 {shoe}")
        if game.disguises_left or game.disguise_turns:
            disguise = f"{game.disguise_turns}턴" if game.disguise_turns else f"{game.disguises_left}회"
            if game.disguise_ready:
                disguise = "착용 예약"
            gear.append(f"정비 로봇 분장 {disguise}")
        if gear:
            self.small_font.draw(MARGIN + 14, 27, "   ·   ".join(gear), (116, 218, 199))
        if game.sound_origin is not None or game.echo_area:
            self.small_font.draw(right - 244, 27, "보라색 실제   ·   하늘색 가짜 발소리", (163, 181, 201))
        elif any(isinstance(guard, VisualGuard) for guard in game.guards):
            if any(guard.kind == "hybrid" for guard in game.guards):
                self.small_font.draw(right - 182, 27, "노랑 시각형  ·  보라 복합형", (208, 185, 232))
            else:
                self.small_font.draw(right - 183, 27, "노란 칸  시각형 경비 시야", (247, 203, 106))
