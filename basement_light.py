"""손전등과 경비의 광원을 지하 맵 위에 합성한다."""

from ctypes import c_ubyte
from math import hypot

from pico2d import pico2d as sdl

from game import DIRECTIONS


SAMPLES = 8
DARK = (6, 9, 20, 240)


def make_stamp(radius, *, facing=None):
    samples = round(radius * SAMPLES)
    points = []
    for y in range(-samples, samples + 1):
        for x in range(-samples, samples + 1):
            distance = hypot(x, y) / SAMPLES
            if facing is None:
                light = 0.82 * max(0.0, 1.0 - (distance / radius) ** 1.6) ** 1.8
            else:
                near = max(0.0, 1.0 - (distance / 1.55) ** 2) ** 1.2
                alignment = (x * facing[0] + y * facing[1]) / (distance * SAMPLES) if distance else 1.0
                cone = max(0.0, min(1.0, (alignment - 0.56) / 0.25))
                beam = cone * max(0.0, 1.0 - (distance / radius) ** 2) ** 1.1
                light = max(near, beam)
            shade = DARK[3] - round(229 * light)
            if shade < DARK[3]:
                points.append((x, y, shade))
    return points


def create_texture(width, height, access):
    texture = sdl.SDL_CreateTexture(sdl.renderer, sdl.SDL_PIXELFORMAT_RGBA32, access, width, height)
    if not texture:
        raise RuntimeError(f"조명 텍스처를 만들지 못했습니다. {sdl.SDL_GetError()!r}")
    sdl.SDL_SetTextureBlendMode(texture, sdl.SDL_BLENDMODE_BLEND)
    sdl.SDL_SetTextureScaleMode(texture, sdl.SDL_ScaleModeLinear)
    return texture


def upload(texture, rgba, width):
    pixels = (c_ubyte * len(rgba)).from_buffer(rgba)
    if sdl.SDL_UpdateTexture(texture, None, pixels, width * 4) != 0:
        raise RuntimeError(f"조명 텍스처를 갱신하지 못했습니다. {sdl.SDL_GetError()!r}")


class BasementLight:
    def __init__(self):
        self.flashlight = {direction: make_stamp(3.7, facing=direction) for direction in DIRECTIONS}
        self.guard_light = make_stamp(1.35)
        self.mask = None
        self.mask_size = (0, 0)
        self.halo = None
        self.pose_key = None

    def close(self):
        if self.mask:
            sdl.SDL_DestroyTexture(self.mask)
            self.mask = None
            self.pose_key = None
        if self.halo:
            sdl.SDL_DestroyTexture(self.halo)
            self.halo = None

    @staticmethod
    def sample_position(cell):
        return tuple(round((coordinate + 0.5) * SAMPLES - 0.5) for coordinate in cell)

    def update_mask(self, width, height, player, guards, has_flashlight):
        position = self.sample_position(player.cell) if player is not None and has_flashlight else None
        direction = player.facing if position is not None else None
        guard_positions = tuple(self.sample_position(guard.cell) for guard in guards)
        pose_key = (width, height, position, direction, guard_positions)
        if self.pose_key == pose_key:
            return

        if self.mask_size != (width, height) or not self.mask:
            if self.mask:
                sdl.SDL_DestroyTexture(self.mask)
                self.mask = None
            self.mask = create_texture(width, height, sdl.SDL_TEXTUREACCESS_STREAMING)
            self.mask_size = (width, height)
        rgba = bytearray(bytes(DARK) * (width * height))
        lights = [(cell, self.guard_light) for cell in guard_positions]
        if position is not None:
            lights.append((position, self.flashlight[direction]))
        # 각 픽셀에 닿는 광원 중 가장 밝은 값을 사용한다.
        for (cx, cy), stamp in lights:
            for dx, dy, shade in stamp:
                x, y = cx + dx, cy + dy
                if 0 <= x < width and 0 <= y < height:
                    alpha = (y * width + x) * 4 + 3
                    if shade < rgba[alpha]:
                        rgba[alpha] = shade
        upload(self.mask, rgba, width)
        self.pose_key = pose_key

    def draw(self, columns, rows, board, player, guards, has_flashlight):
        self.update_mask(columns * SAMPLES, rows * SAMPLES, player, guards, has_flashlight)
        sdl.SDL_RenderCopy(sdl.renderer, self.mask, None, board)

    def draw_guard_glow(self, x, y, size):
        if not self.halo:
            samples = 48
            radius = samples / 2
            rgba = bytearray()
            for row in range(samples):
                for col in range(samples):
                    distance = hypot(col + 0.5 - radius, row + 0.5 - radius) / radius
                    alpha = round(122 * max(0.0, 1.0 - distance) ** 2)
                    rgba.extend((255, 151, 53, alpha))
            self.halo = create_texture(samples, samples, sdl.SDL_TEXTUREACCESS_STATIC)
            upload(self.halo, rgba, samples)
        diameter = size * 2.35
        dest = sdl.to_sdl_rect(x - diameter / 2, y - diameter / 2, diameter, diameter)
        sdl.SDL_RenderCopy(sdl.renderer, self.halo, None, dest)
