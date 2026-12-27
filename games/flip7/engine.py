"""Flip 7 play-time engine."""

from __future__ import annotations

import logging
from typing import cast

from core.engine.db import db
from core.engine.engine import RoundGameEngine, readInput
from core.engine.stats import ParticularStatsEngine, StatsEngine
from games.flip7.model import Flip7Match

logger = logging.getLogger(__name__)


class Flip7Engine(RoundGameEngine):
    """Round engine driving a Flip 7 match up to its top score."""

    def __init__(self) -> None:
        if not hasattr(self, "game"):
            self.game = "Flip7"
        RoundGameEngine.__init__(self)

    def getTop(self) -> int:
        return cast("Flip7Match", self.match).getTop()

    def setTop(self, top: int) -> None:
        cast("Flip7Match", self.match).setTop(top)

    def printExtraPlayerStats(self, player: str) -> None:
        pass

    def printExtraStats(self) -> None:
        print(f"Match top: {self.getTop()}")

    def runRoundPlayer(self, player: str, winner: str | None = None) -> None:
        """CLI harness: read a player's round score and Flip 7 / bust flags."""
        score = readInput(
            f"{player} round score, bonus included (-1 for bust): ",
            int,
            lambda x: x >= -1,
            "Sorry, invalid score number.",
        )
        flip7 = 0
        if score >= 0 and player == winner:
            flip7 = readInput(
                f"{player} Flip 7? [0/1]: ",
                int,
                lambda x: x in [0, 1],
                "Sorry, answer 0 or 1.",
            )
        self.addRoundInfo(
            player, max(score, 0), {"flip7": flip7, "bust": int(score < 0)}
        )

    def extraStubConfig(self) -> None:
        """CLI harness: prompt for the match's top score."""
        top = readInput("Top score: ", int, lambda x: x > 0)
        self.setTop(top)


# One WHERE only: ParticularStatsEngine splices its player filter into each one.
_ROUND_STATS = """
    SELECT r.nick AS player,
        MAX(r.score) AS max_round_score,
        SUM(CASE WHEN rs.key='flip7' THEN CAST(rs.value AS INTEGER) ELSE 0 END)
            AS flip7s,
        SUM(CASE WHEN rs.key='bust' THEN CAST(rs.value AS INTEGER) ELSE 0 END)
            AS busts
    FROM Match
        JOIN Round r ON r.idMatch = Match.idMatch
        JOIN RoundStatistics rs ON rs.idMatch = r.idMatch
            AND rs.idRound = r.idRound AND rs.nick = r.nick
    WHERE Match.state = 1 AND Match.Game_name = 'Flip7'
    GROUP BY r.nick
"""


class Flip7StatsEngine(StatsEngine):
    """Adds each player's best round, Flip 7s and busts."""

    _roundstatsquery = _ROUND_STATS

    def update(self, players: list[str] | None = None) -> None:
        """Merge the round figures into the player statistics."""
        super().update(players)
        if not self.generalplayerstats:
            return
        query = self._roundstatsquery
        rows = {r["player"]: r for r in db.queryDict(query, self._bound_params(query))}
        for stats in self.generalplayerstats:
            row = rows.get(stats["nick"])
            if stats["game"] == "Flip7" and row:
                for key in ("max_round_score", "flip7s", "busts"):
                    stats[key] = row[key]


class Flip7ParticularStatsEngine(Flip7StatsEngine, ParticularStatsEngine):
    """Flip 7 statistics restricted to an exact set of players."""

    def updatePlayers(self, players: list[str] | None) -> None:
        """Splice the player filter into the round statistics query too."""
        super().updatePlayers(players)
        if players:
            self._roundstatsquery = _ROUND_STATS.replace(
                "WHERE Match.state", f"WHERE Match.{self._newclause} AND Match.state"
            )


if __name__ == "__main__":
    re = Flip7Engine()
    re.gameStub()
