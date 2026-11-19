import os
from pathlib import Path

import pico2d as pico

from animation import CAPTURE_TIME, PICKUP_TIME, frame_index
from stage_art import StageArt


ROOT = Path(__file__).resolve().parent
TILE_SIZE = 52
MARGIN = 28
MAP_BOTTOM = 106
SPRITE_SIZE = 48
COLORS = {
    "#": (39, 49, 69),
    ".": (79, 90, 110),
    "~": (37, 101, 91),
    "E": (43, 105, 149),
    "B": (79, 90, 110),
    "C": (117, 79, 52),
}
class Sprites:
    def __init__(self):
        names = (
            "player-idle", "player-walk-front", "player-walk-right", "player-walk-back",
            "hearing-guard-idle", "hearing-guard-walk", "hearing-guard-walk-back", "sound-bottle",
            "player-pickup", "hearing-guard-capture",
        )
        self.images = {
            name: pico.load_image(str(ROOT / "assets" / "sprites" / f"{name}.png"))
            for name in names
        }

    def frame(self, name, x, y, index=0, bottom=0, flip=False):
        self.images[name].clip_composite_draw(
            index * SPRITE_SIZE, bottom, SPRITE_SIZE, SPRITE_SIZE,
            0, "h" if flip else "", x, y, SPRITE_SIZE, SPRITE_SIZE,
        )

    def player(self, actor, x, y):
        horizontal, vertical = actor.facing
        index = actor.frame if actor.frame is not None else 1
        if vertical < 0:
            self.frame("player-walk-back", x, y, index)
        elif actor.frame is not None or not horizontal:
            direction = "right" if horizontal else "front"
            self.frame(f"player-walk-{direction}", x, y, index, flip=horizontal < 0)
        else:
            self.frame("player-idle", x, y, flip=horizontal < 0)

    def guard(self, actor, x, y):
        horizontal, vertical = actor.facing
        index = actor.frame if actor.frame is not None else 1
        if vertical < 0:
            self.frame("hearing-guard-walk-back", x, y, index)
        elif actor.frame is None and horizontal:
            self.frame("hearing-guard-idle", x, y, flip=horizontal < 0)
        else:
            self.frame("hearing-guard-walk", x, y, index,
                       bottom=0 if horizontal else SPRITE_SIZE, flip=horizontal < 0)


