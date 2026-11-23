import pico2d as pico

from animation import Actor, TurnAnimation, Walk
from game import BOTTLES, Game
from game_world import World
from play_view import MAP_BOTTOM, MARGIN, ROOT, TILE_SIZE, PlayView


MOVES = {
    pico.SDLK_w: (0, -1), pico.SDLK_UP: (0, -1),
    pico.SDLK_d: (1, 0), pico.SDLK_RIGHT: (1, 0),
    pico.SDLK_s: (0, 1), pico.SDLK_DOWN: (0, 1),
    pico.SDLK_a: (-1, 0), pico.SDLK_LEFT: (-1, 0),
    pico.SDLK_SPACE: (0, 0),
}
MAP_FILES = ("night-vault.json", "soundproof-lab.json", "cargo-sorting.json", "week1.json")
MAP_KEYS = (pico.SDLK_1, pico.SDLK_2, pico.SDLK_3, pico.SDLK_4)


class PlayMode:
    def __init__(self, map_path=None, *, week1_demo=False):
        self.week1_demo = week1_demo
        filenames = ("week1.json",) if week1_demo else MAP_FILES
        self.maps = [Game(ROOT / "maps" / filename) for filename in filenames]
        self.game = self.maps[0] if map_path is None else Game(map_path)
        if week1_demo:
            self.game.recording_limit = 0
        self.world = World()
        self.bottle_sounds = {}
        loaded_areas = [area for game in [*self.maps, self.game] for area in game.areas]
        self.canvas_size = (
            max(area.map.width for area in loaded_areas) * TILE_SIZE + 2 * MARGIN,
            MAP_BOTTOM + max(area.map.height for area in loaded_areas) * TILE_SIZE + 70,
        )

    def init(self):
        self.reset()
        for tile, filename in (("B", "bottle-chime.wav"), ("D", "bottle-rattle.wav")):
            try:
                self.bottle_sounds[tile] = pico.load_wav(str(ROOT / "assets" / "audio" / filename))
            except OSError:
                # 화면 안내로도 병의 소리를 구분할 수 있다.
                self.bottle_sounds[tile] = None
        view = PlayView()
        self.world.add_object(view.draw_board, 0)
        self.world.add_object(view.draw_actors, 1)
        self.world.add_object(view.draw_hud, 2)

    def finish(self):
        self.world.clear()
        self.bottle_sounds.clear()

    def reset(self):
        self.game.reset()
        self.sync_area()

    def sync_area(self):
        self.player = Actor(self.game.player)
        self.guards = [Actor(guard.position) for guard in self.game.guards]
        self.animation = None
        self.elapsed = 0
        self.pending_move = None
        self.pending_container = None
        self.placing_echo = False
        self.echo_start = None
        self.confirm_echo = False
        self.pending_bottle_sound = None

    def handle_events(self):
        for event in pico.get_events():
            if event.type == pico.SDL_QUIT:
                return False
            if event.type != pico.SDL_KEYDOWN:
                continue
            if event.key == pico.SDLK_ESCAPE:
                if self.placing_echo:
                    self.placing_echo = False
                    self.confirm_echo = False
                    continue
                return False
            if event.key == pico.SDLK_r:
                self.reset()
            elif not self.week1_demo and event.key in MAP_KEYS:
                self.game = self.maps[MAP_KEYS.index(event.key)]
                self.reset()
            elif event.key == pico.SDLK_RETURN and self.has_next_stage():
                self.game = self.maps[self.maps.index(self.game) + 1]
                self.reset()
            elif self.game.result is not None:
                continue
            elif self.placing_echo:
                if not self.confirm_echo:
                    if event.key in MOVES and MOVES[event.key] != (0, 0):
                        dx, dy = MOVES[event.key]
                        x, y = self.game.player
                        self.echo_start = (x + dx, y + dy)
                    elif event.key == pico.SDLK_RETURN:
                        self.confirm_echo = self.game.can_place_echo(self.echo_start)
            elif self.pending_container is not None:
                continue
            elif event.key in MOVES and self.pending_move is None:
                self.pending_move = MOVES[event.key]
            elif self.animation is None and self.pending_move is None and event.key == pico.SDLK_f:
                area = self.game.area
                was_revealed = area.hatch_revealed
                if self.game.interact():
                    self.sync_area()
                elif was_revealed == area.hatch_revealed:
                    self.pending_container = self.game.nearby_container(self.player.facing)
            elif self.animation is None and self.pending_move is None and event.key == pico.SDLK_x:
                self.game.lay_patch()
            elif event.key == pico.SDLK_z and self.pending_move is None:
                self.game.toggle_shoes()
            elif self.game.footsteps is not None and self.animation is None and self.pending_move is None:
                footsteps = self.game.footsteps
                if event.key == pico.SDLK_q:
                    footsteps.toggle()
                elif event.key == pico.SDLK_e and footsteps.directions and not footsteps.recording and not footsteps.remaining:
                    x, y = self.game.player
                    adjacent = [(x + dx, y + dy) for dx, dy in ((1, 0), (0, -1), (-1, 0), (0, 1))]
                    self.echo_start = next((cell for cell in adjacent if self.game.can_place_echo(cell)), adjacent[0])
                    self.placing_echo = True
        return True

    def has_next_stage(self):
        return (
            not self.week1_demo and self.animation is None and self.game.result == "성공"
            and self.game in self.maps[:2]
        )

    def update(self, now):
        if (self.animation is not None and self.pending_bottle_sound is not None
                and now - self.animation.started >= self.animation.player.duration):
            sound = self.bottle_sounds[self.pending_bottle_sound]
            if sound is not None:
                sound.play()
            self.pending_bottle_sound = None
        if self.animation is not None and now - self.animation.started >= self.animation.duration:
            self.animation = None
        if self.animation is None and (self.pending_move is not None or self.confirm_echo
                                       or self.pending_container is not None):
            self.advance_turn(now)
        self.elapsed = now - self.animation.started if self.animation is not None else 0

    def advance_turn(self, now):
        game = self.game
        previous_turn = game.turn
        if self.confirm_echo:
            game.place_echo(self.echo_start)
            self.placing_echo = False
            self.confirm_echo = False
        elif self.pending_container is not None:
            game.open_container(self.pending_container)
            self.pending_container = None
        else:
            game.act(self.pending_move)
        self.pending_move = None
        if game.turn == previous_turn:
            return

        player_walk = Walk.between(self.player.cell, game.player, self.player.facing)
        guard_walks = [
            Walk.between(actor.cell, guard.position, actor.facing)
            for actor, guard in zip(self.guards, game.guards)
        ]
        bottle_pickup = game.pickup is not None and game.pickup in BOTTLES
        animation = TurnAnimation(now, player_walk, guard_walks, bottle_pickup, game.result == "실패")
        if bottle_pickup:
            self.pending_bottle_sound = game.pickup
        self.player = Actor(game.player, player_walk.facing)
        self.guards = [Actor(walk.end, walk.facing) for walk in guard_walks]
        self.animation = animation if animation.duration else None

    def render(self):
        pico.clear_canvas()
        self.world.render(self)
        pico.update_canvas()
