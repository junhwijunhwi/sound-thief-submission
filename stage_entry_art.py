from math import pi, sin

import pico2d as pico


def draw_lab(art, x, y, elapsed):
    for index in range(12):
        panel = x + 20 + index * 37
        pico.draw_rectangle(panel, y + 30, panel + 32, y + 136, 23, 49, 61, filled=True)
        for stripe in range(4, 30, 6):
            pico.draw_line(panel + stripe, y + 33, panel + stripe, y + 133, 30, 63, 75)
    pico.draw_line(x + 48, y + 114, x + 428, y + 114, 36, 87, 96)
    last_y = y + 114
    for offset in range(0, 381, 4):
        strength = 21 * sin(offset / 380 * pi) ** 2
        next_y = y + 114 + strength * sin(offset * 0.18 - elapsed * 6) * sin(offset * 0.054)
        if offset:
            pico.draw_line(x + 44 + offset, last_y, x + 48 + offset, next_y, 71, 187, 180)
        last_y = next_y
    art.draw_object("monitor-speaker", x + 159, y + 55, 65)
    art.draw_object("acoustic-dish", x + 259, y + 70, 128)
    art.draw_object("sample-chamber", x + 383, y + 67, 94)


def draw_cargo(art, x, y, elapsed):
    for offset in (55, 178, 301, 424):
        pico.draw_rectangle(x + offset, y + 17, x + offset + 7, y + 150, 75, 54, 42, filled=True)
        beam_end = min(offset + 66, 457)
        pico.draw_line(x + offset, y + 133, x + beam_end, y + 133 + (beam_end - offset) / 3,
                       103, 75, 54)
    pico.draw_line(x + 6, y + 137, x + 452, y + 137, 129, 88, 51)
    art.draw_object("dock-shutter", x + 251, y + 86, 157)
    art.draw_object("dock-shutter", x + 386, y + 86, 118)
    lamp = round(166 + 46 * sin(elapsed * 3.6))
    pico.draw_rectangle(x + 331, y + 110, x + 337, y + 115, lamp, 105, 51, filled=True)
    for offset in range(88, 428, 21):
        for stripe in range(4):
            pico.draw_line(x + offset + stripe, y + 11, x + offset + stripe + 8, y + 20, 142, 102, 50)
    art.draw_object("strapped-crate", x + 171, y + 47, 73)
    art.draw_object("wood-crate", x + 214, y + 65, 69)
    art.draw_object("forklift", x + 323, y + 59, 153)
    art.draw_object("oil-drum", x + 417, y + 48, 48)


def draw_inspection(art, x, y, elapsed):
    for offset in (148, 315, 429):
        pico.draw_rectangle(x + offset, y + 24, x + offset + 16, y + 144, 52, 55, 87, filled=True)
        pico.draw_line(x + offset + 11, y + 36, x + offset + 11, y + 135, 120, 128, 195)
    for height in (43, 65, 87):
        pico.draw_line(x + 51, y + height, x + 447, y + height, 85, 88, 139)
    beam = y + 75 + 19 * sin(elapsed * 2.2)
    pico.draw_line(x + 103, beam, x + 442, beam + 12, 213, 131, 203)
    pico.draw_line(x + 103, beam + 1, x + 442, beam + 13, 132, 104, 170)
    art.draw_object("sample-chamber", x + 215, y + 76, 95)
    art.draw_object("display-case", x + 317, y + 42, 107)
    art.draw_object("scope-console", x + 415, y + 40, 74)


def draw_control(art, x, y, elapsed):
    for index in range(3):
        left = x + 117 + index * 109
        bottom = y + 78
        pico.draw_rectangle(left - 2, bottom - 2, left + 100, bottom + 63, 48, 87, 83, filled=True)
        pico.draw_rectangle(left + 2, bottom + 2, left + 96, bottom + 59, 9, 31, 36, filled=True)
        for offset in range(12, 96, 15):
            pico.draw_line(left + offset, bottom + 5, left + offset, bottom + 55, 23, 62, 65)
        for row in (16, 31, 46):
            pico.draw_line(left + 5, bottom + row, left + 93, bottom + row, 23, 62, 65)
        for offset in range(8, 86, 12):
            curve = 12 * sin(offset * 0.11 + index * 2 + elapsed * 0.9)
            next_curve = 12 * sin((offset + 12) * 0.11 + index * 2 + elapsed * 0.9)
            pico.draw_line(left + offset, bottom + 31 + curve,
                           left + offset + 12, bottom + 31 + next_curve, 82, 181, 156)
    art.draw_object("scope-console", x + 168, y + 41, 91)
    art.draw_object("scope-console", x + 279, y + 42, 100)
    art.draw_object("scope-console", x + 393, y + 41, 91)


THEMES = {
    "방음 실험실": ((13, 33, 48), (33, 62, 73), (116, 211, 207), draw_lab),
    "화물 분류장": ((41, 29, 24), (68, 49, 37), (229, 167, 94), draw_cargo),
    "광학 검사실": ((26, 26, 47), (51, 48, 79), (170, 171, 245), draw_inspection),
    "중앙 관제실": ((11, 35, 39), (29, 57, 60), (116, 211, 175), draw_control),
}


def draw_stage_entry_art(name, art, left, right, bottom, top, elapsed):
    background, floor, accent, draw_scene = THEMES[name]
    pico.draw_rectangle(left, bottom, right, top, *background, filled=True)
    pico.draw_rectangle(left, bottom, right, bottom + 27, *floor, filled=True)
    draw_scene(art, right - 466, bottom, elapsed)
    return accent
