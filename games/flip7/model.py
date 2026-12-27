"""Flip 7 match and round models."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import ClassVar, cast

from core.engine.db import db
from core.model.match import GenericRound, GenericRoundMatch

logger = logging.getLogger(__name__)


class Flip7Match(GenericRoundMatch):
    """Round match for Flip 7: the highest total once someone reaches the top."""

    # Points for flipping seven different number cards, part of the round score.
    FLIP7_BONUS: ClassVar[int] = 15

    def __init__(self, players: Sequence[str] = ()) -> None:
        super().__init__(players)
        self.game = "Flip7"
        self.dealingp = 1  # the deal always passes to the next player
        self.top = 200

    def createRound(self, numround: int) -> Flip7Round:
        return Flip7Round(numround)

    def computeWinner(self) -> None:
        """Pick the single leader once the top score is reached.

        Players tied for the lead play on until one of them pulls ahead.
        """
        best = max(self.totalScores.values(), default=0)
        if best < self.top:
            return
        leaders = [p for p, score in self.totalScores.items() if score == best]
        if len(leaders) == 1:
            self.winner = leaders[0]

    def resumeMatch(self, idMatch: int) -> bool:
        """Reload the base match plus the top score."""
        if not super().resumeMatch(idMatch):
            return False
        cur = db.execute(
            "SELECT value FROM MatchExtras WHERE idMatch =? and key='Top';",
            (idMatch,),
        )
        row = cur.fetchone()
        if row:
            self.top = int(row["value"])
        return True

    def resumeExtraInfo(self, player: str, key: str, value: str) -> dict:
        if key in Flip7Round.FLAGS:
            return {key: int(value)}
        return {}

    def getTop(self) -> int:
        return self.top

    def setTop(self, top: int) -> None:
        if top <= 0:
            return
        self.top = top
        logger.debug("Top score set to %d", top)

    def flushToDB(self) -> None:
        """Persist the base match plus the top score and every round's flags."""
        super().flushToDB()
        db.execute(
            "INSERT OR REPLACE INTO MatchExtras (idMatch,key,value) "
            "VALUES (?,'Top',?);",
            (self.idMatch, self.top),
        )
        # Zeros are stored too: the bust rate counts every round played.
        for rnd in cast("list[Flip7Round]", self.rounds):
            for player in rnd.getScore():
                for key in Flip7Round.FLAGS:
                    db.execute(
                        "INSERT OR REPLACE INTO RoundStatistics "
                        "(idMatch,nick,idRound,key,value) "
                        "VALUES (?,?,?,?,?);",
                        (
                            self.idMatch,
                            player,
                            rnd.getNumRound(),
                            key,
                            int(rnd.hasFlag(player, key)),
                        ),
                    )


class Flip7Round(GenericRound):
    """One Flip 7 round, remembering who busted and who flipped seven."""

    FLAGS: ClassVar[tuple[str, ...]] = ("flip7", "bust")

    def __init__(self, numround: int) -> None:
        super().__init__(numround)
        self.flags: dict[str, dict] = {}

    def addExtraInfo(self, player: str, extras: dict) -> None:
        self.flags[player] = dict(extras)

    def hasFlag(self, player: str, key: str) -> bool:
        return bool(self.flags.get(player, {}).get(key))

    def isFlip7(self, player: str) -> bool:
        return self.hasFlag(player, "flip7")

    def isBust(self, player: str) -> bool:
        return self.hasFlag(player, "bust")
