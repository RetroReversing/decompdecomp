"""A function filed in a folder of the ROM export's source (app/source_folders.py)."""
import pytest

from decompnet.app import saves
from decompnet.app.polish_history import detail
from decompnet.app.source_folders import normalise, set_folder
from decompnet.network import NetworkError

from .test_claims import _game


@pytest.mark.parametrize('given,want', [('audio/sfx', 'audio/sfx'), ('src/audio/', 'audio'), (' a\\b ', 'a/b'),
                                        ('', ''), ('player.c_parts', 'player.c_parts')])
def test_a_folder_is_normalised_under_src(given, want):
    assert normalise(given) == want


@pytest.mark.parametrize('bad', ['../up', 'a/../b', 'a b', '/etc/./x', 'x;rm'])
def test_a_folder_that_could_leave_src_is_refused(bad):
    with pytest.raises(NetworkError):
        normalise(bad)


def test_a_folder_is_recorded_shown_in_the_drawer_and_cleared(tmp_path):
    net, pid = _game(tmp_path, [('f', 20, 'matched')])
    assert 'src/audio/sfx/' in set_folder(net, 'game', 'f', 'audio/sfx')
    fn = net._function('f', 'game')
    assert fn['source_folder'] == 'audio/sfx'
    assert detail(net.project_store(pid), fn, history=False)['source_folder'] == 'audio/sfx'
    set_folder(net, 'game', 'f', '')
    assert net._function('f', 'game')['source_folder'] is None


def test_the_export_writes_a_filed_function_in_its_folder():
    """export.py builds the path from the row's folder, else its segment's."""
    from pathlib import Path
    text = (Path(__file__).parents[1] / 'src/decompnet/rom/export.py').read_text()
    assert 'folder = row.get("source_folder") or f["seg"]' in text
    assert 'out / "src" / folder /' in text and 'build/src/{folder}/' in text


def test_a_save_carries_the_folders(tmp_path):
    net, pid = _game(tmp_path, [('f', 20, 'matched'), ('g', 20, 'matched')])
    set_folder(net, 'game', 'f', 'audio')
    assert saves.source_folders(net.project_store(pid), pid) == {'f': 'audio'}


def test_agents_see_the_folders_already_in_use(tmp_path):
    from decompnet.app.source_folders import listing
    net, pid = _game(tmp_path, [('f', 20, 'matched'), ('g', 20, 'matched'), ('h', 20, 'matched')])
    assert 'No source folders yet' in listing(net.project_store(pid), pid)
    set_folder(net, 'game', 'f', 'audio')
    answer = set_folder(net, 'game', 'g', 'audio')
    set_folder(net, 'game', 'h', 'player')
    assert 'audio (2)' in answer
    assert listing(net.project_store(pid), pid).endswith('audio (2), player (1).')


def _files(tmp_path, *files, polished=True):
    """A game whose source files hold these (name, instructions) functions, padded to 16 bytes with a gap between."""
    net, pid = _game(tmp_path, [(name, n, 'matched') for file in files for name, n in file])
    at = 0x80001000
    with net.project_store(pid).tx() as db:
        for file in files:
            for name, n in file:
                db.execute("UPDATE functions SET readable=?, vram=?, description=? WHERE name=?", (polished, at, f'does {name}', name))
                at += n * 4
            assert at % 16, 'a file that fills its last 16 bytes leaves no gap'
            at = (at + 15) & ~15
    return net, pid


def _folders(net):
    return {r['name']: r['folder'] for r in net.function_map('game')}


def test_the_filing_helper_is_given_whole_source_files(tmp_path):
    from decompnet.app import filing_agents
    net, pid = _files(tmp_path, [('f', 20), ('g', 21)], [('h', 21)])
    agent, _ = net.local_agent('filer')
    assert filing_agents.left(net, 'game') == 3
    set_folder(net, 'game', 'f', 'audio')
    listing = filing_agents.list_unfiled(net, agent, 'game')
    assert '2 polished functions' in listing and 'audio (1)' in listing
    assert 'File 0x80001000-0x800010a4, 2 functions. Filed so far: audio (1).' in listing
    assert 'Also in it: f [audio]' in listing and '- g @ 0x80001050: does g' in listing
    assert '1 functions. None filed yet; the files beside it are in audio.' in listing
    answer = filing_agents.set_many(net, agent, 'game', '{"g": "audio", "h": "player", "nope": "x"}')
    assert answer.startswith('Filed 2 functions; 0 polished') and 'nope' in answer
    assert 'Nothing left' in filing_agents.list_unfiled(net, agent, 'game')
    with pytest.raises(NetworkError):
        filing_agents.set_many(net, agent, 'game', '{"g": "../out"}')
    with pytest.raises(ValueError):
        filing_agents.configure(net, 'game', {'task': 'filing'}, 1)


