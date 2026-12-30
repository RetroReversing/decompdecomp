import sqlite3
from types import SimpleNamespace

from decompnet.app import store_order_autopilot, store_order_climb


def test_a_rom_projects_header_is_read_from_its_database_row(monkeypatch):
    """The header comes back as a sqlite3.Row, which has no `.get`: the saved-source pass ended there for every function."""
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    row = db.execute("SELECT 'typedef int s32;' AS header").fetchone()
    seen = []
    monkeypatch.setattr(store_order_climb, 'eligible', lambda net, proj, fn, source, header: seen.append(header))
    net = SimpleNamespace(fork_slug=lambda slug: None, _context=lambda pid, unit: row)
    assert not store_order_autopilot.run(net, None, {'slug': 'game', 'id': 1}, {'best_source': 'x', 'name': 'f', 'unit': ''})
    assert seen == ['typedef int s32;']
