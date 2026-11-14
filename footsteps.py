from collections import deque


class Footsteps:
    def __init__(self, limit):
        self.limit = limit
        self.recording = False
        self.directions = []
        self.remaining = deque()
        self.last_echo = None

    def toggle(self):
        if self.recording:
            self.recording = False
        else:
            self.directions.clear()
            self.recording = True

    def record_move(self, direction):
        if self.recording:
            self.directions.append(direction)
            if len(self.directions) == self.limit:
                self.recording = False

    def preview(self, start):
        x, y = start
        path = [start]
        for dx, dy in self.directions:
            x, y = x + dx, y + dy
            path.append((x, y))
        return path

    def advance(self):
        self.last_echo = self.remaining.popleft() if self.remaining else None
        return self.last_echo
