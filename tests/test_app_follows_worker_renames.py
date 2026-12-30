"""A rename made by a worker process reaches the app's own symbol table (a GBA game's Autopilot named SwitchFlashBank
in its worker; the app kept the old table and judged three exact functions as not matching until a restart)."""
import threading
from collections import OrderedDict

from decompnet.app.engine.core import Core
from decompnet.store import Store


class _Engine:
    symbols = Core.symbols
    _build_symbols = Core._build_symbols

    def __init__(self, store):
        self._judged_symbols = threading.local()
        self._sym_override = {}
        self._syms = OrderedDict()
        self._xrefs = {1: 'built before'}
        self.store = store

    def project_store(self, project_id):
        return self.store


def test_a_rename_through_another_connection_rebuilds_the_table(tmp_path):
    app, worker = Store(str(tmp_path / 'project.sqlite3')), Store(str(tmp_path / 'project.sqlite3'))
    with worker.tx() as db:
        db.execute("INSERT INTO symbols(project_id,name,address,size,kind) VALUES(1,'sub_080439FC',134495740,36,'func')")
    net = _Engine(app)
    table = net.symbols(1)
    assert net.symbols(1) is table and net._xrefs
    with worker.tx() as db:
        db.execute("UPDATE symbols SET name='SwitchFlashBank' WHERE project_id=1")
    assert net.symbols(1).resolve('SwitchFlashBank') == 134495740
    assert not net._xrefs
