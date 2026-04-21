from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from brilliora.core.models import SpecialType
from brilliora.engine.content import load_levels
from brilliora.engine.match3 import Match3Game


def rows_to_game(rows: list[list[int | None]], level_index: int = 0) -> Match3Game:
    level = load_levels()[level_index]
    game = Match3Game(level, seed=7)
    game.set_board_for_test(rows)
    game.blockers = [[0 for _ in range(game.height)] for _ in range(game.width)]
    game.remaining_moves = level.moves
    return game


class Match3EngineTests(unittest.TestCase):
    def test_initial_board_has_moves_and_no_matches(self) -> None:
        game = Match3Game(load_levels()[0], seed=99)
        self.assertFalse(game._find_match_groups())
        self.assertTrue(game.find_possible_moves())

    def test_invalid_swap_is_rejected(self) -> None:
        rows = [
            [0, 1, 2, 3, 4, 5, 0, 1],
            [1, 2, 3, 4, 5, 0, 1, 2],
            [2, 3, 4, 5, 0, 1, 2, 3],
            [3, 4, 5, 0, 1, 2, 3, 4],
            [4, 5, 0, 1, 2, 3, 4, 5],
            [5, 0, 1, 2, 3, 4, 5, 0],
            [0, 1, 2, 3, 4, 5, 0, 1],
            [1, 2, 3, 4, 5, 0, 1, 2],
        ]
        game = rows_to_game(rows)
        result = game.swap((0, 0), (1, 0))
        self.assertFalse(result.valid)
        self.assertEqual(result.reason, "no_match")

    def test_four_match_creates_row_special(self) -> None:
        rows = [
            [0, 1, 2, 3, 4, 5, 0, 1],
            [1, 2, 3, 4, 5, 0, 1, 2],
            [2, 3, 4, 5, 0, 1, 2, 3],
            [1, 2, 2, 2, 3, 4, 5, 0],
            [3, 4, 5, 0, 1, 2, 3, 4],
            [4, 5, 0, 1, 2, 3, 4, 5],
            [5, 0, 1, 2, 3, 4, 5, 0],
            [0, 1, 2, 3, 4, 5, 0, 1],
        ]
        game = rows_to_game(rows)
        result = game.swap((0, 2), (0, 3))
        self.assertTrue(result.valid)
        self.assertEqual(result.steps[0].created_special["type"], SpecialType.ROW.value)

    def test_five_match_creates_color_bomb(self) -> None:
        rows = [
            [0, 1, 2, 3, 4, 5, 0, 1],
            [1, 2, 3, 4, 5, 0, 1, 2],
            [2, 3, 4, 5, 0, 1, 2, 3],
            [1, 2, 2, 2, 2, 3, 4, 5],
            [3, 4, 5, 0, 1, 2, 3, 4],
            [4, 5, 0, 1, 2, 3, 4, 5],
            [5, 0, 1, 2, 3, 4, 5, 0],
            [0, 1, 2, 3, 4, 5, 0, 1],
        ]
        game = rows_to_game(rows)
        result = game.swap((0, 2), (0, 3))
        self.assertTrue(result.valid)
        self.assertEqual(result.steps[0].created_special["type"], SpecialType.COLOR.value)

    def test_square_match_creates_lightning_special(self) -> None:
        rows = [
            [0, 1, 2, 3, 4, 5, 0, 1],
            [1, 2, 1, 4, 5, 0, 1, 2],
            [3, 2, 2, 5, 0, 1, 2, 3],
            [2, 4, 3, 0, 1, 2, 3, 4],
            [4, 5, 0, 1, 2, 3, 4, 5],
            [5, 0, 1, 2, 3, 4, 5, 0],
            [0, 1, 2, 3, 4, 5, 0, 1],
            [1, 2, 3, 4, 5, 0, 1, 2],
        ]
        game = rows_to_game(rows)
        result = game.swap((2, 0), (2, 1))
        self.assertTrue(result.valid)
        self.assertEqual(result.steps[0].created_special["type"], SpecialType.LIGHTNING.value)

    def test_direct_special_swap_triggers_activation(self) -> None:
        rows = [
            [0, 1, 2, 3, 4, 5, 0, 1],
            [1, 2, 3, 4, 5, 0, 1, 2],
            [2, 3, 4, 5, 0, 1, 2, 3],
            [3, 4, 5, 0, 1, 2, 3, 4],
            [4, 5, 0, 1, 2, 3, 4, 5],
            [5, 0, 1, 2, 3, 4, 5, 0],
            [0, 1, 2, 3, 4, 5, 0, 1],
            [1, 2, 3, 4, 5, 0, 1, 2],
        ]
        game = rows_to_game(rows)
        game.tiles[0][0].special = SpecialType.ROW
        result = game.swap((0, 0), (1, 0))
        self.assertTrue(result.valid)
        self.assertTrue(any(item["type"] == SpecialType.ROW.value for item in result.steps[0].activated))

    def test_manual_reshuffle_returns_valid_state(self) -> None:
        rows = [
            [0, 1, 2, 3, 4, 5, 0, 1],
            [1, 2, 3, 4, 5, 0, 1, 2],
            [2, 3, 4, 5, 0, 1, 2, 3],
            [3, 4, 5, 0, 1, 2, 3, 4],
            [4, 5, 0, 1, 2, 3, 4, 5],
            [5, 0, 1, 2, 3, 4, 5, 0],
            [0, 1, 2, 3, 4, 5, 0, 1],
            [1, 2, 3, 4, 5, 0, 1, 2],
        ]
        game = rows_to_game(rows)
        result = game.use_reshuffle()
        self.assertTrue(result.valid)
        self.assertTrue(result.steps[0].reshuffled)
        self.assertTrue(game.find_possible_moves())


if __name__ == "__main__":
    unittest.main()
