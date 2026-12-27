from core.registry import GameDefinition, registry

registry.register(
    GameDefinition(
        "Flip7",
        12,
        "Flip 7 card game",
        "Standard rules",
        "games.flip7.model:Flip7Match",
        "games.flip7.engine:Flip7Engine",
        "games.flip7.widget:Flip7Widget",
        "games.flip7.widget:Flip7QSTW",
        "games.flip7.engine:Flip7StatsEngine",
        "games.flip7.engine:Flip7ParticularStatsEngine",
        settings_factory="games.flip7.settings:game_settings",
        rules_doc="flip7",
        short_name="F7",
        player_stats_factory="games.flip7.playerstats:player_stats",
    )
)