def test_tiny_functions_go_with_their_file(tmp_path):
    """Aero Fighters Assault's 190 empty callbacks were all filed in `object`, for the 'obj' in their names."""
    from decompnet.app import filing_agents
    net, pid = _files(tmp_path, [('initStage', 60), ('noopObj', 2), ('updateStage', 40), ('getObjByte', 3)])
    agent, _ = net.local_agent('filer')
    assert '(tiny: goes with its file)' in filing_agents.list_unfiled(net, agent, 'game')
    answer = filing_agents.set_many(net, agent, 'game', '{"initStage": "stage", "updateStage": "stage"}')
    assert 'Filed 2 functions, and 2 tiny ones with the rest of their files; 0 polished' in answer
    assert set(_folders(net).values()) == {'stage'}


def test_two_filing_helpers_get_different_files(tmp_path, monkeypatch):
    from decompnet.app import filing_agents
    net, pid = _files(tmp_path, [('a', 21), ('b', 20)], [('c', 21)])
    one, two, three = (net.local_agent(name)[0] for name in ('one', 'two', 'three'))
    first, second = (filing_agents.list_unfiled(net, agent, 'game', 1) for agent in (one, two))
    assert '- a @' in first and '- b @' not in first and '- c @' in second and '- a @' not in second
    assert 'reserved by other helpers' in filing_agents.list_unfiled(net, three, 'game')
    assert '- b @' in filing_agents.list_unfiled(net, one, 'game', 1)  # the rest of its long file
    answer = filing_agents.set_many(net, two, 'game', '{"a": "x", "c": "player"}')
    assert 'Filed 1 function;' in answer and 'another helper is filing them: a' in answer
    # what it left out comes back only once nothing else is left, and says so
    assert 'shown before and left out' in filing_agents.list_unfiled(net, one, 'game')
    later = filing_agents.time.time() + filing_agents.RESERVED_SECONDS + 1
    monkeypatch.setattr(filing_agents.time, 'time', lambda: later)
    assert '- a @' in filing_agents.list_unfiled(net, three, 'game')  # one that stopped keeps nothing


def test_a_function_left_out_doesnt_come_before_new_ones(tmp_path):
    """The first unfiled functions by address came in every batch: enough left out and a helper saw nothing else."""
    from decompnet.app import filing_agents
    net, pid = _files(tmp_path, [('a', 21)], [('b', 21)])
    agent, _ = net.local_agent('filer')
    assert '- a @' in filing_agents.list_unfiled(net, agent, 'game', 1)
    second = filing_agents.list_unfiled(net, agent, 'game', 1)
    assert '- b @' in second and '- a @' not in second


def _refiler(net, name, folder):
    from types import SimpleNamespace

    from decompnet.app import filing_agents
    agent, _ = net.local_agent(name)
    options = filing_agents.configure(net, 'game', {'task': 'filing', 'refile_folder': folder}, 1)
    filing_agents.bind(net, SimpleNamespace(options=options, slug='game'), agent)
    return agent


def test_a_refile_goes_through_one_folder_and_nothing_else(tmp_path):
    from decompnet.app import filing_agents
    net, pid = _files(tmp_path, [('initStage', 60), ('noopObj', 2), ('drawObj', 41)], [('moveObj', 40), ('spin', 41)], [('play', 21)])
    for name, folder in {'initStage': 'object', 'noopObj': 'object', 'drawObj': 'hud', 'moveObj': 'object/physics',
                         'spin': 'object', 'play': 'objects'}.items():
        set_folder(net, 'game', name, folder)
    before = _folders(net)
    with pytest.raises(ValueError):
        filing_agents.configure(net, 'game', {'task': 'filing', 'refile_folder': 'nowhere'}, 1)
    agent = _refiler(net, 'refiler', 'src/object/')
    assert _folders(net) == before and filing_agents.left(net, 'game', 'object') == 4  # its subfolder's too, not objects/
    listing = filing_agents.list_unfiled(net, agent, 'game')
    assert '4 functions of src/object/ still to go through; here are 4' in listing
    assert 'The rest is in: hud (1).' in listing and 'Also in it: drawObj [hud]' in listing
    assert '- moveObj @ 0x800011a0 [in object/physics]' in listing and '- play' not in listing
    assert _folders(net) == before  # noopObj doesn't follow drawObj while initStage is undecided
    answer = filing_agents.set_many(net, agent, 'game', '{"initStage": "stage", "spin": "object", "drawObj": "x", "play": "x"}')
    assert 'Filed 2 functions, and 1 tiny one with the rest of their files; 1 of src/object/ still to go through.' in answer
    assert 'not among the functions being refiled: drawObj, play' in answer
    assert _folders(net) == before | {'initStage': 'stage', 'noopObj': 'hud'}  # the nearest of a tie
    assert 'name the folder they are in' in filing_agents.list_unfiled(net, agent, 'game')
    # stopped here: another helper goes on with what's left; a function moved by hand meanwhile is done with
    set_folder(net, 'game', 'moveObj', 'physics')
    assert filing_agents.left(net, 'game', 'object') == 0
    assert 'was gone through' in filing_agents.list_unfiled(net, agent, 'game')


