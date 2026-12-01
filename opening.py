"""새 게임을 시작할 때 재생하는 소리 도둑의 오프닝."""

import os
from math import pi, sin
from pathlib import Path

import pico2d as pico
from pico2d import pico2d as sdl

from animation import Actor


VILLAGE_END = 2.10
VAULT_END = 4.55
INTRO_CHIME = VAULT_END + 0.85
INTRO_DURATION = 7.6
INK = (9, 15, 24)
GOLD = (243, 193, 111)


class OpeningView:
    def __init__(self, directory, sprites, art):
        self.village = pico.load_image(str(directory / "opening-village.png"))
        self.vault = pico.load_image(str(directory / "opening-vault.png"))
        self.sprites = sprites
        self.art = art
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        self.dialogue = pico.load_font(str(fonts / "malgunbd.ttf"), 27)
        self.label = pico.load_font(str(fonts / "malgun.ttf"), 15)

    def draw(self, elapsed):
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        scene_height = min(round(width * 240 / 460), height - 184)
        top = height - 42
        bottom = top - scene_height
        pico.draw_rectangle(0, 0, width - 1, height - 1, *INK, filled=True)
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_BLEND)
        try:
            if elapsed < VILLAGE_END:
                self.village.draw(width / 2, bottom + scene_height / 2, width, scene_height)
                self.draw_village(width, bottom, scene_height, elapsed)
                location = "마을 · 그날 밤"
                lines = ("한밤중, 마을에서 모든 소리가 사라졌다.",)
                start, end, shot = 0, VILLAGE_END, 0
            elif elapsed < VAULT_END:
                self.vault.draw(width / 2, bottom + scene_height / 2, width, scene_height)
                self.draw_arrival(width, bottom, scene_height, elapsed - VILLAGE_END)
                location = "야간 수장고"
                lines = ("사라진 소리가 이곳 지하의 병에 갇혀 있다.",
                         "마을의 소리를 되찾으러 왔다.")
                start, end, shot = VILLAGE_END, VAULT_END, 1
            else:
                self.vault.draw(width / 2, bottom + scene_height / 2, width, scene_height)
                pico.draw_rectangle(0, bottom, width - 1, top - 1, *INK, 208, filled=True)
                self.draw_objectives(width, bottom, scene_height, elapsed - VAULT_END)
                location = "이번 목표"
                lines = ("서랍에서 손전등을 찾아 지하로 내려가자.",
                         "소리 병을 챙겨 입구로 돌아오면 된다.")
                start, end, shot = VAULT_END, INTRO_DURATION, 2

            fade = min(1.0, max(0.0, (elapsed - start) / 0.20), max(0.0, (end - elapsed) / 0.20))
            if fade < 1.0:
                pico.draw_rectangle(0, bottom, width - 1, top - 1, *INK,
                                    round(255 * (1.0 - fade)), filled=True)
        finally:
            sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_NONE)

        self.draw_caption(width, bottom, location, lines, shot)

    def draw_village(self, width, bottom, height, elapsed):
        x, y = width * 0.468, bottom + height * 0.409
        for delay in (0.05, 0.47, 0.89):
            progress = (elapsed - delay) / 1.18
            if 0 <= progress < 1:
                radius = round(width * (0.012 + progress * 0.155))
                pico.draw_circle(x, y, radius, *GOLD, round(132 * (1 - progress) ** 1.5))
        # 종 주변의 마지막 파동이 서서히 잦아든다.
        glow = max(0.0, 1.0 - elapsed / 1.4)
        if glow:
            pico.draw_circle(x, y, round(width * 0.009), *GOLD, round(92 * glow), filled=True)

        walk = min(1.0, max(0.0, (elapsed - 0.12) / 1.14))
        player_x = width * (0.09 + 0.18 * walk)
        player_y = bottom + height * 0.14
        size = round(width * 0.104)
        frame = int(elapsed / 0.12) % 4 if 0 < walk < 1 else None
        facing = (1, 0) if walk < 1 else (0, -1)
        pico.draw_rectangle(player_x - size * 0.20, player_y - size * 0.29,
                            player_x + size * 0.20, player_y - size * 0.24, *INK, 150, filled=True)
        self.sprites.player(Actor((0, 0), facing, frame), player_x, player_y, size)

    def draw_arrival(self, width, bottom, height, elapsed):
        walk = min(1.0, max(0.0, (elapsed - 0.15) / 2.02))
        player = Actor((0, 0), (1, 0), int(elapsed / 0.13) % 4 if 0 < walk < 1 else None)
        guard_direction = 1 if elapsed < 1.42 else -1
        guard = Actor((0, 0), (guard_direction, 0), int(elapsed / 0.15) % 4)
        size = round(width * 0.101)
        guard_x = width * (0.653 + 0.124 * sin(pi * elapsed / 2.84))
        guard_y = bottom + height * 0.178
        for radius, opacity in ((34, 19), (24, 20), (14, 22)):
            pico.draw_circle(guard_x, guard_y - size * 0.13, round(radius * width / 920),
                             239, 142, 58, opacity, filled=True)
        self.sprites.guard(guard, guard_x, guard_y, size)
        player_x = width * (0.087 + 0.289 * walk)
        self.sprites.player(player, player_x, bottom + height * 0.144, size)

    def draw_objectives(self, width, bottom, height, elapsed):
        center_y = bottom + height * 0.52
        scale = width / 920
        radius = round(64 * scale)
        positions = [width * fraction for fraction in (0.24, 0.50, 0.76)]
        for x, next_x in zip(positions, positions[1:]):
            left, right = x + radius + 16, next_x - radius - 16
            pico.draw_line(left, center_y, right, center_y, 89, 113, 121)
            pico.draw_line(right - 5, center_y + 4, right, center_y, 151, 173, 177)
            pico.draw_line(right - 5, center_y - 4, right, center_y, 151, 173, 177)

        labels = ("손전등 찾기", "소리 병 회수", "입구로 복귀")
        for step, (x, label) in enumerate(zip(positions, labels)):
            progress = elapsed - step * 0.50
            pico.draw_circle(x, center_y, radius, 15, 26, 37, 230, filled=True)
            pico.draw_circle(x, center_y, radius, 89, 125, 130, 210)
            if progress < 0:
                continue
            pulse = max(0.0, 1.0 - progress / 0.66)
            if pulse:
                pulse_radius = radius + round((1.0 - pulse) * 14 * scale)
                pico.draw_circle(x, center_y, pulse_radius, *GOLD, round(190 * pulse))
            y = center_y + 9 * pulse
            if step == 0:
                self.art.draw_object("archive-shelf", x, y - 7 * scale, round(94 * scale))
                self.draw_flashlight(x + 17 * scale, y + 20 * scale, scale)
            elif step == 1:
                self.sprites.images["sound-bottle"].draw(x, y + 2 * sin(elapsed * 4),
                                                      round(43 * scale), round(57 * scale))
            else:
                self.art.draw_object("vault-door", x, y, round(81 * scale))
            self.label.draw(x - 38 * scale, center_y - radius - 23, label, (200, 220, 220))

    def draw_flashlight(self, x, y, scale):
        for offset in range(-9, 10, 3):
            pico.draw_line(x + 6 * scale, y, x + 27 * scale, y + offset * scale, *GOLD, 125)
        pico.draw_rectangle(x - 16 * scale, y - 4 * scale, x + 3 * scale, y + 4 * scale,
                            48, 54, 57, filled=True)
        pico.draw_rectangle(x - 16 * scale, y - 4 * scale, x + 3 * scale, y + 4 * scale, *GOLD)
        pico.draw_rectangle(x + 3 * scale, y - 6 * scale, x + 8 * scale, y + 6 * scale,
                            247, 211, 144, filled=True)

    def draw_caption(self, width, bottom, location, lines, shot):
        left = 48
        pico.draw_line(left, bottom - 1, width - left, bottom - 1, 54, 76, 86)
        pico.draw_line(left, bottom - 1, left + 84, bottom - 1, *GOLD)
        self.label.draw(left, bottom - 26, location, GOLD)
        for index, line in enumerate(lines):
            self.dialogue.draw(left, bottom - 60 - 37 * index, line, (238, 241, 235))
        for index in range(3):
            x = width - left - (3 - index) * 24
            color = GOLD if index == shot else (64, 83, 94)
            pico.draw_rectangle(x, bottom - 28, x + 14, bottom - 26, *color, filled=True)
        self.label.draw(width - left - 135, 35, "Space  건너뛰기", (153, 175, 184))
