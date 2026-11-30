import os
from pathlib import Path

import pico2d as pico
from pico2d import pico2d as canvas


PAUSE_OPTIONS = ("계속하기", "다시 시작", "타이틀로 돌아가기")
GOLD = (230, 189, 121)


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

    def draw_pause(self, location, selected):
        width, height = pico.get_canvas_width(), pico.get_canvas_height()
        # Pico2D는 기본적으로 사각형의 알파를 혼합하지 않는다.
        pico.SDL_SetRenderDrawBlendMode(canvas.renderer, pico.SDL_BLENDMODE_BLEND)
        try:
            pico.draw_rectangle(0, 0, width - 1, height - 1, 7, 13, 23, 178, filled=True)
        finally:
            pico.SDL_SetRenderDrawBlendMode(canvas.renderer, pico.SDL_BLENDMODE_NONE)

        left, right = width // 2 - 176, width // 2 + 176
        bottom, top = height // 2 - 169, height // 2 + 169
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
