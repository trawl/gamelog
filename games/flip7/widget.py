"""Flip 7 scoreboard widgets: score input, per-player boxes, table and plot."""

from __future__ import annotations

from typing import cast

from PySide6 import QtCore, QtGui
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QMessageBox,
    QSizePolicy,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.engine.settings import appsettings
from core.ui.game import (
    ColourBonusButton,
    GameInputWidget,
    GameNotImplementedException,
    GamePlayerWidget,
    GameRoundPlot,
    GameRoundsDetail,
    GameRoundTable,
    GameWidget,
    ScoreSpinBox,
)
from core.ui.game.stats import GeneralQuickStats, ParticularQuickStats, QuickStatsTW
from games.flip7.engine import Flip7Engine
from games.flip7.model import Flip7Match

# Most card points in one round, before the Flip 7 bonus: 12 down to 6,
# doubled, plus every modifier card.
MAX_CARD_POINTS = 156
# Least round score with a Flip 7: the cards 0 to 6, plus the bonus.
MIN_FLIP7_SCORE = 21 + Flip7Match.FLIP7_BONUS


class Flip7Widget(GameWidget):
    """Scoreboard tab for Flip 7, with a configurable end score."""

    def createEngine(self) -> None:
        if self.game != "Flip7":
            raise GameNotImplementedException(f"No engine for game {self.game}")
        self.engine = Flip7Engine()

    def initUI(self) -> None:
        super().initUI()
        self.dealerPolicyCheckBox.hide()
        self.retranslateUI()

    def addExtraConfig(self) -> None:
        """Add the end-score spin box to the match configuration panel."""
        super().addExtraConfig()
        engine = cast("Flip7Engine", self.engine)
        if engine.getNumRound() == 1:  # a match in progress keeps its own
            engine.setTop(int(appsettings["flip7_top_score"] or 200))
        self.topPointsScoreBox = ScoreSpinBox(self.matchGroup)
        self.topPointsScoreBox.setRange(1, 1000)
        self.topPointsScoreBox.setValue(engine.getTop())
        self.topPointsScoreBox.lineEdit().setFocusPolicy(
            QtCore.Qt.FocusPolicy.ClickFocus
        )
        self.topPointsScoreBox.setReadOnly(engine.getNumRound() > 1)
        self.topPointsScoreBox.valueChanged.connect(self.changeTop)
        self.topPointsScoreBox.setSizePolicy(
            QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Maximum
        )
        self.matchGroupLayout.addWidget(
            self.topPointsScoreBox, alignment=QtCore.Qt.AlignmentFlag.AlignLeft
        )

    def addPlayerWidgets(self) -> None:
        """Lay out a score box per player, in two columns for large tables."""
        np = len(self.players)
        if np <= 6:
            self.playersLayout = QVBoxLayout()
        else:
            self.playersLayout = QGridLayout()
            self.matchGroup.setMinimumWidth(int(self.matchGroup.minimumWidth() * 1.5))
        self.matchGroupLayout.addLayout(self.playersLayout)
        self.playerGroupBox = {}
        for player in self.players:
            pw = GamePlayerWidget(player, self.playerColour(player), self.matchGroup)
            pw.updateDisplay(self.engine.getScoreFromPlayer(player))
            if player == self.engine.getDealer():
                pw.setDealer()
            self.playerGroupBox[player] = pw
        self._placePlayerWidgets()

    def _placePlayerWidgets(self) -> None:
        for i, player in enumerate(self.engine.getListPlayers()):
            pw = self.playerGroupBox[player]
            if isinstance(self.playersLayout, QGridLayout):
                self.playersLayout.addWidget(pw, i // 2, i % 2)
            else:
                self.playersLayout.addWidget(pw)

    def updatePlayerOrder(self) -> None:
        for pw in self.playerGroupBox.values():
            self.playersLayout.removeWidget(pw)
        self._placePlayerWidgets()
        for player, pw in self.playerGroupBox.items():
            pw.setColour(self.playerColour(player))
        self.detailGroup.updateColours(self.orderedColours())
        self.detailGroup.updatePlayerOrder()
        self.gameInput.updatePlayerOrder()

    def createGameInputWidget(self, parent: QWidget | None = None) -> Flip7InputWidget:
        return Flip7InputWidget(self.engine, parent)

    def createRoundsDetail(self, parent: QWidget | None = None) -> Flip7RoundsDetail:
        return Flip7RoundsDetail(self.engine, parent)

    def commitRoundSanityCheck(self, interactive: bool = False) -> bool:
        """Every player needs a score, or to be marked as bust."""
        inputs = cast("Flip7InputWidget", self.gameInput)
        for player, score in inputs.getScores().items():
            flip7 = inputs.getFlags(player)["flip7"]
            if score is None or (flip7 and score < MIN_FLIP7_SCORE):
                msg = self.tr("{} score is not valid").format(player)
                if interactive:
                    QMessageBox.warning(self, self.game, msg)
                return False
        return True

    def getPlayerExtraInfo(self, player: str) -> dict | None:
        return cast("Flip7InputWidget", self.gameInput).getFlags(player)

    def updatePanel(self) -> None:
        super().updatePanel()
        self.topPointsScoreBox.setReadOnly(self.engine.getNumRound() > 1)

    def changeTop(self, newtop: int | None = None) -> None:
        """Apply a new end score and refresh the plot's limit line."""
        if newtop is None:
            return
        cast("Flip7Engine", self.engine).setTop(int(newtop))
        self.detailGroup.updatePlot()


class Flip7InputWidget(GameInputWidget):
    """Score entry: one box per player, with Flip 7 and bust buttons."""

    def initUI(self) -> None:
        self.widgetLayout = QGridLayout(self)
        for player in self.engine.getListPlayers():
            piw = Flip7PlayerInputWidget(player, self.playerColour(player), self)
            piw.changed.connect(self.changed)
            piw.flip7Set.connect(self.changedFlip7)
            self.playerInputList[player] = piw
        self._placeInputs()

    def _placeInputs(self) -> None:
        """One row of boxes, or two rows from seven players on."""
        players = self.engine.getListPlayers()
        columns = len(players) if len(players) <= 6 else (len(players) + 1) // 2
        for i, player in enumerate(players):
            self.widgetLayout.addWidget(
                self.playerInputList[player], i // columns, i % columns
            )

    def changedFlip7(self, player: str) -> None:
        """Only one player can flip seven: the round ends there and then."""
        for other, piw in self.playerInputList.items():
            if other != player:
                piw.clearFlip7()

    def getWinner(self) -> str:
        """The round goes to the highest score."""
        totals = {
            player: piw.getScore() or 0 for player, piw in self.playerInputList.items()
        }
        return max(totals, key=lambda p: totals[p])

    def getFlags(self, player: str) -> dict:
        piw = self.playerInputList[player]
        return {"flip7": int(piw.isFlip7()), "bust": int(piw.isBust())}

    def updatePlayerOrder(self) -> None:
        for piw in self.playerInputList.values():
            self.widgetLayout.removeWidget(piw)
        self._placeInputs()
        super().updatePlayerOrder()


class Flip7PlayerInputWidget(QGroupBox):
    """Per-player input box: card points above the Flip 7 and bust buttons."""

    changed = QtCore.Signal()
    flip7Set = QtCore.Signal(str)

    def __init__(self, player: str, colour: QColor, parent=None) -> None:
        super().__init__(parent)
        self.player = player
        self.setTitle(player)
        self.mainLayout = QVBoxLayout(self)

        self.scoreSpinBox = ScoreSpinBox(self)
        self.scoreSpinBox.setHideMinimum(False)  # zero is a valid score
        self.scoreSpinBox.setRange(0, MAX_CARD_POINTS + Flip7Match.FLIP7_BONUS)
        self.mainLayout.addWidget(self.scoreSpinBox)
        self.scoreSpinBox.valueChanged.connect(self.changed)
        self.scoreSpinBox.spacePressed.connect(self.toggleFlip7)

        buttons = QHBoxLayout()
        self.mainLayout.addLayout(buttons)
        self.flip7Button = ColourBonusButton("flip7", size=44, parent=self)
        self.bustButton = ColourBonusButton("bust", size=44, parent=self)
        buttons.addStretch()
        buttons.addWidget(self.flip7Button)
        buttons.addWidget(self.bustButton)
        buttons.addStretch()
        self.flip7Button.bonusChanged.connect(self._flip7Changed)
        self.bustButton.bonusChanged.connect(self._bustChanged)

        self.setColour(colour)
        self.reset()

    def setColour(self, colour: QColor) -> None:
        css = """
            QGroupBox {{ font-size: 24px; font-weight: bold; color:rgb({},{},{});}}
            QGroupBox:focus-within {{ border: 2px solid #0078d7; }}
            QGroupBox::title {{
                    subcontrol-origin: margin;
                    subcontrol-position: top center;
                    padding: 0 10px;
                    background-color: transparent;
            }}
        """
        self.setStyleSheet(css.format(colour.red(), colour.green(), colour.blue()))
        self.scoreSpinBox.setColour(colour)
        self.flip7Button.setColour(colour)
        self.bustButton.setColour(colour)

    def reset(self) -> None:
        self.flip7Button.setValue(0)
        self.bustButton.setValue(0)
        self.scoreSpinBox.setReadOnly(False)
        self.scoreSpinBox.reset()
        self.changed.emit()

    def toggleFlip7(self) -> None:
        self.flip7Button.plusone()

    def _flip7Changed(self, *_args) -> None:
        if self.isFlip7():
            if self.isBust():
                self.bustButton.setValue(0)
                self._bustChanged()
            self._addBonus()
            self.flip7Set.emit(self.player)
        else:
            self._removeBonus()
        self.changed.emit()

    def _bustChanged(self, *_args) -> None:
        """A bust scores nothing: fix the field at zero while it is set."""
        if self.isBust():
            self.flip7Button.setValue(0)
            self.scoreSpinBox.setValue(0)
            self.scoreSpinBox.setReadOnly(True)
        else:
            self.scoreSpinBox.setReadOnly(False)
            self.scoreSpinBox.reset()
        self.changed.emit()

    def clearFlip7(self) -> None:
        if self.isFlip7():
            self.flip7Button.setValue(0)
            self._removeBonus()

    def _addBonus(self) -> None:
        score = self.scoreSpinBox.value() or 0
        self.scoreSpinBox.setValue(score + Flip7Match.FLIP7_BONUS)

    def _removeBonus(self) -> None:
        """Take the bonus back, leaving the field empty if nothing else is in."""
        score = (self.scoreSpinBox.value() or 0) - Flip7Match.FLIP7_BONUS
        if score > 0:
            self.scoreSpinBox.setValue(score)
        else:
            self.scoreSpinBox.reset()

    def getScore(self) -> int | None:
        """Round score, bonus included; ``None`` while not entered."""
        return self.scoreSpinBox.value()

    def isFlip7(self) -> bool:
        return self.flip7Button.count > 0

    def isBust(self) -> bool:
        return self.bustButton.count > 0

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.scoreSpinBox.setFocus()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == QtCore.Qt.Key.Key_Space:
            event.accept()
            self.toggleFlip7()
            return
        super().keyPressEvent(event)


class Flip7RoundsDetail(GameRoundsDetail):
    """Rounds detail panel for Flip 7, defaulting to the plot tab."""

    def __init__(self, engine, parent=None) -> None:
        super().__init__(engine, parent)
        self.setCurrentWidget(self.plot)

    def createRoundTable(self, engine, parent=None) -> Flip7RoundTable:
        return Flip7RoundTable(self.engine, parent)

    def createRoundPlot(self, engine, parent=None) -> Flip7RoundPlot:
        return Flip7RoundPlot(self.engine, self)

    def createQSBox(self, parent=None) -> Flip7QSTW:
        # getGame() is typed str | None; a live engine always has a game name.
        return Flip7QSTW(
            self.engine.getGame(),  # pyright: ignore[reportArgumentType]
            self.engine.getListPlayers(),
            self,
        )


class Flip7RoundTable(GameRoundTable):
    """Per-round score table, highlighting Flip 7s and busts."""

    FLIP7_COLOUR = 0xFFFF99
    BUST_COLOUR = 0xA0A0A4

    def insertRound(self, r) -> None:
        i = r.getNumRound() - 1
        self.insertRow(i)
        for j, player in enumerate(self.engine.getListPlayers()):
            item = QTableWidgetItem(str(r.getPlayerScore(player)))
            item.setFlags(item.flags() ^ QtCore.Qt.ItemFlag.ItemIsEditable)
            item.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
            background = None
            if r.isFlip7(player):
                item.setText(self.tr("{} (Flip 7)").format(r.getPlayerScore(player)))
                font = item.font()
                font.setBold(True)
                item.setFont(font)
                background = self.FLIP7_COLOUR
            elif r.isBust(player):
                item.setText(self.tr("Bust"))
                background = self.BUST_COLOUR
            if background is not None:
                item.setBackground(QtGui.QBrush(QColor(background)))
                item.setForeground(QtGui.QBrush(QColor(0, 0, 0)))
            self.setItem(i, j, item)
        self.scrollToBottom()


class Flip7RoundPlot(GameRoundPlot):
    """Cumulative-score plot with the end score drawn as a line."""

    def updatePlot(self) -> None:
        super().updatePlot()
        if not self.isPlotInited():
            return
        self.canvas.clearPlotContents()
        self.canvas.addLimit(self.engine.getTop())
        for player in self.engine.getListPlayers():
            scores = [0]
            for rnd in self.engine.getRounds():
                scores.append(scores[-1] + rnd.getPlayerScore(player))
            self.canvas.addSeries(scores, player)


class Flip7QSTW(QuickStatsTW):
    """Quick-stats tab set for Flip 7."""

    def initStatsWidgets(self) -> None:
        self.gs = Flip7QSBox(self.game, self)
        self.ps = Flip7PQSBox(self.game, self)


class Flip7QSBox(GeneralQuickStats):
    """Quick-stats page with round figures instead of average and total."""

    def __init__(self, gname: str, parent: QWidget | None = None) -> None:
        super().__init__(gname, parent)
        for key, header in (("avgscore", "Average"), ("sumscore", "Total")):
            self.playerStatsKeys.remove(key)
            self.playerStatsHeaders.remove(header)
        self.playerStatsKeys += ["max_round_score", "flip7s", "busts"]
        self.playerStatsHeaders += [
            self.tr("Best Round"),
            self.tr("Flip 7s"),
            self.tr("Busts"),
        ]
        self.updateContent()


class Flip7PQSBox(Flip7QSBox, ParticularQuickStats):
    """Player-filtered variant of the Flip 7 quick-stats page."""
