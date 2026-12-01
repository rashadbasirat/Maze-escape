
"""Maze generation, levels and scoring for Maze Escape (no graphics dependency)."""
from collections import deque
from itertools import permutations
import math
import random

LEVELS = [
    ("1 - Hard", 25, 17, 100),
    ("2 - Brutal", 29, 19, 150),
    ("3 - Extreme", 33, 21, 200),
    ("4 - Nightmare", 37, 23, 250),
    ("5 - The Abyss", 61, 35, 650),
]


class Maze:
    def __init__(self, width=21, height=15, seed=None):
        if width < 7 or height < 7 or width % 2 == 0 or height % 2 == 0:
            raise ValueError("Maze dimensions must be odd and at least 7")
        self.width, self.height = width, height
        self.start = (1, 1)
        self.floor = {self.start}
        rng = random.Random(seed)
        stack = [self.start]
        while stack:
            x, y = stack[-1]
            choices = [(x + dx, y + dy) for dx, dy in
                       ((2, 0), (-2, 0), (0, 2), (0, -2))
                       if 0 < x + dx < width - 1 and 0 < y + dy < height - 1
                       and (x + dx, y + dy) not in self.floor]
            if choices:
                nx, ny = rng.choice(choices)
                self.floor.update({((x + nx) // 2, (y + ny) // 2), (nx, ny)})
                stack.append((nx, ny))
            else:
                stack.pop()
        from_start = self.distances(self.start)
        self.exit = max(from_start, key=from_start.get)
        from_exit = self.distances(self.exit)
        possible = [p for p in self.floor if p not in (self.start, self.exit)]
        self.key = max(possible, key=lambda p: (
            from_start[p] + from_exit[p], min(from_start[p], from_exit[p])))

    def neighbors(self, pos):
        x, y = pos
        return [(x + dx, y + dy) for dx, dy in
                ((1, 0), (-1, 0), (0, 1), (0, -1))
                if (x + dx, y + dy) in self.floor]

    def distances(self, start):
        found = {start: 0}
        queue = deque([start])
        while queue:
            pos = queue.popleft()
            for p in self.neighbors(pos):
                if p not in found:
                    found[p] = found[pos] + 1
                    queue.append(p)
        return found

    def path(self, start, goal):
        parents = {start: None}
        queue = deque([start])
        while queue:
            pos = queue.popleft()
            if pos == goal:
                result = []
                while pos is not None:
                    result.append(pos)
                    pos = parents[pos]
                return result[::-1]
            for p in self.neighbors(pos):
                if p not in parents:
                    parents[p] = pos
                    queue.append(p)
        return []


class Game:
    def __init__(self, level=1, seed=None):
        if level not in range(1, 6):
            raise ValueError("Choose a level from 1 to 5")
        self.level = level
        _name, width, height, minimum_moves = LEVELS[level - 1]
        rng = random.Random(seed)
        best, best_length = None, -1
        for _ in range(40):
            maze = Maze(width, height, rng.getrandbits(64))
            length = len(maze.path(maze.start, maze.key)) + len(maze.path(maze.key, maze.exit)) - 2
            if length > best_length:
                best, best_length = maze, length
            if length >= minimum_moves:
                break
        self.maze = best
        self.par_moves = best_length
        self.keys = {best.key}
        self.collected_keys = set()
        self.decoys = set()
        self.revealed_decoys = set()
        if level == 5:
            ends = {p for p in best.floor if len(best.neighbors(p)) == 1
                    and p not in (best.start, best.exit)}
            distances = [best.distances(p) for p in (best.start, best.exit, best.key)]
            while len(self.keys) < 3:
                candidates = ends - self.keys
                p = max(candidates, key=lambda tile: min(d[tile] for d in distances))
                self.keys.add(p)
                distances.append(best.distances(p))
            remaining = sorted(ends - self.keys)
            self.decoys = set(rng.sample(remaining, min(6, len(remaining))))
            routes = {p: best.distances(p) for p in self.keys | {best.start}}
            self.par_moves = min(
                routes[best.start][order[0]]
                + sum(routes[a][b] for a, b in zip(order, order[1:]))
                + routes[order[-1]][best.exit]
                for order in permutations(self.keys))
        self.position = best.start
        self.has_key = False
        self.won = False
        self.moves = 0
        self.visited = {best.start}

    def targets(self):
        """3 stars needs both excellent moves/time; 1 star if both are slow/long."""
        return {
            'three_moves': math.ceil(self.par_moves * 1.2),
            'three_seconds': max(45, math.ceil(self.par_moves * .75)),
            'two_moves': math.ceil(self.par_moves * 1.75),
            'two_seconds': max(90, math.ceil(self.par_moves * 1.5)),
        }

    def stars(self, seconds, hints=0):
        if not self.won:
            return 0
        t = self.targets()
        if (hints == 0 and self.moves <= t['three_moves']
                and seconds <= t['three_seconds']):
            return 3
        if (self.moves > t['two_moves'] and seconds > t['two_seconds']):
            return 1
        return 2

    def move(self, dx, dy):
        if self.won or (dx, dy) not in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            return 'wall'
        target = (self.position[0] + dx, self.position[1] + dy)
        if target not in self.maze.floor:
            return 'wall'
        if target == self.maze.exit and not self.has_key:
            return 'locked'
        self.position = target
        self.moves += 1
        self.visited.add(target)
        if target in self.keys and target not in self.collected_keys:
            self.collected_keys.add(target)
            self.has_key = self.collected_keys == self.keys
            return 'key'
        if target == self.maze.exit:
            self.won = True
            return 'win'
        if target in self.decoys and target not in self.revealed_decoys:
            self.revealed_decoys.add(target)
            return 'decoy'
        return 'move'

    def visible_tiles(self):
        if self.level != 5:
            return None
        distances = {self.position: 0}
        queue = deque([self.position])
        while queue:
            pos = queue.popleft()
            if distances[pos] >= 4:
                continue
            for nxt in self.maze.neighbors(pos):
                if nxt not in distances:
                    distances[nxt] = distances[pos] + 1
                    queue.append(nxt)
        visible = set(distances)
        for x, y in distances:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                other = (x + dx, y + dy)
                if other not in self.maze.floor:
                    visible.add(other)
        return visible
