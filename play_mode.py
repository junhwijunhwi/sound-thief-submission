import pico2d as pico

from animation import Actor, TurnAnimation, Walk
from game import BOTTLES, CABINET_NOTE, Game, VisualGuard
from game_menu import CLEAR_CHIME, CLEAR_DURATION, ITEM_GUIDES, PAUSE_OPTIONS, MenuView
from game_world import World
from opening import INTRO_CHIME, INTRO_DURATION, OpeningView
from play_view import MAP_BOTTOM, MAP_TOP_MARGIN, MARGIN, MAX_CANVAS_SIZE, ROOT, TILE_SIZE, PlayView
from stage_guide import StageGuide


MOVES = {
    pico.SDLK_w: (0, -1), pico.SDLK_UP: (0, -1),
    pico.SDLK_d: (1, 0), pico.SDLK_RIGHT: (1, 0),
    pico.SDLK_s: (0, 1), pico.SDLK_DOWN: (0, 1),
    pico.SDLK_a: (-1, 0), pico.SDLK_LEFT: (-1, 0),
    pico.SDLK_SPACE: (0, 0),
}
STAGES = (
    ("night-vault.json", pico.SDLK_1),
    ("soundproof-lab.json", pico.SDLK_2),
    ("cargo-sorting.json", pico.SDLK_3),
    ("inspection-hall.json", pico.SDLK_4),
    ("signal-center.json", pico.SDLK_5),
)
MAPS = (*STAGES, ("week1.json", pico.SDLK_6))
MAP_KEYS = tuple(key for _, key in MAPS)


