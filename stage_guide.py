"""1스테이지의 실제 조작과 진행 상황에 맞춰 안내를 고른다."""

from dataclasses import dataclass

from game import DIRECTIONS, ECHO_PLACEMENT_RANGE, FLASHLIGHT, SOLID_TILES


@dataclass(frozen=True)
class GuideHint:
    keys: str
    text: str
    target: tuple[int, int] | None = None


class StageGuide:
    def __init__(self):
        self.enabled = True
        self.recording_guide_seen = False
        self.reset()

    def reset(self):
        self.moved = False
        self.read_note = False
        self.replayed = False

    def hint(self, scene):
        game = scene.game
        area = game.area
        if not self.enabled or game.result is not None:
            return None
        if scene.placing_echo:
            if game.can_place_echo(scene.echo_start):
                return GuideHint("방향키 / Enter", f"{ECHO_PLACEMENT_RANGE}칸 안에서 시작점 선택 · E로 취소",
                                 scene.echo_start)
            return GuideHint("방향키", "보라색 경로만 재생할 수 있어요. E로 취소")

        steps = game.footsteps
        if steps is not None and steps.recording:
            count = len(steps.directions)
            return GuideHint("이동 / Q", f"이동 방향을 녹음 중이에요. {count}/{steps.limit}걸음 · Q로 종료",
                             self.step_target(game, scene.player.facing))

        if game.echo_area and steps is not None:
            if steps.remaining:
                return GuideHint("이동 / Space", "한 턴 뒤 다음 가짜 발소리가 재생돼요.", steps.last_echo)
            return GuideHint("이동", "하늘색 점까지 가짜 발소리가 들려요. 경비를 다른 곳으로 유인할 수 있어요.")

        if steps is not None and steps.directions and not self.replayed:
            return GuideHint("E", f"{len(steps.directions)}걸음 저장 · 재생할 시작점을 고르세요.")

        if game.has_bottle:
            if game.underground:
                return GuideHint("F", "올라가는 계단 위에서 F를 눌러 지상으로 돌아가세요.", area.portal)
            return GuideHint("이동", "초록색으로 빛나는 입구까지 돌아가면 탈출이에요.", game.map.locate("E"))

        if game.underground:
            cabinet = game.nearby_container(scene.player.facing)
            return GuideHint("F", "손전등으로 주변을 살피며 보관함에서 소리 병을 찾으세요.", cabinet)

        if game.has_flashlight:
            if area.hatch_revealed:
                return GuideHint("F", "열린 철문 위에서 F를 누르면 지하로 내려가요.", area.portal)
            return GuideHint("F", "북쪽 벽의 두 줄 흠집 옆에서 F로 숨은 철문을 조사하세요.", area.portal)

        if not area.hatch_revealed and not area.opened_containers:
            if not self.moved:
                target = self.step_target(game, DIRECTIONS[0])
                x, y = game.player
                keys = "W / ↑" if target == (x, y - 1) else "WASD / 방향키"
                return GuideHint(keys, "초록 카펫으로 한 칸 움직여보세요. 카펫에서는 발소리가 안 나요.", target)
            if game.turn == 1 and not self.read_note:
                return GuideHint("Space", "제자리에 대기하면 경비만 한 턴 움직여요.")
            if not self.read_note and (game.can_read_clue() or game.turn <= 2):
                return GuideHint("F", "입구 옆 메모를 F로 읽어 손전등 위치를 확인하세요.", area.clue_cell)
            if not self.replayed and game.turn < 9 and steps is not None:
                return GuideHint("Q", f"Q로 녹음을 켜고 {steps.limit}칸 걸으면 이동 경로가 저장돼요.")

        cabinet = game.nearby_container(scene.player.facing)
        if cabinet is None and self.read_note and game.layout_number == 1:
            cabinet = next((cell for cell, item in area.containers.items() if item == FLASHLIGHT), None)
        return GuideHint("F", "메모에 적힌 진열실의 서랍을 F로 열어 손전등을 찾으세요.", cabinet)

    @staticmethod
    def step_target(game, direction):
        x, y = game.player
        for dx, dy in (direction, *DIRECTIONS):
            cell = (x + dx, y + dy)
            if game.map.tile(cell) not in SOLID_TILES and all(cell != guard.position for guard in game.guards):
                return cell
        return None
