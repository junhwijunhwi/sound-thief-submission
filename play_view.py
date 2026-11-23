import os
from pathlib import Path

import pico2d as pico

from animation import CAPTURE_TIME, PICKUP_TIME, frame_index
from game import BOTTLES, PORTALS, TOOLS
from stage_art import STAGE_ART, StageArt


ROOT = Path(__file__).resolve().parent
TILE_SIZE = 48
MARGIN = 28
MAP_BOTTOM = 110
SPRITE_SIZE = 48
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
        self.map_left = MARGIN
        self.sprites = Sprites()
        self.art = StageArt()
        font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "malgun.ttf"
        self.font = pico.load_font(str(font_path), 17)
        self.small_font = pico.load_font(str(font_path), 13)
        self.title_font = pico.load_font(str(font_path), 28)

    def cell_position(self, cell):
        x, y = cell
        return self.map_left + x * TILE_SIZE, self.map_top - (y + 1) * TILE_SIZE

    def center(self, cell):
        x, y = self.cell_position(cell)
        return x + TILE_SIZE / 2, y + TILE_SIZE / 2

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
        selected = None if game.result or scene.placing_echo or animation else game.nearby_container(scene.player.facing)
        self.map_top = MAP_BOTTOM + game.map.height * TILE_SIZE
        self.map_left = (pico.get_canvas_width() - game.map.width * TILE_SIZE) // 2
        pico.draw_rectangle(
            0, 0, pico.get_canvas_width() - 1, pico.get_canvas_height() - 1,
            12, 18, 28, filled=True,
        )
        if game.name in STAGE_ART:
            self.art.draw_tiles(game.name, game.map, self.cell_position, TILE_SIZE)
            annex = game.area.name if game.area_index else None
            self.art.draw_props(game.name, self.center, TILE_SIZE, annex=annex)
        else:
            for y, row in enumerate(game.map.tiles):
                for x, tile in enumerate(row):
                    left, bottom = self.cell_position((x, y))
                    pico.draw_rectangle(left, bottom, left + TILE_SIZE - 2, bottom + TILE_SIZE - 2,
                                        *COLORS.get(tile, COLORS["."]), filled=True)
        for y, row in enumerate(game.map.tiles):
            for x, tile in enumerate(row):
                cell = (x, y)
                if tile == "E":
                    self.draw_exit(game.name, cell)
                    if game.has_bottle:
                        left, bottom = self.cell_position(cell)
                        pico.draw_rectangle(left + 3, bottom + 3, left + TILE_SIZE - 4, bottom + TILE_SIZE - 4,
                                            98, 234, 188)
                elif tile in BOTTLES:
                    arriving = (animation is not None and animation.picked_up and cell == game.player
                                and scene.elapsed < animation.player.duration)
                    self.draw_bottle(cell, cell not in game.area.collected or arriving)
                elif tile in PORTALS:
                    self.draw_portal(cell, game.area.hatch_revealed, game.area_index)
                elif tile in TOOLS and cell not in game.area.collected:
                    label, color = TOOL_MARKS[tile]
                    self.draw_marker(cell, label, color)
                elif tile == "G":
                    self.draw_gate(cell)
                elif tile == "V":
                    self.draw_container(game.name, cell, cell in game.area.opened_containers, cell == selected)
                elif cell in game.area.patches:
                    self.draw_marker(cell, "무음", (123, 211, 176))
        self.draw_sound_range(game.sound_area, (167, 130, 222))
        self.draw_sound_range(game.echo_area, (118, 234, 241))

        if game.footsteps is not None:
            self.draw_footsteps(scene)

    def draw_bottle(self, cell, visible):
        x, y = self.center(cell)
        pico.draw_rectangle(x - 17, y - 17, x + 17, y + 17, 37, 33, 26, filled=True)
        if visible:
            pico.draw_rectangle(x - 17, y - 17, x + 17, y + 17, 224, 175, 70)
            self.sprites.images["sound-bottle"].draw(x, y)

    def draw_marker(self, cell, label, color):
        x, y = self.center(cell)
        pico.draw_rectangle(x - 22, y - 13, x + 22, y + 13, 18, 28, 38, filled=True)
        pico.draw_rectangle(x - 22, y - 13, x + 22, y + 13, *color)
        text_width = sum(4 if char == " " else 13 for char in label)
        self.small_font.draw(x - text_width / 2, y, label, color)

    def draw_portal(self, cell, revealed, underground):
        x, y = self.center(cell)
        if not revealed:
            pico.draw_line(x - 7, y - 5, x + 4, y + 1, 128, 113, 92)
            pico.draw_line(x - 4, y - 9, x + 7, y - 3, 128, 113, 92)
            return
        pico.draw_rectangle(x - 21, y - 21, x + 21, y + 21, 20, 33, 42, filled=True)
        pico.draw_rectangle(x - 21, y - 21, x + 21, y + 21, 127, 209, 198)
        for offset in range(8, 20, 4):
            pico.draw_line(x - 17, y - offset, x + 17, y - offset, 68, 111, 113)
        self.small_font.draw(x - 13, y + 3, "F ↑" if underground else "F ↓", (179, 245, 229))

    def draw_gate(self, cell):
        x, y = self.center(cell)
        pico.draw_rectangle(x - 23, y - 23, x + 23, y + 23, 41, 42, 49, filled=True)
        for offset in range(-16, 20, 6):
            pico.draw_line(x - 21, y + offset, x + 21, y + offset, 100, 110, 119)
        self.draw_marker(cell, "닫힘", (231, 186, 103))

    def draw_container(self, stage, cell, opened, selected):
        x, y = self.center(cell)
        cabinet, lid, metal = {
            "야간 수장고": ((79, 51, 38), (119, 80, 56), (228, 173, 95)),
            "방음 실험실": ((46, 64, 78), (78, 111, 127), (138, 216, 220)),
            "화물 분류장": ((79, 54, 33), (137, 94, 58), (222, 158, 84)),
        }.get(stage, ((46, 64, 78), (78, 111, 127), (138, 216, 220)))
        pico.draw_rectangle(x - 20, y - 18, x + 20, y + 17, 20, 21, 29, filled=True)
        pico.draw_rectangle(x - 18, y - 15, x + 18, y + 13, *cabinet, filled=True)
        pico.draw_rectangle(x - 18, y + 10, x + 18, y + 15, *lid, filled=True)
        if opened:
            pico.draw_rectangle(x - 14, y - 6, x + 14, y + 9, 18, 22, 29, filled=True)
            pico.draw_rectangle(x - 18, y - 17, x + 18, y - 8, *lid, filled=True)
        elif stage == "화물 분류장":
            pico.draw_line(x - 16, y - 13, x + 16, y + 8, *lid)
            pico.draw_line(x + 16, y - 13, x - 16, y + 8, *lid)
            pico.draw_rectangle(x - 4, y - 5, x + 4, y - 1, *metal, filled=True)
        else:
            for height in (-10, 1):
                pico.draw_line(x - 16, y + height + 6, x + 16, y + height + 6, *lid)
                pico.draw_line(x - 5, y + height, x + 5, y + height, *metal)
        if selected:
            pico.draw_rectangle(x - 22, y - 20, x + 22, y + 21, *metal)
            pico.draw_rectangle(x - 9, y + 11, x + 9, y + 24, 24, 27, 36, filled=True)
            self.small_font.draw(x - 4, y + 18, "F", metal)

    def draw_sound_range(self, area, color):
        for col, row in area:
            x, y = self.cell_position((col, row))
            right, top = x + TILE_SIZE - 1, y + TILE_SIZE - 1
            if (col - 1, row) not in area:
                pico.draw_line(x, y, x, top, *color)
            if (col + 1, row) not in area:
                pico.draw_line(right, y, right, top, *color)
            if (col, row + 1) not in area:
                pico.draw_line(x, y, right, y, *color)
            if (col, row - 1) not in area:
                pico.draw_line(x, top, right, top, *color)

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
        elif footsteps.last_echo is not None:
            x, y = self.center(footsteps.last_echo)
            pico.draw_circle(x, y, 15, 118, 234, 241)
            self.font.draw(x - 7, y, "♪", (174, 250, 255))

    def draw_actors(self, scene):
        game, animation, elapsed = scene.game, scene.animation, scene.elapsed
        player, guards = scene.player, scene.guards
        pickup_frame = capture_frame = None
        if animation is not None:
            player = animation.player.pose(elapsed)
            guards = [walk.pose(elapsed - animation.guard_start) for walk in animation.guards]
            if animation.picked_up and animation.player.duration <= elapsed < animation.guard_start:
                pickup_frame = frame_index(elapsed - animation.player.duration, PICKUP_TIME)
            if animation.captured and elapsed >= animation.capture_start:
                capture_frame = frame_index(elapsed - animation.capture_start, CAPTURE_TIME)
        if game.result != "실패" or animation is not None:
            if pickup_frame is None:
                self.sprites.player(player, *self.center(player.cell))
            else:
                self.sprites.frame("player-pickup", *self.center(player.cell), pickup_frame, flip=player.facing[0] < 0)
        for index, guard in enumerate(guards):
            if capture_frame is None or game.captured_by != index:
                self.sprites.guard(guard, *self.center(guard.cell))
                if len(guards) > 1:
                    x, y = self.center(guard.cell)
                    pico.draw_rectangle(x - 9, y - 21, x + 8, y - 9, 21, 24, 34, filled=True)
                    self.small_font.draw(x - 4, y - 15, str(index + 1), (255, 220, 153))
            else:
                flip = guard.facing[0] < 0
                if animation.guards[index].duration == 0:
                    flip = animation.player.start[0] < guard.cell[0]
                self.sprites.frame("hearing-guard-capture", *self.center(guard.cell), capture_frame, flip=flip)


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
        if not scene.week1_demo:
            for number, label in enumerate(("수장고", "실험실", "분류장", "테스트"), start=1):
                x = right - 318 + (number - 1) * 76
                selected = game is scene.maps[number - 1]
                color = accent if selected else (151, 166, 189)
                if selected:
                    pico.draw_line(x, top - 35, x + 63, top - 35, *accent)
                self.small_font.draw(x, top - 22, f"{number}  {label}", color)
        briefing = game.notice or game.briefing
        if animation is not None and animation.picked_up and scene.elapsed < animation.player.duration:
            briefing = game.briefing
        self.small_font.draw(MARGIN + 14, top - 44, briefing, (224, 208, 169) if game.notice else (163, 181, 201))
        guard_status = "  ·  ".join(
            f"{index}번 {guard.mode}" if len(game.guards) > 1 else f"경비 {guard.mode}"
            for index, guard in enumerate(game.guards, start=1)
        )
        objective = "출구로 복귀" if game.has_bottle else "소리 병 회수"
        status = f"{game.turn:02}턴   |   {objective}   |   {guard_status}"
        if game.result == "성공" and animation is None:
            status = f"{game.turn}턴 만에 탈출 성공   |   R로 다시 시작"
            if scene.has_next_stage():
                status += "   |   Enter 다음 스테이지"
        elif game.result == "실패" and animation is None:
            status = "경비에게 잡혔습니다   |   R로 재도전"
        elif game.blocked:
            status += "   |   벽에 막힘"
        self.font.draw(MARGIN + 14, 79, status, (249, 250, 252))
        hint = "초록 카펫  무음    ·    보라 테두리  발소리 범위"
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
        self.font.draw(MARGIN + 14, 53, hint, (192, 165, 243))
        if game.patch_supply:
            self.small_font.draw(right - 246, 53, f"X  흡음 패치   {game.patch_supply}장", (116, 218, 199))
        if game.shoe_supply:
            shoe = f"무음 {game.shoe_turns}턴 남음" if game.shoe_turns else f"남은 사용 {game.shoes_left}회"
            if game.shoes_ready:
                shoe = "준비됨 · 다음 이동/대기부터"
            shoe_y = 79 if game.patch_supply else 53
            self.small_font.draw(right - 246, shoe_y, f"Z  깃털 신발   {shoe}", (116, 218, 199))
        controls = "WASD / 방향키  이동    Space  대기    R  재시작    Esc  종료"
        if len(game.areas) > 1:
            controls += "    F  조사 / 열기 / 이동"
        self.small_font.draw(MARGIN + 14, 27, controls, (163, 181, 201))
        if stage:
            self.small_font.draw(right - 244, 27, "초록 카펫 무음   ·   하늘색 가짜 발소리", (163, 181, 201))
