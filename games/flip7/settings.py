"""Default settings for Flip 7 (the score that ends the game)."""

from PySide6.QtCore import QCoreApplication

# Strings registered for lupdate extraction:
QCoreApplication.translate("Flip7Settings", "End score")
QCoreApplication.translate("Flip7Settings", "Score a player must reach to end the game")

game_settings = {
    "flip7_top_score": {
        "value": 200,
        "type": "int",
        "min": 1,
        "max": 1000,
        "displayname": "End score",
        "description": "Score a player must reach to end the game",
        "context": "Flip7Settings",
    },
}
