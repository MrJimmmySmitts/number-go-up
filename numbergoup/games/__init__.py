"""The Town Square's games: coin, the legacy Taproom and the Side Quests (no toolkit).

Each game's state is worked out from its :mod:`~numbergoup.games.ledger`
entries, the character level and the time, never stored as running totals, so two
synced devices always agree. Games never give XP: only real tasks do. See
``docs/tavern-games.md``.
"""