class PlayView:
    def __init__(self):
        self.map_top = MAP_BOTTOM
        self.sprites = Sprites()
        self.art = StageArt()
        font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "malgun.ttf"
        self.font = pico.load_font(str(font_path), 17)
        self.title_font = pico.load_font(str(font_path), 28)

    def cell_position(self, cell):
        x, y = cell
        return MARGIN + x * TILE_SIZE, self.map_top - (y + 1) * TILE_SIZE

    def center(self, cell):
        x, y = self.cell_position(cell)
        return x + (TILE_SIZE - 2) / 2, y + (TILE_SIZE - 2) / 2

    def draw_exit(self, stage, cell):
        if self.art.draw_exit(stage, *self.center(cell), TILE_SIZE):
            return
        x, y = self.cell_position(cell)
        pico.draw_rectangle(
            x + 9, y + 9, x + TILE_SIZE - 10, y + TILE_SIZE - 10,
            32, 96, 165, filled=True,
        )
        self.font.draw(x + TILE_SIZE // 2 - 9, y + TILE_SIZE // 2, "출", (255, 255, 255))

    def draw_board(self, scene):
        game, animation = scene.game, scene.animation
        self.map_top = MAP_BOTTOM + game.map.height * TILE_SIZE
        bottle_visible = not game.has_bottle or (
            animation is not None and animation.picked_up and scene.elapsed < animation.player.duration
        )
        pico.draw_rectangle(
            0, 0, pico.get_canvas_width() - 1, pico.get_canvas_height() - 1,
            18, 24, 37, filled=True,
        )
        for y, row in enumerate(game.map.tiles):
            for x, tile in enumerate(row):
                cell = (x, y)
                left, bottom = self.cell_position(cell)
                right, top = left + TILE_SIZE - 3, bottom + TILE_SIZE - 3
                pico.draw_rectangle(left, bottom, right, top, *COLORS[tile], filled=True)
                self.art.draw_tile(game.name, tile, cell, *self.center(cell), TILE_SIZE - 2)
        self.art.draw_props(game.name, self.center, TILE_SIZE)
        for y, row in enumerate(game.map.tiles):
            for x, tile in enumerate(row):
                cell = (x, y)
                if tile == "E":
                    self.draw_exit(game.name, cell)
                elif tile == "B":
                    center_x, center_y = self.center(cell)
                    pico.draw_rectangle(center_x - 18, center_y - 18, center_x + 18, center_y + 18,
                                        159, 111, 36)
                    if bottle_visible:
                        self.sprites.images["sound-bottle"].draw(center_x, center_y)
                if cell in game.sound_area:
                    left, bottom = self.cell_position(cell)
                    right, top = left + TILE_SIZE - 3, bottom + TILE_SIZE - 3
                    pico.draw_rectangle(left, bottom, right, top, 209, 176, 252)

        if game.footsteps is not None:
            self.draw_footsteps(scene)

    def draw_footsteps(self, scene):
        game = scene.game
        footsteps = game.footsteps
        if scene.placing_echo:
            valid = game.can_place_echo(scene.echo_start)
            color = (214, 166, 255) if valid else (255, 117, 128)
            for index, cell in enumerate(footsteps.preview(scene.echo_start)):
                x, y = self.center(cell)
                pico.draw_rectangle(x - 17, y - 17, x + 17, y + 17, *color)
                self.font.draw(x - 5, y, "◎" if index == 0 else str(index), color)
        elif footsteps.last_echo is not None:
            x, y = self.center(footsteps.last_echo)
            pico.draw_rectangle(x - 15, y - 15, x + 15, y + 15, 204, 140, 255)
            self.font.draw(x - 8, y, "♪", (228, 189, 255))

    def draw_actors(self, scene):
        game, animation, elapsed = scene.game, scene.animation, scene.elapsed
        player, guard = scene.player, scene.guard
        pickup_frame = capture_frame = None
        if animation is not None:
            player = animation.player.pose(elapsed)
            guard = animation.guard.pose(elapsed - animation.guard_start)
            if animation.picked_up and animation.player.duration <= elapsed < animation.guard_start:
                pickup_frame = frame_index(elapsed - animation.player.duration, PICKUP_TIME)
            if animation.captured and elapsed >= animation.capture_start:
                capture_frame = frame_index(elapsed - animation.capture_start, CAPTURE_TIME)
        if game.result != "실패" or animation is not None:
            if pickup_frame is None:
                self.sprites.player(player, *self.center(player.cell))
            else:
                self.sprites.frame("player-pickup", *self.center(player.cell), pickup_frame, flip=player.facing[0] < 0)
        if capture_frame is None:
            self.sprites.guard(guard, *self.center(guard.cell))
        else:
            flip = guard.facing[0] < 0
            if animation.guard.duration == 0:
                flip = animation.player.start[0] < guard.cell[0]
            self.sprites.frame("hearing-guard-capture", *self.center(guard.cell), capture_frame, flip=flip)


    def draw_hud(self, scene):
        game, animation = scene.game, scene.animation
        right = pico.get_canvas_width() - MARGIN
        top = pico.get_canvas_height() - 12
        pico.draw_rectangle(MARGIN, top - 48, right, top, 26, 36, 55, filled=True)
        pico.draw_rectangle(MARGIN, 12, right, 94, 26, 36, 55, filled=True)
        pico.draw_line(MARGIN, top - 48, right, top - 48, 66, 108, 123)
        pico.draw_line(MARGIN, 94, right, 94, 66, 108, 123)
        self.title_font.draw(MARGIN + 14, top - 24, game.name, (249, 250, 252))
        header = "소리 병을 챙겨 출구로 돌아오세요." if scene.week1_demo else "1 수장고   2 실험실   3 분류장   4 테스트"
        self.font.draw(MARGIN + 250, top - 24, header, (201, 214, 234))
        status = f"{game.turn}턴   |   소리 병 {'획득' if game.has_bottle else '미획득'}   |   경비 {game.guard.mode}"
        if game.result == "성공" and animation is None:
            status = f"{game.turn}턴 만에 탈출 성공   |   R로 다시 시작"
        elif game.result == "실패" and animation is None:
            status = "경비에게 잡혔습니다   |   R로 재도전"
        elif game.blocked:
            status += "   |   벽에 막힘"
        if game.footsteps is not None:
            steps = game.footsteps
            arrows = {(0, -1): "↑", (1, 0): "→", (0, 1): "↓", (-1, 0): "←"}
            route = " ".join(arrows[direction] for direction in steps.directions) or "없음"
            status += f"   |   {'녹음 중' if steps.recording else '저장'} {route}"
            if steps.remaining:
                status += f"   |   재생 {len(steps.remaining)}턴 남음"
        self.font.draw(MARGIN + 14, 76, status, (249, 250, 252))
        hint = "초록 카펫  무음    ·    보라 테두리  발소리 범위"
        if scene.placing_echo:
            hint = "방향키로 시작 칸 선택   Enter 배치   Esc 취소"
            if not game.can_place_echo(scene.echo_start):
                hint += "   |   배치 불가"
        elif game.footsteps is not None:
            hint = f"Q 녹음 시작/종료 (최대 {game.footsteps.limit}칸)   E 재생 위치 선택   ♪ 가짜 발소리"
        self.font.draw(MARGIN + 14, 51, hint, (127, 214, 205))
        self.font.draw(MARGIN + 14, 27, "WASD / 방향키  이동     Space  대기     R  재시작     Esc  종료", (201, 214, 234))
