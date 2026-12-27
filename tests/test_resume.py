"""ResumeEngine: discovering saved matches for a game and rebuilding an
engine from one."""

from typing import Any, cast

import pytest

from core.engine.engine import EntryGameEngine
from core.engine.resume import ResumeEngine
from core.registry import registry


def test_get_candidates_lists_only_saved_matches_for_the_requested_game(gamedb):
    saved = registry.create_engine("Ratuki")
    saved.addPlayer("Ann")
    saved.addPlayer("Bob")
    saved.begin()
    saved.save()
    saved_id = saved.match.idMatch

    cancelled = registry.create_engine("Ratuki")
    cancelled.addPlayer("Cy")
    cancelled.begin()
    cancelled.cancelMatch()  # persisted, but not in the SAVED state

    other_game = registry.create_engine("Toma6")
    other_game.addPlayer("Ann")
    other_game.begin()
    other_game.save()  # saved, but for a different game

    candidates = ResumeEngine("Ratuki").getCandidates()

    assert set(candidates) == {saved_id}
    assert candidates[saved_id]["players"] == ["Ann", "Bob"]


def test_get_candidates_is_empty_when_nothing_is_saved(gamedb):
    assert ResumeEngine("Ratuki").getCandidates() == {}


def test_resume_rebuilds_the_engine_with_its_players(gamedb):
    engine = registry.create_engine("Ratuki")
    engine.addPlayer("Ann")
    engine.addPlayer("Bob")
    engine.begin()
    engine.save()
    id_match = engine.match.idMatch

    resumed = ResumeEngine("Ratuki").resume(id_match)

    assert resumed is not None
    assert set(resumed.getListPlayers()) == {"Ann", "Bob"}


def test_resume_returns_none_for_an_unknown_match(gamedb):
    assert ResumeEngine("Ratuki").resume(999999) is None


@pytest.mark.parametrize(
    ("game", "plain", "bonus", "expected"),
    [
        (
            "Scrabble",
            {"dl": 0, "bingo": 0},
            {"dl": 1, "bingo": 1},
            {"dl": 1, "tl": 0, "dw": 0, "tw": 0, "bingo": 1},
        ),
        ("Qwirkle", {"qwirkles": 0}, {"qwirkles": 2}, {"qwirkles": 2}),
    ],
)
def test_resume_restores_sparse_entry_bonuses(gamedb, game, plain, bonus, expected):
    engine = cast("EntryGameEngine", registry.create_engine(game))
    engine.addPlayer("Ann")
    engine.addPlayer("Bob")
    engine.begin()
    # Entries without bonuses store no statistics rows, before and in between.
    engine.addEntry("Ann", 10, dict(plain))
    engine.addEntry("Bob", 20, dict(bonus))
    engine.addEntry("Ann", 12, dict(plain))
    engine.addEntry("Bob", 8, dict(plain))
    engine.addEntry("Ann", 15, dict(bonus))
    engine.save()
    id_match = cast("int", engine.match.idMatch)
    zero = dict.fromkeys(expected, 0)
    stored = [zero, expected, zero, zero, expected]

    resumed = cast("EntryGameEngine", ResumeEngine(game).resume(id_match))

    assert resumed is not None
    assert [cast("Any", e).getBonuses() for e in resumed.getRounds()] == stored

    # Saving rewrites the statistics rows, so they must survive a second trip.
    resumed.save()
    again = cast("EntryGameEngine", ResumeEngine(game).resume(id_match))
    assert again is not None
    assert [cast("Any", e).getBonuses() for e in again.getRounds()] == stored
