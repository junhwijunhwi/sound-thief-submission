import json
from collections import deque
from pathlib import Path

from footsteps import Footsteps


DIRECTIONS = ((0, -1), (1, 0), (0, 1), (-1, 0))
HEARING_RANGE = 4
ECHO_PLACEMENT_RANGE = 5
SHOE_DURATION = 3
DISGUISE_DURATION = 3
VISION_RANGE = 3
SOLID_TILES = "#CGV"
PORTALS = "HS"
BOTTLES = "BD"
TOOLS = "LPK"
RECORDING_REEL = "L"
FLASHLIGHT = "flashlight"
CABINET_NOTE = "note"
FEATHER_SHOES = "feather_shoes"
MAINTENANCE_DISGUISE = "maintenance_disguise"
ABSORPTION_PATCH = "absorption_patch"


class TileMap:
    def __init__(self, tiles):
        self.tiles = tiles
        self.width = len(tiles[0])
        self.height = len(tiles)

    def tile(self, cell):
        x, y = cell
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.tiles[y][x]
        return "#"

    def locate(self, symbols):
        return next(((x, y) for y, row in enumerate(self.tiles)
                     for x, tile in enumerate(row) if tile in symbols), None)

    def search(self, start, limit=None):
        """통과 가능한 칸까지의 거리와 최단 경로의 첫 걸음을 구한다."""
        paths = {start: (0, start)}
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            distance, first_step = paths[cell]
            if limit is not None and distance >= limit:
                continue
            x, y = cell
            for dx, dy in DIRECTIONS:
                neighbor = (x + dx, y + dy)
                if neighbor in paths or self.tile(neighbor) in SOLID_TILES:
                    continue
                paths[neighbor] = (distance + 1, neighbor if cell == start else first_step)
                queue.append(neighbor)
        return paths


class HearingGuard:
    kind = "hearing"
    label = "청각형"
    hearing_range = HEARING_RANGE

    def __init__(self, patrol):
        self.patrol = patrol
        self.patrol_index = 0
        self.position = patrol[0]
        self.sound_target = None
        self.mode = "순찰"

    def advance(self, tile_map, sound_cells, occupied=()):
        paths = tile_map.search(self.position)
        self.follow_sound_or_patrol(paths, self.hear(paths, sound_cells), occupied)

    def hear(self, paths, sound_cells):
        if not self.hearing_range:
            return None
        # 같은 거리에서는 먼저 전달된 소리가 우선이다.
        audible = [
            cell for cell in sound_cells
            if cell in paths and paths[cell][0] <= self.hearing_range
        ]
        return min(audible, key=lambda cell: paths[cell][0], default=None)

    def follow_sound_or_patrol(self, paths, audible, occupied):
        if audible is not None:
            self.sound_target = audible

        if self.sound_target is not None:
            self.mode = "소리 조사"
            next_cell = paths[self.sound_target][1]
            if next_cell not in occupied:
                self.position = next_cell
            if self.position == self.sound_target:
                self.sound_target = None
            return

        patrol_cell = self.patrol[self.patrol_index]
        if self.position != patrol_cell:
            self.mode = "순찰 복귀"
            next_cell = paths[patrol_cell][1]
            if next_cell not in occupied:
                self.position = next_cell
            return

        self.mode = "순찰"
        next_index = (self.patrol_index + 1) % len(self.patrol)
        next_cell = paths[self.patrol[next_index]][1]
        if next_cell not in occupied:
            self.patrol_index = next_index
            self.position = next_cell


