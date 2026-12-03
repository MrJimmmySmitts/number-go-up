"""The Tavern's games: coin, the Taproom and (later) one game per stat (no toolkit).

Each game's state is worked out from its :mod:`~numbergoup.games.ledger`
entries, the stat levels and the time, never stored as running totals, so two
synced devices always agree. Games never give XP: only real tasks do. See
``docs/tavern-games.md``.
"""
