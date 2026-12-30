"""A judge worker starts while another process is writing the home's databases: it only reads them."""
import json
import os
import subprocess
import sys

from decompnet.app.engine import RomNetwork
from decompnet.writer_gate import WriterGate

LAUNCH = 'import sys\nfrom decompnet.app.cli import main\nsys.exit(main(sys.argv[1:]))'


def test_it_starts_while_every_writer_gate_of_the_home_is_held(tmp_path):
    """Seen 48 s and over 5 minutes beside a busy app: the match library's gate, and the catalog's behind it."""
    internal = tmp_path / '.decomp'
    internal.mkdir()
    net = RomNetwork(internal / 'decomp.db', tmp_path, project_databases=True)
    gates = [net.store.writer_gate, net.match_library.writer_gate, net._project_files.publication]
    assert all(isinstance(gate, WriterGate) for gate in gates)
    holds = [gate.hold() for gate in gates]
    for hold in holds:
        hold.__enter__()
    try:
        done = subprocess.run([sys.executable, '-c', LAUNCH, 'judge-worker'], input=json.dumps({'op': 'describe'}) + '\n',
                              capture_output=True, text=True, timeout=120,
                              env=dict(os.environ, DECOMP_HOME=str(tmp_path), DECOMP_WINDOW='0', DECOMP_TRAY='0'))
    finally:
        for hold in reversed(holds):
            hold.__exit__(None, None, None)
    assert json.loads(done.stdout.splitlines()[-1])['projects'] == [], done.stderr[-2000:]