class VisualGuard(HearingGuard):
    kind = "visual"
    label = "시각형"
    hearing_range = 0

    def __init__(self, patrol, facing):
        super().__init__(patrol)
        self.facing = facing
        self.last_seen = None

    def sight(self, tile_map):
        x, y = self.position
        dx, dy = self.facing
        visible = set()
        for depth in range(1, VISION_RANGE + 1):
            for side in (-1, 0, 1):
                cell = (x + dx * depth - dy * side, y + dy * depth + dx * side)
                previous = self.position
                for step in range(1, depth + 1):
                    offset = side if 2 * step >= depth else 0
                    sample = (x + dx * step - dy * offset, y + dy * step + dx * offset)
                    if tile_map.tile(sample) in SOLID_TILES:
                        break
                    # A diagonal ray cannot pass between two touching walls.
                    if (previous[0] != sample[0] and previous[1] != sample[1]
                            and tile_map.tile((previous[0], sample[1])) in SOLID_TILES
                            and tile_map.tile((sample[0], previous[1])) in SOLID_TILES):
                        break
                    previous = sample
                else:
                    visible.add(cell)
        return visible

    def advance(self, tile_map, sound_cells, occupied=(), *, player, disguised):
        old_position = self.position
        paths = tile_map.search(self.position)
        sees_player = player in self.sight(tile_map) and (not disguised or self.last_seen is not None)
        audible = None
        if sees_player:
            self.last_seen = player
            self.sound_target = None
        else:
            audible = self.hear(paths, sound_cells)
            if audible is not None:
                self.last_seen = None
        if self.last_seen is None:
            self.follow_sound_or_patrol(paths, audible, occupied)
        else:
            self.mode = "시각 추적" if sees_player else "마지막 위치 조사"
            next_cell = paths[self.last_seen][1]
            if next_cell not in occupied:
                self.position = next_cell
            if self.position == self.last_seen and not sees_player:
                self.last_seen = None
        if self.position != old_position:
            self.facing = tuple(a - b for a, b in zip(self.position, old_position))


class HybridGuard(VisualGuard):
    kind = "hybrid"
    label = "복합형"
    hearing_range = HEARING_RANGE


class Area:
    def __init__(self, data, layout_number=1):
        self.name = data.get("area_name", "지상")
        self.map = TileMap(data["tiles"])
        self.start = tuple(data["player_start"])
        self.portal = self.map.locate(PORTALS)
        self.hatch_revealed = self.portal is not None and self.map.tile(self.portal) == "S"
        clue = data.get("clue")
        self.clue_cell = tuple(clue["cell"]) if clue else None
        self.clue_text = clue["text"] if clue else ""
        patrols = [data["guard_patrol"]] if "guard_patrol" in data else []
        patrols.extend(data.get("extra_guard_patrols", []))
        self.guards = [HearingGuard(tuple(map(tuple, patrol))) for patrol in patrols]
        for guard_type in (VisualGuard, HybridGuard):
            self.guards.extend(
                guard_type(tuple(map(tuple, guard["patrol"])), tuple(guard["facing"]))
                for guard in data.get(f"{guard_type.kind}_guards", ())
            )
        self.collected = set()
        self.patches = set()
        self.items = {tuple(entry["cell"]): entry["item"] for entry in data.get("items", [])}
        containers = data.get("containers", ())
        self.containers = {tuple(entry["cell"]): entry["contents"] for entry in containers}
        self.container_notes = {
            tuple(entry["cell"]): entry.get("alternate_text", entry["text"]) if layout_number == 2 else entry["text"]
            for entry in containers if entry["contents"] == CABINET_NOTE
        }
        self.opened_containers = set()