class PlayMode:
    def __init__(self, map_path=None, *, week1_demo=False, show_title=False):
        self.week1_demo = week1_demo
        self.show_title = show_title
        filenames = ("week1.json",) if week1_demo else tuple(filename for filename, _ in MAPS)
        self.maps = [Game(ROOT / "maps" / filename) for filename in filenames]
        self.game = self.maps[0] if map_path is None else Game(map_path)
        self.start_game = self.game
        if week1_demo:
            self.game.recording_limit = 0
        self.world = World()
        self.view = None
        self.opening = None
        self.echo_sound = None
        self.player_step_sound = None
        self.guide = StageGuide()
        self.guide_time = 0.0
        self.bottle_sounds = {}
        self.seen_item_guides = set()
        loaded_areas = [area for game in [*self.maps, self.game] for area in game.areas]
        self.canvas_size = (
            min(MAX_CANVAS_SIZE[0], max(area.map.width for area in loaded_areas) * TILE_SIZE + 2 * MARGIN),
            min(MAX_CANVAS_SIZE[1], max(area.map.height for area in loaded_areas) * TILE_SIZE
                + MAP_BOTTOM + MAP_TOP_MARGIN),
        )

    def init(self):
        self.reset()
        self.screen = "title" if self.show_title else "play"
        self.pause_selection = 0
        self.menu = MenuView(ROOT / "assets" / "ui" / "title-screen.png")
        for tile, filename in (("B", "bottle-chime.wav"), ("D", "bottle-rattle.wav")):
            try:
                self.bottle_sounds[tile] = pico.load_wav(str(ROOT / "assets" / "audio" / filename))
            except OSError:
                # 화면 안내로도 병의 소리를 구분할 수 있다.
                self.bottle_sounds[tile] = None
        self.view = PlayView()
        for attribute, filename in (("echo_sound", "echo-step.wav"), ("player_step_sound", "player-step.wav")):
            try:
                sound = pico.load_wav(str(ROOT / "assets" / "audio" / filename))
            except OSError:
                sound = None
            setattr(self, attribute, sound)
        if self.show_title and not self.week1_demo and self.start_game is self.maps[0]:
            self.opening = OpeningView(ROOT / "assets" / "ui", self.view.sprites, self.view.art)
        self.world.add_object(self.view.draw_board, 0)
        self.world.add_object(self.view.draw_actors, 1)
        self.world.add_object(self.view.draw_hud, 2)

    def finish(self):
        self.world.clear()
        self.opening = None
        self.echo_sound = None
        self.player_step_sound = None
        if self.view is not None:
            self.view.close()
            self.view = None
        self.bottle_sounds.clear()
        self.menu = None

    def reset(self, *, change_layout=False):
        self.game.reset(change_layout=change_layout)
        if self.in_first_stage:
            self.guide.reset()
        self.sync_area()

    @property
    def in_first_stage(self):
        return not self.week1_demo and self.game is self.maps[0]

    @property
    def guide_hint(self):
        return self.guide.hint(self) if self.in_first_stage else None

    def sync_area(self):
        self.player = Actor(self.game.player)
        self.guards = [
            Actor(guard.position, guard.facing if isinstance(guard, VisualGuard) else (0, 1))
            for guard in self.game.guards
        ]
        self.animation = None
        self.elapsed = 0
        self.pending_move = None
        self.pending_container = None
        self.placing_echo = False
        self.echo_start = None
        self.confirm_echo = False
        self.pending_bottle_sound = None
        self.pending_item_guide = None
        self.pending_stage_clear = False
        self.resume_animation = False

    def show_recording_guide(self):
        if not self.in_first_stage or not self.guide.enabled or self.guide.recording_guide_seen:
            return False
        self.guide.recording_guide_seen = True
        self.screen = "recording_guide"
        return True

    def handle_events(self):
        events = pico.get_events()
        if any(event.type == pico.SDL_QUIT for event in events):
            return False
        for event in events:
            if event.type != pico.SDL_KEYDOWN:
                continue
            if self.screen == "title":
                if event.key == pico.SDLK_ESCAPE:
                    return False
                if event.key == pico.SDLK_SPACE:
                    self.game = self.start_game
                    self.reset()
                    self.screen = "opening" if self.opening is not None else "play"
                    self.opening_started = None
                    self.opening_elapsed = 0.0
                    return True
                continue
            if self.screen == "opening":
                if event.key in (pico.SDLK_SPACE, pico.SDLK_RETURN, pico.SDLK_ESCAPE):
                    self.screen = "play"
                    return True
                continue
            if self.screen in ("stage_clear", "recording_guide"):
                if event.key in (pico.SDLK_SPACE, pico.SDLK_RETURN, pico.SDLK_ESCAPE):
                    self.resume_animation = self.animation is not None
                    self.screen = "play"
                    return True
                continue
            if self.screen in ("stage_entry", "item_guide"):
                if self.screen == "stage_entry" and event.key == pico.SDLK_t and self.game.can_change_layout:
                    self.reset(change_layout=True)
                    return True
                if (self.screen == "stage_entry" and event.key == pico.SDLK_r
                        and self.stage_entry_previous.clear_grade == "C"):
                    self.game = self.stage_entry_previous
                    self.reset()
                    self.screen = "play"
                    return True
                if event.key in (pico.SDLK_RETURN, pico.SDLK_SPACE):
                    self.pending_item_guide = None
                    self.screen = "play"
                    return True
                continue
            if self.screen == "paused":
                if self.handle_pause_key(event.key):
                    return True
                continue
            if self.screen == "controls":
                if event.key in (pico.SDLK_ESCAPE, pico.SDLK_RETURN):
                    self.screen = "paused"
                    return True
                continue
            if self.pending_item_guide is not None:
                continue
            if self.placing_echo and event.key in (pico.SDLK_e, pico.SDLK_ESCAPE):
                self.placing_echo = False
                self.echo_start = None
                self.confirm_echo = False
                continue
            if event.key == pico.SDLK_ESCAPE:
                self.screen = "paused"
                self.pause_selection = 0
                return True
            if event.key == pico.SDLK_r:
                self.reset()
            elif event.key == pico.SDLK_t and self.game.can_change_layout and self.animation is None:
                self.reset(change_layout=True)
            elif not self.week1_demo and event.key in MAP_KEYS:
                self.game = self.maps[MAP_KEYS.index(event.key)]
                self.reset()
            elif event.key == pico.SDLK_RETURN and self.has_next_stage():
                next_index = self.maps.index(self.game) + 1
                self.stage_entry_previous = self.game
                self.game = self.maps[next_index]
                self.reset()
                self.stage_entry_number = next_index + 1
                self.stage_entry_started = None
                self.stage_entry_elapsed = 0.0
                self.screen = "stage_entry"
                return True
            elif event.key == pico.SDLK_h and self.in_first_stage:
                self.guide.enabled = not self.guide.enabled
            elif self.game.result is not None:
                continue
            elif self.placing_echo:
                if not self.confirm_echo:
                    if event.key in MOVES and MOVES[event.key] != (0, 0):
                        dx, dy = MOVES[event.key]
                        x, y = self.echo_start
                        cell = (x + dx, y + dy)
                        if cell in self.game.echo_reach():
                            self.echo_start = cell
                    elif event.key == pico.SDLK_RETURN:
                        self.confirm_echo = self.game.can_place_echo(self.echo_start)
            elif event.key == pico.SDLK_q and self.game.footsteps is not None:
                self.game.footsteps.toggle()
                if self.show_recording_guide():
                    return True
            elif self.pending_container is not None:
                continue
            elif event.key in MOVES and self.pending_move is None:
                self.pending_move = MOVES[event.key]
            elif self.animation is None and self.pending_move is None and event.key == pico.SDLK_f:
                area = self.game.area
                was_revealed = area.hatch_revealed
                at_portal = self.game.at_open_portal
                if self.game.interact():
                    self.sync_area()
                elif not at_portal and was_revealed == area.hatch_revealed:
                    if self.game.read_clue():
                        if self.in_first_stage:
                            self.guide.read_note = True
                            if self.show_recording_guide():
                                return True
                    else:
                        self.pending_container = self.game.nearby_container(self.player.facing)
            elif self.animation is None and self.pending_move is None and event.key == pico.SDLK_x:
                self.game.lay_patch()
            elif event.key == pico.SDLK_z and self.pending_move is None:
                self.game.toggle_shoes()
            elif event.key == pico.SDLK_c and self.pending_move is None:
                self.game.toggle_disguise()
            elif event.key == pico.SDLK_e and self.game.footsteps is not None and self.pending_move is None:
                footsteps = self.game.footsteps
                if footsteps.directions and not footsteps.recording and not footsteps.remaining:
                    x, y = self.game.player
                    reachable = self.game.echo_reach()
                    nearby = ((x + dx, y + dy) for dx, dy in ((1, 0), (0, -1), (-1, 0), (0, 1)))
                    choices = [cell for cell in dict.fromkeys((*nearby, *reachable))
                               if cell in reachable and cell != self.game.player]
                    self.echo_start = next((cell for cell in choices if self.game.can_place_echo(cell)),
                                           choices[0] if choices else self.game.player)
                    self.placing_echo = True
        return True

    def handle_pause_key(self, key):
        if key == pico.SDLK_UP:
            self.pause_selection = (self.pause_selection - 1) % len(PAUSE_OPTIONS)
        elif key == pico.SDLK_DOWN:
            self.pause_selection = (self.pause_selection + 1) % len(PAUSE_OPTIONS)
        elif key == pico.SDLK_ESCAPE or (key == pico.SDLK_RETURN and self.pause_selection == 0):
            self.resume_animation = self.animation is not None
            self.screen = "play"
            return True
        elif key == pico.SDLK_RETURN:
            if self.pause_selection == 1:
                self.screen = "controls"
            elif self.pause_selection == 2:
                self.reset()
                self.screen = "play"
            else:
                self.reset()
                self.screen = "title"
            return True
        return False

    def has_next_stage(self):
        return (
            not self.week1_demo and self.animation is None and self.game.result == "성공"
            and not self.pending_stage_clear and self.game in self.maps[:len(STAGES) - 1]
        )

    def update(self, now):
        if self.screen == "stage_entry":
            if self.stage_entry_started is None:
                self.stage_entry_started = now
            self.stage_entry_elapsed = now - self.stage_entry_started
            return
        if self.screen == "stage_clear":
            elapsed = now - self.stage_clear_started
            if elapsed >= CLEAR_DURATION:
                self.screen = "play"
                return
            if self.stage_clear_elapsed < CLEAR_CHIME <= elapsed:
                sound = self.bottle_sounds["B"]
                if sound is not None:
                    sound.play()
            self.stage_clear_elapsed = elapsed
            return
        if self.screen == "opening":
            if self.opening_started is None:
                self.opening_started = now
            elapsed = now - self.opening_started
            if elapsed >= INTRO_DURATION:
                self.screen = "play"
                return
            if self.opening_elapsed < INTRO_CHIME <= elapsed:
                sound = self.bottle_sounds["B"]
                if sound is not None:
                    sound.play()
            self.opening_elapsed = elapsed
            return
        if self.screen != "play":
            return
        self.guide_time = now
        if self.resume_animation:
            self.animation.started = now - self.elapsed
            self.resume_animation = False
        if (self.animation is not None and self.pending_bottle_sound is not None
                and now - self.animation.started >= self.animation.player.duration):
            sound = self.bottle_sounds[self.pending_bottle_sound]
            if sound is not None:
                sound.play()
            self.pending_bottle_sound = None
        if self.animation is not None and now - self.animation.started >= self.animation.duration:
            self.animation = None
        if self.animation is None:
            if self.pending_stage_clear:
                self.pending_stage_clear = False
                self.stage_clear_started = now
                self.stage_clear_elapsed = 0.0
                self.screen = "stage_clear"
            elif self.pending_item_guide is not None:
                if self.pending_item_guide != CABINET_NOTE:
                    self.seen_item_guides.add(self.pending_item_guide)
                self.screen = "item_guide"
            elif self.pending_move is not None or self.confirm_echo or self.pending_container is not None:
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
        if game.result is None and (game.pickup == CABINET_NOTE or
                                    (game.pickup in ITEM_GUIDES and game.pickup not in self.seen_item_guides)):
            self.pending_item_guide = game.pickup
        if game.result == "성공" and not self.week1_demo and game in self.maps[:len(STAGES)]:
            self.pending_stage_clear = True

        if game.player_step_audible and self.player_step_sound is not None:
            self.player_step_sound.play()
        if game.echo_area and self.echo_sound is not None:
            self.echo_sound.play()
        if self.in_first_stage:
            self.guide.moved |= self.player.cell != game.player
            self.guide.replayed |= bool(game.echo_area)
            if game.result == "성공":
                self.guide.enabled = False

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
        if self.screen == "title":
            self.menu.draw_title()
        elif self.screen == "opening":
            self.opening.draw(self.opening_elapsed)
        elif self.screen == "stage_entry":
            self.menu.draw_stage_entry(self.game, self.stage_entry_previous, self.stage_entry_number,
                                       self.stage_entry_elapsed, self.view)
        else:
            self.world.render(self)
            if self.screen == "paused":
                location = f"{self.game.name} · {self.game.area.name}" if self.game.area_index else self.game.name
                self.menu.draw_pause(location, self.pause_selection)
            elif self.screen == "controls":
                self.menu.draw_controls(self.week1_demo)
            elif self.screen == "item_guide":
                if self.pending_item_guide == CABINET_NOTE:
                    self.menu.draw_cabinet_note(self.game.notice)
                else:
                    self.menu.draw_item_guide(self.pending_item_guide, self.view.sprites)
            elif self.screen == "stage_clear":
                self.menu.draw_stage_clear(self.game, self.stage_clear_elapsed, self.view)
            elif self.screen == "recording_guide":
                self.menu.draw_recording_guide(self.game.footsteps.limit, self.view.sprites)
        pico.update_canvas()
