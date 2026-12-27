"""Flip 7: bonus and winner rules, persistence, input widget and statistics."""

from core.registry import registry
from games.flip7.widget import Flip7Widget

PLAYERS = ["O'Brien", "Alice", "Bob"]


def points(scores):
    """Card points for every player, in playing order."""
    return dict(zip(PLAYERS, scores, strict=True))


def play(engine, scores, flip7=None, busts=()):
    """Commit one round of scores, bonus included."""
    engine.openRound(engine.getNumRound())
    engine.setRoundWinner(max(scores, key=lambda p: scores[p]))
    for player, score in scores.items():
        engine.addRoundInfo(
            player,
            score,
            {"flip7": int(player == flip7), "bust": int(player in busts)},
        )
    engine.commitRound()


def make_engine():
    engine = registry.create_engine("Flip7")
    for player in PLAYERS:
        engine.addPlayer(player)
    engine.begin()
    return engine


def test_leader_at_the_top_wins(gamedb):
    engine = make_engine()
    play(engine, points((150, 156, 10)))
    assert engine.getWinner() is None
    play(engine, points((60, 50, 10)))
    assert engine.getWinners() == ["O'Brien"]


def test_tie_for_the_lead_plays_on(gamedb):
    engine = make_engine()
    engine.setTop(50)
    play(engine, points((60, 60, 10)))
    assert engine.getWinner() is None
    play(engine, points((0, 5, 100)))
    assert engine.getWinners() == ["Bob"]


def test_save_and_resume_round_trip(gamedb):
    engine = make_engine()
    engine.setTop(300)
    play(engine, points((10, 20, 0)), busts=("Bob",))
    play(engine, points((30, 0, 25)), flip7="Bob", busts=("Alice",))
    engine.save()

    resumed = registry.create_engine("Flip7")
    assert resumed.resume(engine.match.idMatch)
    assert resumed.getTop() == 300
    assert resumed.getScoreFromPlayer("Bob") == 25
    first, second = resumed.getRounds()
    assert first.isBust("Bob") and not first.isFlip7("Bob")
    assert second.isFlip7("Bob") and second.isBust("Alice")


def test_statistics_cards(gamedb):
    engine = make_engine()
    engine.setTop(30)
    play(engine, points((45, 0, 0)), flip7="O'Brien", busts=("Bob",))

    definition = registry.get("Flip7")
    assert definition is not None
    cards = [card.value for card in definition.player_stats("O'Brien")]
    assert cards == ["45", "1", "0%"]


def test_input_widget(qapp, gamedb):
    widget = registry.create_widget("Flip7", PLAYERS, None, None)
    assert isinstance(widget, Flip7Widget)
    inputs = widget.gameInput.playerInputList
    ann, bob, cy = (inputs[p] for p in PLAYERS)
    assert not widget.commitRoundButton.isEnabled()

    ann.scoreSpinBox.setValue(20)
    bob.scoreSpinBox.setValue(30)
    bob.toggleFlip7()
    assert bob.scoreSpinBox.lineEdit().text() == "45"
    bob.toggleFlip7()
    assert bob.scoreSpinBox.lineEdit().text() == "30"
    bob.toggleFlip7()
    cy.bustButton.plusone()
    assert cy.getScore() == 0
    assert widget.commitRoundButton.isEnabled()

    ann.toggleFlip7()  # only one player can flip seven
    assert not bob.isFlip7()
    assert (ann.getScore(), bob.getScore()) == (35, 30)
    ann.toggleFlip7()
    bob.toggleFlip7()

    widget.commitRound()
    assert [widget.engine.getScoreFromPlayer(p) for p in PLAYERS] == [20, 45, 0]
    assert all(piw.getScore() is None for piw in inputs.values())
    widget.detailGroup.updateRound()
    cell = widget.detailGroup.table.item(0, 2)
    assert cell is not None and cell.text() == "Bust"


def test_bonus_on_an_empty_field(qapp, gamedb):
    widget = registry.create_widget("Flip7", PLAYERS, None, None)
    inputs = widget.gameInput.playerInputList
    ann, bob, cy = (inputs[p] for p in PLAYERS)
    for other in (bob, cy):
        other.scoreSpinBox.setValue(10)

    ann.toggleFlip7()
    assert ann.getScore() == 15
    assert not widget.commitRoundButton.isEnabled()  # no card points yet
    ann.toggleFlip7()
    assert ann.getScore() is None

    ann.bustButton.plusone()
    ann.toggleFlip7()  # takes the bust back
    assert not ann.isBust() and ann.getScore() == 15


def test_quick_statistics(qapp, gamedb):
    engine = make_engine()
    engine.setTop(30)
    play(engine, points((45, 0, 0)), flip7="O'Brien", busts=("Bob",))
    other = make_engine()  # unfinished: must not count
    play(other, points((5, 0, 0)), busts=("O'Brien",))
    other.save()

    for stats in (
        registry.create_stats_engine("Flip7"),
        registry.create_particular_stats_engine("Flip7"),
    ):
        stats.update(PLAYERS)
        rows = {r["nick"]: r for r in stats.getPlayerGameStats("Flip7")}
        keys = ("max_round_score", "flip7s", "busts")
        assert [rows["O'Brien"][k] for k in keys] == [45, 1, 0]
        assert [rows["Bob"][k] for k in keys] == [0, 0, 1]

    box = registry.create_quick_stats("Flip7", PLAYERS, None).gs
    assert box.playerStatsKeys[-3:] == ["max_round_score", "flip7s", "busts"]
    assert not {"avgscore", "sumscore"} & set(box.playerStatsKeys)