class Game:
    def __init__(self, map_path):
        data = json.loads(Path(map_path).read_text(encoding="utf-8"))
        self.name = data.get("name", "1주차 테스트 맵")
        self.briefing = data.get("briefing", "소리 병을 챙겨 출구로 돌아오세요.")
        self.entry_warning = data.get("entry_warning", "")
        self.entry_hint = data.get("entry_hint", self.briefing)
        self.par_turns = data.get("par_turns")
        self.alternate_layout = data.get("alternate_layout")
        self.layout_number = 1
        self.recording_limit = data.get("recording_limit", 0)
        self.shoe_supply = data.get("feather_shoes", 0)
        self.disguise_supply = data.get("disguises", 0)
        self.requires_flashlight = bool(data.get("annex")) and any(
            entry["contents"] == FLASHLIGHT for entry in data.get("containers", ())
        )
        self.start = tuple(data["player_start"])
        self.area_data = [data]
        if data.get("annex"):
            annex_path = Path(map_path).with_name(data["annex"])
            self.area_data.append(json.loads(annex_path.read_text(encoding="utf-8")))
        self.reset()

    @property
    def area(self):
        return self.areas[self.area_index]

    @property
    def map(self):
        return self.area.map

    @property
    def guards(self):
        return self.area.guards

    @property
    def guard(self):
        return self.guards[0]

    @property
    def clear_grade(self):
        if self.result != "성공" or not self.grade_limits:
            return None
        return next((grade for grade, limit in self.grade_limits if self.turn <= limit), "C")

    @property
    def can_change_layout(self):
        return self.alternate_layout is not None and (self.turn == 0 or self.result is not None)

    @property
    def at_open_portal(self):
        return len(self.areas) == 2 and self.area.hatch_revealed and self.player == self.area.portal

    @property
    def portal_locked(self):
        return self.area_index == 0 and self.requires_flashlight and not self.has_flashlight

    @property
    def underground(self):
        return self.area_index != 0 and self.requires_flashlight

    def reset(self, *, change_layout=False):
        if change_layout and self.can_change_layout:
            self.layout_number = 3 - self.layout_number
        self.areas = [Area(data, self.layout_number) for data in self.area_data]
        target = self.par_turns
        if self.layout_number == 2:
            self.apply_alternate_layout()
            target = self.alternate_layout["par_turns"]
        self.grade_limits = (
            ("S", target),
            ("A", target + (target + 9) // 10),
            ("B", target + (target + 3) // 4),
        ) if target else ()
        self.area_index = 0
        self.player = self.start
        self.captured_by = None
        self.shoes_left = self.shoe_supply
        self.shoe_turns = 0
        self.shoes_ready = False
        self.disguises_left = self.disguise_supply
        self.disguise_turns = 0
        self.disguise_ready = False
        self.turn = 0
        self.has_bottle = False
        self.has_flashlight = False
        self.patch_supply = 0
        self.pickup = None
        self.notice = ""
        self.clear_sound()
        self.result = None
        self.blocked = False
        self.footsteps = Footsteps(self.recording_limit) if self.recording_limit else None

    def apply_alternate_layout(self):
        layout = self.alternate_layout
        main = self.areas[0]
        if "clue_text" in layout:
            main.clue_text = layout["clue_text"]
        bottle_cell = tuple(layout["bottle"])
        if "flashlight" in layout:
            light_cell = tuple(layout["flashlight"])
            original_light = next(cell for cell, item in main.containers.items() if item == FLASHLIGHT)
            main.containers[original_light], main.containers[light_cell] = main.containers[light_cell], FLASHLIGHT
            containers = self.areas[-1].containers
            original_bottle = next(cell for cell, item in containers.items() if item == "B")
            containers[original_bottle], containers[bottle_cell] = containers[bottle_cell], "B"
        else:
            x, y = main.map.locate("B")
            bx, by = bottle_cell
            tiles = [list(row) for row in main.map.tiles]
            tiles[y][x], tiles[by][bx] = tiles[by][bx], tiles[y][x]
            main.map.tiles = ["".join(row) for row in tiles]

    def clear_sound(self):
        self.player_step_audible = False
        self.sound_origin = None
        self.sound_area = set()
        self.echo_area = set()

    def can_read_clue(self):
        cell = self.area.clue_cell
        return cell is not None and sum(abs(a - b) for a, b in zip(cell, self.player)) <= 1

    def read_clue(self):
        if self.result is not None or not self.can_read_clue():
            return False
        self.notice = self.area.clue_text
        return True

    def can_reveal_hatch(self):
        portal = self.area.portal
        return (portal is not None and not self.area.hatch_revealed
                and sum(abs(a - b) for a, b in zip(portal, self.player)) <= 1)

    def interact(self):
        """숨은 입구를 발견하거나 계단·통로에서 연결 구역으로 이동한다."""
        portal = self.area.portal
        if self.result is not None or portal is None or len(self.areas) != 2:
            return False
        if self.can_reveal_hatch():
            self.area.hatch_revealed = True
            if self.portal_locked:
                self.notice = "숨은 철문을 찾았다. 진열실 서랍에서 손전등을 챙기세요."
            else:
                self.notice = "숨은 철문을 찾았다. 철문 위에서 F를 눌러 내려가세요."
        elif self.at_open_portal:
            if self.portal_locked:
                self.notice = "아래가 너무 어둡다. 지상 서랍을 열어 손전등을 찾으세요."
                return False
            destination = self.areas[1 - self.area_index]
            self.area_index = 1 - self.area_index
            self.player = destination.portal
            self.clear_sound()
            self.blocked = False
            self.pickup = None
            if self.footsteps is not None:
                self.footsteps.remaining.clear()
                self.footsteps.last_echo = None
            if self.underground:
                self.notice = f"{destination.name}에 도착했다. 손전등을 켰다."
            else:
                self.notice = f"{destination.name}에 도착했다."
            return True
        return False

    def lay_patch(self):
        tile = self.map.tile(self.player)
        if self.result is not None or not self.patch_supply or tile != "." or self.player in self.area.patches:
            return
        self.patch_supply -= 1
        self.area.patches.add(self.player)
        self.notice = "흡음 패치 설치. 이 칸을 밟아도 발소리가 나지 않는다."

    def nearby_container(self, facing):
        x, y = self.player
        adjacent = [(x + dx, y + dy) for dx, dy in (facing, *DIRECTIONS)]
        return next((cell for cell in adjacent if cell in self.area.containers
                     and cell not in self.area.opened_containers), None)

    def open_container(self, cell):
        if (cell not in self.area.containers or cell in self.area.opened_containers
                or sum(abs(a - b) for a, b in zip(cell, self.player)) != 1):
            return
        self.act((0, 0), use_prepared_items=False, container=cell)

    def collect(self, tile):
        item = self.area.items.get(self.player)
        if self.player in self.area.collected or (item is None and tile not in BOTTLES + TOOLS):
            return
        self.area.collected.add(self.player)
        self.award(item if item is not None else tile)

    def award(self, tile):
        self.pickup = tile
        if tile == FLASHLIGHT:
            self.has_flashlight = True
            self.notice = "손전등을 찾았다! 이제 지하 입구에서 F를 눌러 내려갈 수 있다."
        elif tile == "B":
            self.has_bottle = True
            self.notice = "맑은 화음. 진짜 소리 병을 찾았다!"
        elif tile == "D":
            self.notice = "텅 빈 금속음. 가짜 병이다. 경비가 소리를 들을 수 있다!"
        elif tile == RECORDING_REEL:
            self.footsteps.limit += 1
            self.notice = "확장 릴 획득. 발자국을 한 칸 더 녹음할 수 있다."
        elif tile == FEATHER_SHOES:
            self.shoes_left += 1
            self.notice = "깃털 신발 획득. Z로 사용을 준비하세요."
        elif tile == MAINTENANCE_DISGUISE:
            self.disguises_left += 1
            self.notice = "정비 로봇 분장 획득. 시야 밖에서 C로 준비하세요."
        elif tile in ("P", ABSORPTION_PATCH):
            self.patch_supply += 2
            self.notice = "흡음 패치 2장 획득. 일반 바닥에서 X로 설치하세요."
        elif tile == "K":
            hall = self.areas[0].map
            hall.tiles = [row.replace("G", ".") for row in hall.tiles]
            self.notice = "하역 레버를 당겼다. 분류장 셔터가 열렸다."

    def echo_reach(self):
        return self.map.search(self.player, ECHO_PLACEMENT_RANGE)

    def can_place_echo(self, start):
        footsteps = self.footsteps
        return (
            self.result is None and footsteps is not None and not footsteps.recording
            and footsteps.directions and not footsteps.remaining
            and start != self.player and start in self.echo_reach()
            and all(start != guard.position for guard in self.guards)
            and all(self.map.tile(cell) not in SOLID_TILES for cell in footsteps.preview(start))
        )

    def place_echo(self, start):
        if not self.can_place_echo(start):
            return
        self.footsteps.remaining.extend(self.footsteps.preview(start)[1:])
        self.act((0, 0), use_prepared_items=False)

    def toggle_shoes(self):
        if self.result is None and self.shoes_left and not self.shoe_turns:
            self.shoes_ready = not self.shoes_ready

    def toggle_disguise(self):
        if self.result is None and self.disguises_left and not self.disguise_turns:
            self.disguise_ready = not self.disguise_ready

    def check_capture(self):
        for index, guard in enumerate(self.guards):
            if self.player == guard.position:
                self.result = "실패"
                self.captured_by = index
                return True
        return False

    def act(self, direction, *, use_prepared_items=True, container=None):
        if self.result is not None:
            return

        dx, dy = direction
        x, y = self.player
        destination = (x + dx, y + dy)
        tile = self.map.tile(destination)
        self.blocked = tile in SOLID_TILES
        if self.blocked:
            return

        if use_prepared_items and self.disguise_ready:
            exposed = any(isinstance(guard, VisualGuard) and self.player in guard.sight(self.map)
                          for guard in self.guards)
            if exposed:
                self.notice = "시야 밖에서 이동하거나 대기하면 분장을 착용합니다."
            else:
                self.disguises_left -= 1
                self.disguise_turns = DISGUISE_DURATION
                self.disguise_ready = False
                self.notice = "정비 로봇 분장을 착용했다."
        disguised = self.disguise_turns > 0
        self.disguise_turns = max(0, self.disguise_turns - 1)
        moved = destination != self.player
        self.player = destination
        self.turn += 1
        self.pickup = None
        self.clear_sound()
        if use_prepared_items and self.shoes_ready:
            self.shoes_left -= 1
            self.shoe_turns = SHOE_DURATION
            self.shoes_ready = False
        silent = self.shoe_turns > 0 or tile == "~" or destination in self.area.patches
        self.shoe_turns = max(0, self.shoe_turns - 1)
        if self.check_capture():
            return

        if container is None:
            self.collect(tile)
        else:
            self.area.opened_containers.add(container)
            contents = self.area.containers[container]
            if contents == "empty":
                self.notice = "보관함을 열었지만 비어 있다."
            elif contents == CABINET_NOTE:
                self.pickup = contents
                self.notice = self.area.container_notes[container]
            else:
                self.award(contents)
        self.player_step_audible = moved and not silent
        sound = [destination] if self.player_step_audible or self.pickup == "D" or container is not None else []
        if sound:
            self.sound_origin = destination
            self.sound_area.update(self.map.search(destination, HEARING_RANGE))
        if self.footsteps is not None:
            if moved:
                self.footsteps.record_move(direction)
            echo = self.footsteps.advance()
            if echo is not None:
                sound.append(echo)
                self.echo_area.update(self.map.search(echo, HEARING_RANGE))
                self.sound_area.update(self.echo_area)
        occupied = {guard.position for guard in self.guards}
        threshold = {self.area.portal} if self.area.hatch_revealed else set()
        for guard in self.guards:
            occupied.remove(guard.position)
            if isinstance(guard, VisualGuard):
                guard.advance(self.map, sound, occupied | threshold, player=self.player, disguised=disguised)
            else:
                guard.advance(self.map, sound, occupied | threshold)
            occupied.add(guard.position)

        if not self.check_capture() and tile == "E" and self.has_bottle:
            self.result = "성공"