def test_a_stopped_refile_goes_on_and_a_finished_one_starts_over(tmp_path):
    from decompnet.app import filing_agents, tools
    net, pid = _files(tmp_path, [('a', 20), ('b', 21)])
    for name in 'ab':
        set_folder(net, 'game', name, 'object')
    agent = _refiler(net, 'one', 'object')
    # the single tool counts too, under the same rules
    tools.HANDLERS['set_source_folder'](net, agent, 'game', 'a', 'object')
    assert filing_agents.left(net, 'game', 'object') == 1
    _refiler(net, 'two', 'object')
    assert filing_agents.left(net, 'game', 'object') == 1
    filing_agents.set_many(net, agent, 'game', '{"b": "object"}')
    assert filing_agents.left(net, 'game', 'object') == 0
    _refiler(net, 'three', 'object')
    assert filing_agents.left(net, 'game', 'object') == 2


def test_the_refile_prompt_names_the_folder(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from decompnet.app import agent_startup, filing_agents
    monkeypatch.setattr(agent_startup, 'project_facts', lambda net, slug: {'title': 'Game'})
    net, pid = _files(tmp_path, [('a', 21)])
    text = lambda **options: filing_agents.prompt(net, SimpleNamespace(slug='game', options=options))  # noqa: E731
    assert 'sorted again' not in text() and 'wants the folder src/object/ sorted again' in text(refile_folder='object')


def test_guessed_files_keep_overlays_apart_and_local_headers_together(tmp_path):
    from decompnet.app import source_files
    net, pid = _files(tmp_path, [('a', 20), ('b', 20), ('c', 21)])
    with net.project_store(pid).tx() as db:
        db.execute("UPDATE functions SET unit='local_source_9' WHERE name='b'")
        db.execute("INSERT INTO functions(project_id,name,size,n_insns,status,unit,vram) VALUES(?,'overlay',80,20,'matched','other',?)", (pid, 0x80001050))
    assert sorted([f['name'] for f in file] for file in source_files.files(net, pid)) == [['a', 'b', 'c'], ['overlay']]


def test_a_polished_function_is_filed_with_its_source_file(tmp_path):
    from decompnet.app.source_files import file_polished
    net, pid = _files(tmp_path, [('a', 20), ('b', 20), ('c', 20), ('d', 20), ('tiny', 2), ('own', 20), ('e', 21)], [('alone', 21)])
    fid = lambda name: net._function(name, 'game')['id']  # noqa: E731
    set_folder(net, 'game', 'a', 'stage')
    set_folder(net, 'game', 'own', 'hud')
    assert 'none yet. Call set_source_folder' in file_polished(net, pid, fid('d'))  # two folders, one each: it asks
    for name in 'bc':
        set_folder(net, 'game', name, 'stage')
    assert 'src/stage/, with the rest of its source file' in file_polished(net, pid, fid('d'))
    file_polished(net, pid, fid('tiny'))
    assert file_polished(net, pid, fid('own')) == 'Source folder: src/hud/.'  # what someone chose stays
    assert 'none yet' in file_polished(net, pid, fid('alone'))
    assert _folders(net) == {**dict.fromkeys(['a', 'b', 'c', 'd', 'tiny'], 'stage'), 'own': 'hud', 'e': None, 'alone': None}


def test_a_polish_files_the_function_where_the_helper_says(tmp_path):
    from decompnet.app.source_folders import polished_into
    net, pid = _files(tmp_path, [('f', 21)])
    kept = lambda: '✅ f is readable now\nSource folder: none yet. Call set_source_folder'  # noqa: E731
    assert polished_into(net, 'game', 'f', 'stage', lambda: '❌ It no longer matches') == '❌ It no longer matches'
    assert _folders(net) == {'f': None}
    assert polished_into(net, 'game', 'f', 'stage/boss', kept) == '✅ f is readable now\nSource folder: src/stage/boss/.'
    assert _folders(net) == {'f': 'stage/boss'}
    with pytest.raises(NetworkError):  # refused before the polish is compiled
        polished_into(net, 'game', 'f', '../out', lambda: pytest.fail('polished'))


def test_a_crowded_folder_asks_for_subfolders(tmp_path, monkeypatch):
    from decompnet.app import source_folders
    monkeypatch.setattr(source_folders, 'CROWDED', 1)
    net, pid = _files(tmp_path, [('f', 20), ('g', 21)])
    for name in 'fg':
        set_folder(net, 'game', name, 'object')
    assert 'Too many are straight in object/' in source_folders.listing(net.project_store(pid), pid)


def test_the_function_list_carries_a_filed_functions_folder(tmp_path):
    net, pid = _game(tmp_path, [('f', 20, 'matched'), ('g', 20, 'matched')])
    set_folder(net, 'game', 'f', 'audio/sfx')
    for quick in (False, True):
        rows = {r['name']: r for r in net.function_map('game', quick=quick)}
        assert rows['f']['folder'] == 'audio/sfx' and rows['g']['folder'] is None


def test_a_filing_helpers_card_counts_the_functions_it_filed(tmp_path):
    from types import SimpleNamespace

    from decompnet.app import agent_metrics, filing_agents
    net, pid = _game(tmp_path, [('f', 20, 'matched'), ('g', 20, 'matched')])
    agent, _ = net.local_agent('filer')
    with net.project_store(pid).tx() as db:
        db.execute("UPDATE functions SET readable=1")
    filing_agents.set_many(net, agent, 'game', '{"f": "audio", "g": "player"}')
    row = agent_metrics.results(net, 'game', [SimpleNamespace(agent_name=agent.name, options={})])[agent.name]
    assert row['polished'] == 2 and row['last_polish'] is not None and row['matched'] == 0


def test_the_function_list_keeps_the_folder_when_the_first_function_is_not_filed(tmp_path):
    """The map's columns are its first row's keys (view_snapshots): an unfiled first function hid every folder."""
    net, pid = _game(tmp_path, [('f', 20, 'matched'), ('g', 20, 'matched')])
    set_folder(net, 'game', 'g', 'audio')
    rows = net.function_map('game')
    assert all('folder' in row for row in rows)
    assert [row['folder'] for row in rows] == [None, 'audio']


def test_the_folder_map_colours_functions_by_their_top_folder():
    import shutil
    import subprocess
    from pathlib import Path
    if not (node := shutil.which('node')):
        pytest.skip('node unavailable')
    done = subprocess.run([node, str(Path(__file__).with_name('gui_folder_map.js'))], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    static = Path(__file__).parents[1] / 'src/decompnet/app/static'
    css = (static / 'app.css').read_text()
    assert all(f'--folder-{i}: oklch(' in css for i in range(24))
    assert '/assets/js/map-folders.js' in (static / 'index.html').read_text()


def test_filing_a_function_marks_its_map_row_changed(tmp_path):
    """The map only asks again for rows whose marker moved: a filed function kept its old folder there. A database from
    before gets the new trigger when it opens."""
    from decompnet.map_changes import install
    net, pid = _game(tmp_path, [('f', 20, 'matched')])
    store = net.project_store(pid)
    before = net.map_signature('game')
    set_folder(net, 'game', 'f', 'audio')
    assert net.map_signature('game') != before
    sql = "SELECT sql FROM sqlite_master WHERE name='map_change_functions_UPDATE'"
    old = store.conn.execute(sql).fetchone()[0].replace(',source_folder', '').replace(' OR OLD.source_folder IS NOT NEW.source_folder', '')
    assert 'source_folder' not in old
    store.conn.execute('DROP TRIGGER map_change_functions_UPDATE')
    store.conn.execute(old)
    install(store.conn)
    before = net.map_signature('game')
    set_folder(net, 'game', 'f', 'gfx')
    assert net.map_signature('game') != before
