from __future__ import annotations

import copy
import random
from collections import Counter, defaultdict
from dataclasses import dataclass

from ..core.constants import BOARD_HEIGHT, BOARD_WIDTH
from ..core.models import (
    BoardSnapshot,
    CascadeStep,
    LevelDefinition,
    ObjectiveType,
    Position,
    SpecialType,
    Tile,
    TileSnapshot,
    TurnResolution,
)


@dataclass(slots=True)
class MatchGroup:
    positions: set[Position]
    components: list[dict]
    has_square: bool = False


class Match3Game:
    def __init__(self, level: LevelDefinition, seed: int | None = None) -> None:
        self.level = level
        self.width = BOARD_WIDTH
        self.height = BOARD_HEIGHT
        self.rng = random.Random(seed)
        self._next_tile_id = 1
        self.reset()

    def reset(self) -> None:
        self.score = 0
        self.remaining_moves = self.level.moves
        self.items_remaining_to_spawn = self.level.items_to_spawn
        self.items_collected = 0
        self.cleared_blockers = 0
        self.reshuffle_charges = 1
        self.tiles: list[list[Tile | None]] = [[None for _ in range(self.height)] for _ in range(self.width)]
        self.blockers: list[list[int]] = [[0 for _ in range(self.height)] for _ in range(self.width)]
        for y, row in enumerate(self.level.blockers_map):
            for x, cell in enumerate(row):
                self.blockers[x][y] = int(cell)
        self._fill_new_board()

    def snapshot(self) -> BoardSnapshot:
        tiles: list[list[TileSnapshot | None]] = []
        for x in range(self.width):
            column: list[TileSnapshot | None] = []
            for y in range(self.height):
                tile = self.tiles[x][y]
                if tile is None:
                    column.append(None)
                else:
                    column.append(
                        TileSnapshot(
                            tile_id=tile.tile_id,
                            color=tile.color,
                            special=tile.special.value if tile.special else None,
                            collectible=tile.collectible,
                        )
                    )
            tiles.append(column)
        return BoardSnapshot(tiles=tiles, blockers=copy.deepcopy(self.blockers))

    def objective_progress(self) -> dict[str, int]:
        progress: dict[str, int] = {
            ObjectiveType.SCORE.value: self.score,
            ObjectiveType.CLEAR_BLOCKERS.value: self.cleared_blockers,
            ObjectiveType.COLLECT_ITEMS.value: self.items_collected,
        }
        return progress

    def stars(self) -> int:
        total = 0
        for threshold in self.level.star_thresholds:
            if self.score >= threshold:
                total += 1
        return total

    def is_complete(self) -> bool:
        progress = self.objective_progress()
        for objective in self.level.objectives:
            if progress.get(objective.kind.value, 0) < objective.target:
                return False
        return True

    def is_failed(self) -> bool:
        return self.remaining_moves <= 0 and not self.is_complete()

    def use_reshuffle(self) -> TurnResolution:
        if self.reshuffle_charges <= 0:
            return TurnResolution(valid=False, reason="no_reshuffle")
        self.reshuffle_charges -= 1
        self._reshuffle_board()
        step = CascadeStep(
            board=self.snapshot(),
            reshuffled=True,
            combo_index=1,
            message_key="hud.booster_used",
        )
        return TurnResolution(
            valid=True,
            steps=[step],
            score=self.score,
            moves_left=self.remaining_moves,
            complete=self.is_complete(),
            failed=self.is_failed(),
            stars=self.stars(),
            objective_progress=self.objective_progress(),
        )

    def swap(self, first: Position, second: Position) -> TurnResolution:
        if not self._is_adjacent(first, second):
            return TurnResolution(valid=False, reason="not_adjacent")
        tile_a = self.tile_at(first)
        tile_b = self.tile_at(second)
        if tile_a is None or tile_b is None or not tile_a.is_swappable or not tile_b.is_swappable:
            return TurnResolution(valid=False, reason="blocked")

        self._swap_positions(first, second)
        direct_combo = None
        if tile_a.special or tile_b.special:
            direct_combo = self._resolve_special_swap(first, second)

        groups = self._find_match_groups() if direct_combo is None else []
        if direct_combo is None and not groups:
            self._swap_positions(first, second)
            return TurnResolution(valid=False, swap=(first, second), reason="no_match")

        self.remaining_moves = max(0, self.remaining_moves - 1)
        steps: list[CascadeStep] = []
        combo_index = 1

        if direct_combo is not None:
            steps.append(self._apply_direct_effect(combo_index=combo_index, **direct_combo))
            combo_index += 1

        while True:
            groups = self._find_match_groups()
            if not groups:
                break
            steps.append(self._apply_match_groups(groups, combo_index, swap_positions=(first, second)))
            combo_index += 1

        if not self.find_possible_moves():
            self._reshuffle_board()
            steps.append(
                CascadeStep(
                    board=self.snapshot(),
                    reshuffled=True,
                    combo_index=combo_index,
                    message_key="hud.no_moves",
                )
            )

        return TurnResolution(
            valid=True,
            swap=(first, second),
            steps=steps,
            score=self.score,
            moves_left=self.remaining_moves,
            complete=self.is_complete(),
            failed=self.is_failed(),
            stars=self.stars(),
            objective_progress=self.objective_progress(),
        )

    def find_possible_moves(self) -> list[tuple[Position, Position]]:
        moves: list[tuple[Position, Position]] = []
        for x in range(self.width):
            for y in range(self.height):
                first = (x, y)
                tile = self.tile_at(first)
                if tile is None or not tile.is_swappable:
                    continue
                for dx, dy in ((1, 0), (0, 1)):
                    second = (x + dx, y + dy)
                    if not self._in_bounds(second):
                        continue
                    other = self.tile_at(second)
                    if other is None or not other.is_swappable:
                        continue
                    if tile.special or other.special:
                        moves.append((first, second))
                        continue
                    self._swap_positions(first, second)
                    has_matches = bool(self._find_match_groups())
                    self._swap_positions(first, second)
                    if has_matches:
                        moves.append((first, second))
        return moves

    def hint(self) -> tuple[Position, Position] | None:
        moves = self.find_possible_moves()
        return moves[0] if moves else None

    def tile_at(self, pos: Position) -> Tile | None:
        x, y = pos
        return self.tiles[x][y]

    def set_board_for_test(self, matrix: list[list[int | None]]) -> None:
        self.tiles = [[None for _ in range(self.height)] for _ in range(self.width)]
        for y, row in enumerate(matrix):
            for x, value in enumerate(row):
                if value is None:
                    self.tiles[x][y] = None
                else:
                    self.tiles[x][y] = self._make_tile(value)

    def _fill_new_board(self) -> None:
        attempts = 0
        while attempts < 200:
            attempts += 1
            self.tiles = [[None for _ in range(self.height)] for _ in range(self.width)]
            for x in range(self.width):
                for y in range(self.height):
                    self.tiles[x][y] = self._make_tile(self._safe_random_color(x, y))
            if not self._find_match_groups() and self.find_possible_moves():
                return
        raise RuntimeError("Unable to build a valid starting board.")

    def _safe_random_color(self, x: int, y: int) -> int:
        blocked: set[int] = set()
        if x >= 2:
            left1 = self.tiles[x - 1][y]
            left2 = self.tiles[x - 2][y]
            if left1 and left2 and left1.color == left2.color:
                blocked.add(left1.color)
        if y >= 2:
            up1 = self.tiles[x][y - 1]
            up2 = self.tiles[x][y - 2]
            if up1 and up2 and up1.color == up2.color:
                blocked.add(up1.color)
        choices = [color for color in range(self.level.colors) if color not in blocked]
        return self.rng.choice(choices)

    def _make_tile(
        self,
        color: int | None,
        special: SpecialType | None = None,
        collectible: str | None = None,
    ) -> Tile:
        tile = Tile(tile_id=self._next_tile_id, color=color, special=special, collectible=collectible)
        self._next_tile_id += 1
        return tile

    def _is_adjacent(self, first: Position, second: Position) -> bool:
        return abs(first[0] - second[0]) + abs(first[1] - second[1]) == 1

    def _in_bounds(self, pos: Position) -> bool:
        x, y = pos
        return 0 <= x < self.width and 0 <= y < self.height

    def _swap_positions(self, first: Position, second: Position) -> None:
        ax, ay = first
        bx, by = second
        self.tiles[ax][ay], self.tiles[bx][by] = self.tiles[bx][by], self.tiles[ax][ay]

    def _find_match_groups(self) -> list[MatchGroup]:
        components: list[dict] = []
        for y in range(self.height):
            start = 0
            while start < self.width:
                tile = self.tiles[start][y]
                if tile is None or not tile.is_matchable:
                    start += 1
                    continue
                end = start + 1
                while end < self.width:
                    probe = self.tiles[end][y]
                    if probe is None or not probe.is_matchable or probe.color != tile.color:
                        break
                    end += 1
                if end - start >= 3:
                    positions = {(x, y) for x in range(start, end)}
                    components.append(
                        {
                            "kind": "line",
                            "orientation": "h",
                            "length": end - start,
                            "positions": positions,
                        }
                    )
                start = end

        for x in range(self.width):
            start = 0
            while start < self.height:
                tile = self.tiles[x][start]
                if tile is None or not tile.is_matchable:
                    start += 1
                    continue
                end = start + 1
                while end < self.height:
                    probe = self.tiles[x][end]
                    if probe is None or not probe.is_matchable or probe.color != tile.color:
                        break
                    end += 1
                if end - start >= 3:
                    positions = {(x, y) for y in range(start, end)}
                    components.append(
                        {
                            "kind": "line",
                            "orientation": "v",
                            "length": end - start,
                            "positions": positions,
                        }
                    )
                start = end

        for x in range(self.width - 1):
            for y in range(self.height - 1):
                tiles = [self.tiles[x][y], self.tiles[x + 1][y], self.tiles[x][y + 1], self.tiles[x + 1][y + 1]]
                if any(tile is None or not tile.is_matchable for tile in tiles):
                    continue
                colors = {tile.color for tile in tiles}
                if len(colors) == 1:
                    positions = {(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)}
                    components.append({"kind": "square", "positions": positions})

        groups: list[MatchGroup] = []
        for component in components:
            overlapping = [group for group in groups if group.positions & component["positions"]]
            if not overlapping:
                groups.append(
                    MatchGroup(
                        positions=set(component["positions"]),
                        components=[component],
                        has_square=component["kind"] == "square",
                    )
                )
                continue
            base = overlapping[0]
            base.positions |= component["positions"]
            base.components.append(component)
            base.has_square = base.has_square or component["kind"] == "square"
            for extra in overlapping[1:]:
                base.positions |= extra.positions
                base.components.extend(extra.components)
                base.has_square = base.has_square or extra.has_square
                groups.remove(extra)
        return groups

    def _classify_group(self, group: MatchGroup, swap_positions: tuple[Position, Position]) -> tuple[SpecialType | None, Position | None]:
        lines = [component for component in group.components if component["kind"] == "line"]
        if not lines and not group.has_square:
            return None, None

        membership: dict[Position, set[str]] = defaultdict(set)
        for component in lines:
            for position in component["positions"]:
                membership[position].add(component["orientation"])

        intersections = [position for position, orientations in membership.items() if {"h", "v"} <= orientations]
        max_line = max((component["length"] for component in lines), default=0)

        if max_line >= 5:
            special = SpecialType.COLOR
        elif group.has_square:
            special = SpecialType.LIGHTNING
        elif intersections:
            special = SpecialType.CROSS if self._is_cross_shape(group.positions, intersections[0]) else SpecialType.BOMB
        elif max_line == 4:
            longest = max(lines, key=lambda component: component["length"])
            special = SpecialType.ROW if longest["orientation"] == "h" else SpecialType.COLUMN
        else:
            special = None

        if special is None:
            return None, None

        preferred = [swap_positions[1], swap_positions[0], *sorted(group.positions, key=lambda pos: (pos[1], pos[0]))]
        if intersections:
            preferred = [intersections[0], *preferred]
        for candidate in preferred:
            if candidate in group.positions:
                tile = self.tile_at(candidate)
                if tile is not None and tile.is_matchable:
                    return special, candidate
        return special, None

    def _is_cross_shape(self, positions: set[Position], center: Position) -> bool:
        x, y = center
        arms = 0
        arms += 1 if (x - 1, y) in positions else 0
        arms += 1 if (x + 1, y) in positions else 0
        arms += 1 if (x, y - 1) in positions else 0
        arms += 1 if (x, y + 1) in positions else 0
        return arms >= 4

    def _apply_match_groups(
        self,
        groups: list[MatchGroup],
        combo_index: int,
        swap_positions: tuple[Position, Position],
    ) -> CascadeStep:
        clear_positions: set[Position] = set()
        created_special: dict[str, object] | None = None
        reserved_spawns: dict[Position, tuple[SpecialType, int | None]] = {}
        activation_queue: list[tuple[Position, SpecialType, int | None]] = []

        for group in groups:
            clear_positions |= group.positions
            special, spawn_position = self._classify_group(group, swap_positions)
            if special and spawn_position:
                tile = self.tile_at(spawn_position)
                if tile:
                    reserved_spawns[spawn_position] = (
                        special,
                        tile.color if special != SpecialType.COLOR else None,
                    )
                    clear_positions.discard(spawn_position)
                    created_special = {"type": special.value, "position": spawn_position}

        for position in list(clear_positions):
            tile = self.tile_at(position)
            if tile and tile.special:
                activation_queue.append((position, tile.special, tile.color))

        activated = self._resolve_special_queue(activation_queue, clear_positions)
        clear_positions |= {target for item in activated for target in item["targets"]}

        blocker_damage = self._damage_blockers(clear_positions)
        score_gain = self._clear_tiles(clear_positions, combo_index, activated, created_special is not None)
        for position, (special, color) in reserved_spawns.items():
            x, y = position
            if self.tiles[x][y] is None:
                self.tiles[x][y] = self._make_tile(color, special=special)

        collected = self._settle_board()
        return CascadeStep(
            board=self.snapshot(),
            cleared=sorted(clear_positions),
            spawned=[],
            collected=sorted(collected),
            blocker_damage=sorted(blocker_damage),
            activated=activated,
            score_gain=score_gain,
            combo_index=combo_index,
            created_special=created_special,
        )

    def _apply_direct_effect(
        self,
        positions: set[Position],
        activated: list[dict],
        combo_index: int,
        message_key: str | None = None,
    ) -> CascadeStep:
        blocker_damage = self._damage_blockers(positions)
        score_gain = self._clear_tiles(positions, combo_index, activated, created_special=False)
        collected = self._settle_board()
        return CascadeStep(
            board=self.snapshot(),
            cleared=sorted(positions),
            collected=sorted(collected),
            blocker_damage=sorted(blocker_damage),
            activated=activated,
            score_gain=score_gain,
            combo_index=combo_index,
            message_key=message_key,
        )

    def _resolve_special_swap(self, first: Position, second: Position) -> dict | None:
        first_tile = self.tile_at(first)
        second_tile = self.tile_at(second)
        if first_tile is None or second_tile is None:
            return None
        activated: list[dict] = []
        clear_positions: set[Position] = {first, second}

        if first_tile.special == SpecialType.COLOR and second_tile.special == SpecialType.COLOR:
            clear_positions |= {
                (x, y)
                for x in range(self.width)
                for y in range(self.height)
                if self.tiles[x][y] is not None and self.tiles[x][y].collectible is None
            }
            activated.append({"type": "color_color", "origin": first, "targets": sorted(clear_positions)})
            return {"positions": clear_positions, "activated": activated, "message_key": "hud.color_bomb"}

        if first_tile.special == SpecialType.COLOR or second_tile.special == SpecialType.COLOR:
            color_tile = second_tile if first_tile.special == SpecialType.COLOR else first_tile
            color = color_tile.color
            if color is None:
                color = self._dominant_color()
            targets = {
                (x, y)
                for x in range(self.width)
                for y in range(self.height)
                if self.tiles[x][y] is not None and self.tiles[x][y].color == color and self.tiles[x][y].collectible is None
            }
            activated.append(
                {
                    "type": "color",
                    "origin": first if first_tile.special == SpecialType.COLOR else second,
                    "targets": sorted(targets),
                    "target_color": color,
                }
            )
            if color_tile.special and color_tile.special != SpecialType.COLOR:
                queue = [(position, color_tile.special, color) for position in targets]
                activated.extend(self._resolve_special_queue(queue, targets))
                for item in activated[1:]:
                    clear_positions |= set(item["targets"])
            clear_positions |= targets
            return {"positions": clear_positions, "activated": activated, "message_key": "hud.color_bomb"}

        queue = []
        if first_tile.special:
            queue.append((first, first_tile.special, second_tile.color))
        if second_tile.special:
            queue.append((second, second_tile.special, first_tile.color))
        activated.extend(self._resolve_special_queue(queue, clear_positions))
        for item in activated:
            clear_positions |= set(item["targets"])
        if not activated:
            return None
        return {"positions": clear_positions, "activated": activated, "message_key": None}

    def _resolve_special_queue(
        self,
        queue: list[tuple[Position, SpecialType, int | None]],
        clear_positions: set[Position],
    ) -> list[dict]:
        activated: list[dict] = []
        visited_specials: set[int] = set()
        while queue:
            origin, special, target_color = queue.pop(0)
            tile = self.tile_at(origin)
            tile_id = tile.tile_id if tile else None
            if tile_id is not None and tile_id in visited_specials:
                continue
            if tile_id is not None:
                visited_specials.add(tile_id)
            targets = self._special_targets(origin, special, target_color)
            activated.append(
                {
                    "type": special.value,
                    "origin": origin,
                    "targets": sorted(targets),
                    "target_color": target_color,
                }
            )
            for position in targets:
                special_tile = self.tile_at(position)
                if special_tile and special_tile.special and special_tile.tile_id not in visited_specials:
                    queue.append((position, special_tile.special, special_tile.color if special_tile.color is not None else target_color))
            clear_positions |= targets
        return activated

    def _special_targets(self, origin: Position, special: SpecialType, target_color: int | None) -> set[Position]:
        x, y = origin
        if special == SpecialType.ROW:
            return {(column, y) for column in range(self.width)}
        if special == SpecialType.COLUMN:
            return {(x, row) for row in range(self.height)}
        if special == SpecialType.CROSS:
            return {(column, y) for column in range(self.width)} | {(x, row) for row in range(self.height)}
        if special == SpecialType.BOMB:
            return {
                (column, row)
                for column in range(x - 1, x + 2)
                for row in range(y - 1, y + 2)
                if self._in_bounds((column, row))
            }
        if special == SpecialType.COLOR:
            target_color = target_color if target_color is not None else self._dominant_color()
            return {
                (column, row)
                for column in range(self.width)
                for row in range(self.height)
                if self.tiles[column][row] is not None
                and self.tiles[column][row].collectible is None
                and self.tiles[column][row].color == target_color
            } | {origin}
        if special == SpecialType.LIGHTNING:
            target_color = target_color if target_color is not None else self._dominant_color()
            candidates = [
                (column, row)
                for column in range(self.width)
                for row in range(self.height)
                if self.tiles[column][row] is not None
                and self.tiles[column][row].collectible is None
                and self.tiles[column][row].color == target_color
            ]
            candidates.sort(key=lambda pos: abs(pos[0] - x) + abs(pos[1] - y), reverse=True)
            return set(candidates[:10]) | {origin}
        return {origin}

    def _dominant_color(self) -> int:
        counts = Counter(
            tile.color
            for column in self.tiles
            for tile in column
            if tile is not None and tile.collectible is None and tile.color is not None
        )
        return counts.most_common(1)[0][0] if counts else 0

    def _damage_blockers(self, positions: set[Position]) -> set[Position]:
        damaged: set[Position] = set()
        for x, y in positions:
            if self.blockers[x][y] > 0:
                self.blockers[x][y] -= 1
                self.cleared_blockers += 1
                damaged.add((x, y))
        return damaged

    def _clear_tiles(
        self,
        positions: set[Position],
        combo_index: int,
        activated: list[dict],
        created_special: bool,
    ) -> int:
        cleared_count = 0
        for x, y in positions:
            tile = self.tiles[x][y]
            if tile is None or tile.collectible is not None:
                continue
            self.tiles[x][y] = None
            cleared_count += 1
        base = cleared_count * 60
        base += len(activated) * 220
        if created_special:
            base += 280
        multiplier = 1 + (combo_index - 1) * 0.35
        score_gain = int(base * multiplier)
        self.score += score_gain
        return score_gain

    def _settle_board(self) -> set[Position]:
        collected: set[Position] = set()
        while True:
            changed = False
            for x in range(self.width):
                tile = self.tiles[x][self.height - 1]
                if tile and tile.collectible:
                    self.tiles[x][self.height - 1] = None
                    self.items_collected += 1
                    self.score += 400
                    collected.add((x, self.height - 1))
                    changed = True

            for x in range(self.width):
                new_column: list[Tile | None] = [None for _ in range(self.height)]
                insert_y = self.height - 1
                for y in range(self.height - 1, -1, -1):
                    tile = self.tiles[x][y]
                    if tile is not None:
                        new_column[insert_y] = tile
                        insert_y -= 1
                spawn_y = insert_y
                while spawn_y >= 0:
                    collectible = None
                    if self.items_remaining_to_spawn > 0 and x in self.level.item_columns and spawn_y == 0:
                        collectible = "charm"
                        self.items_remaining_to_spawn -= 1
                    if collectible:
                        new_column[spawn_y] = self._make_tile(None, collectible=collectible)
                    else:
                        new_column[spawn_y] = self._make_tile(self.rng.randrange(self.level.colors))
                    spawn_y -= 1
                self.tiles[x] = new_column

            if not changed:
                break
        return collected

    def _reshuffle_board(self) -> None:
        movable_tiles: list[Tile] = [
            tile
            for column in self.tiles
            for tile in column
            if tile is not None and tile.collectible is None
        ]
        while True:
            self.rng.shuffle(movable_tiles)
            index = 0
            for x in range(self.width):
                for y in range(self.height):
                    tile = self.tiles[x][y]
                    if tile is not None and tile.collectible is None:
                        self.tiles[x][y] = movable_tiles[index]
                        index += 1
            if not self._find_match_groups() and self.find_possible_moves():
                return
