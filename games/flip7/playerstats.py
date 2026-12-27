"""Cards the player statistics show for a player in Flip 7."""

from __future__ import annotations

from PySide6.QtCore import QCoreApplication

from core.engine.db import db
from core.engine.playerstats import PlayerStat
from core.model.match import GenericMatch

_FLAGS = """
    SELECT rs.key AS flag, SUM(CAST(rs.value AS INTEGER)) AS times,
        COUNT(*) AS rounds
    FROM RoundStatistics rs JOIN Match m ON m.idMatch=rs.idMatch
    WHERE m.state=? AND m.Game_name='Flip7' AND rs.nick=?
    GROUP BY rs.key
"""

_BEST_ROUND = """
    SELECT MAX(r.score) AS best FROM Round r JOIN Match m ON m.idMatch=r.idMatch
    WHERE m.state=? AND m.Game_name='Flip7' AND r.nick=?
"""


def player_stats(game: str, nick: str) -> list[PlayerStat]:
    """Best round, Flip 7s made and how often the player busts."""
    params = (GenericMatch.FINISHED, nick)
    rows = {r["flag"]: r for r in db.queryDict(_FLAGS, params)}
    cards = []
    best = db.queryDict(_BEST_ROUND, params)
    if best and best[0]["best"] is not None:
        cards.append(
            PlayerStat(
                QCoreApplication.translate("Flip7Stats", "Best round"),
                str(best[0]["best"]),
            )
        )
    if "flip7" in rows:
        cards.append(
            PlayerStat(
                QCoreApplication.translate("Flip7Stats", "Flip 7s"),
                str(rows["flip7"]["times"]),
            )
        )
    if "bust" in rows:
        times, rounds = rows["bust"]["times"], rows["bust"]["rounds"]
        tip = QCoreApplication.translate("Flip7Stats", "{} of {} rounds")
        cards.append(
            PlayerStat(
                QCoreApplication.translate("Flip7Stats", "Busts"),
                f"{times * 100 / rounds:.0f}%",
                tip.format(times, rounds),
            )
        )
    return cards
