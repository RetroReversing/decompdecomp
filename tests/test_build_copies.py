"""A full repository's progress save keeps no copy of a match its build already holds (app/build_copies.py)."""
import json
import shutil

from decompnet.app import build_copies, repository_progress, saves
from decompnet.app.engine import RomNetwork
from decompnet.app.progress import _adopt_build_copies, _read

MATCH = 'void f(void) { return; }\n'


def full_repository(tmp_path):
    net = RomNetwork(tmp_path/'app.db', tmp_path)
    cfg = {'kind': 'rom', 'platform': 'n64', 'rom': {'sha1': 'homemade'}}
    with net.store.tx() as db:
        pid = db.execute('INSERT INTO projects(slug,name,root,config) VALUES(?,?,?,?)',
                         ('game', 'Homemade game', str(tmp_path/'game'), json.dumps(cfg))).lastrowid
        db.execute("INSERT INTO context_versions(project_id,version,header,created_at,unit) "
                   "VALUES(?,1,'typedef int s32;',0,'')", (pid,))
        db.execute("INSERT INTO functions(project_id,name,vram,size,n_insns,status,unit,best_source,best_score) "
                   "VALUES(?,'f',4096,4,1,'open','','void f(void) {}',10)", (pid,))
        db.execute("INSERT INTO functions(project_id,name,vram,size,n_insns,status,unit,best_source,best_score) "
                   "VALUES(?,'g',4100,4,1,'open','','void g(void) {}',10)", (pid,))
    root = tmp_path/'repo'
    (root/'src'/'main').mkdir(parents=True)
    (root/'build.py').write_text('')
    (root/'build.json').write_text(json.dumps({'functions': [{'name': 'f', 'seg': 'main'},
                                                             {'name': 'g', 'seg': 'main'}]}))
    net.progress.sync('game', force=True)
    shutil.copytree(saves.default_folder(net, 'game'), root/'progress')
    net._update_cfg('game', lambda cfg: cfg.update(progress_folder=str(root/'progress')))
    with net.store.tx() as db:
        db.execute("UPDATE functions SET status='matched',matched_source=?,best_score=0 WHERE name IN ('f','g')",
                   (MATCH,))
    return net, root


def test_a_match_the_build_holds_has_no_copy_in_progress(tmp_path):
    net, root = full_repository(tmp_path)
    # the sync's own wrapping of the build file is not a difference
    (root/'src/main/f.c').write_text('#include "decompdecomp_sync_0a1b.h"\n#line 1 "func.c"\n' + MATCH)
    net.progress.sync('game', force=True)
    folder = root/'progress'
    manifest = json.loads((folder/saves.MANIFEST).read_text())
    assert manifest['functions']['f']['build'] == 'src/main/f.c'
    assert not (folder/'src'/saves._source_file('f')).exists()
    # g isn't in the build yet: its only copy stays in the save
    assert 'build' not in manifest['functions']['g'] and (folder/'src'/saves._source_file('g')).exists()
    assert 'src/' + saves._source_file('f') not in repository_progress.owned(manifest)
    # restoring reads the match from the build
    text = saves._saved_source(folder, None, 'src/' + saves._source_file('f'), manifest['functions']['f'])
    assert text.strip() == MATCH.strip()


def test_an_edited_build_file_brings_the_copy_back(tmp_path):
    net, root = full_repository(tmp_path)
    (root/'src/main/f.c').write_text(MATCH)
    net.progress.sync('game', force=True)
    (root/'src/main/f.c').write_text('void f(void) { /* someone else */ }\n')
    # (the build is outside the save: its next save, after any change in the project, notices)
    with net.store.tx() as db:
        db.execute("UPDATE functions SET readable=1 WHERE name='f'")
    net.progress.sync('game', force=True)
    manifest = json.loads((root/'progress'/saves.MANIFEST).read_text())
    assert 'build' not in manifest['functions']['f']
    assert (root/'progress/src'/saves._source_file('f')).read_text().strip() == MATCH.strip()


def _copies_from_before_build_copies(net, root, texts):
    """The save as one from before build copies holds it (or a pull or restore brings back): each match's copy."""
    folder = root/'progress'
    manifest = json.loads((folder/saves.MANIFEST).read_text())
    (folder/'src').mkdir(exist_ok=True)
    for name, info in manifest['functions'].items():
        info.pop('build', None)
        (folder/'src'/saves._source_file(name)).write_text(texts[name])
    (folder/saves.MANIFEST).write_text(saves.manifest_text(manifest))
    return folder


def _planned(caplog):
    found = [r.getMessage() for r in caplog.records if 'Saved verification planned' in r.getMessage()]
    caplog.clear()
    return found


def test_copies_the_build_holds_are_dropped_not_rechecked_every_sync(tmp_path, caplog):
    # A save holding a copy of every match the build holds planned each copy for verification on every full check
    # (2,056 functions of one game, under the project lock for over ten minutes per progress commit) and kept them.
    import logging
    caplog.set_level(logging.INFO, logger='decompdecomp')
    net, root = full_repository(tmp_path)
    (root/'src/main/f.c').write_text(MATCH)
    (root/'src/main/g.c').write_text(MATCH)
    net.progress.sync('game', force=True)
    folder = _copies_from_before_build_copies(net, root, {'f': MATCH, 'g': MATCH})
    caplog.clear()
    try:
        net.progress.sync('game', force=True)
    except KeyError:
        pass  # (this homemade game has no compiler to judge with; what was planned is the point)
    assert not any('matched-source' in line for line in _planned(caplog))
    manifest = json.loads((folder/saves.MANIFEST).read_text())
    assert {name: info.get('build') for name, info in manifest['functions'].items()} == {
        'f': 'src/main/f.c', 'g': 'src/main/g.c'}
    assert not list((folder/'src').glob('*.c'))
    (folder/'README.md').write_text('another change to the folder\n')
    net.progress.sync('game', force=True)
    assert not any('matched-source' in line for line in _planned(caplog))


def test_a_copy_that_differs_from_the_build_is_kept(tmp_path):
    net, root = full_repository(tmp_path)
    (root/'src/main/f.c').write_text(MATCH)
    (root/'src/main/g.c').write_text(MATCH)
    net.progress.sync('game', force=True)
    edited = 'void g(void) { /* a contributor */ }\n'
    folder = _copies_from_before_build_copies(net, root, {'f': MATCH, 'g': edited})
    manifest = json.loads((folder/saves.MANIFEST).read_text())
    disk, pending, removed = _read(folder), {}, {}
    local = json.loads(saves.manifest_text({**manifest, 'functions': {
        'f': {**manifest['functions']['f'], 'build': 'src/main/f.c'},
        'g': {**manifest['functions']['g'], 'build': 'src/main/g.c'}}}))
    assert _adopt_build_copies(folder, local, disk, pending, removed) == 1
    assert set(removed) == {'src/' + saves._source_file('f')}
    written = json.loads(pending[saves.MANIFEST])['functions']
    assert written['f']['build'] == 'src/main/f.c' and 'build' not in written['g']


def test_a_save_of_its_own_keeps_every_match(tmp_path):
    assert build_copies.root_of(tmp_path/'save') is None
    assert build_copies.read(tmp_path, '../etc/passwd') is None


def test_a_commit_lists_lost_build_copies_again_instead_of_writing_their_c_back(tmp_path):
    # A save whose manifest had lost its matches' `build` looked like 2,000 missing files to every progress commit: it
    # wrote them all back under the project's lock, and the next save removed them again as build copies.
    net, root = full_repository(tmp_path)
    (root/'src/main/f.c').write_text(MATCH)
    (root/'src/main/g.c').write_text(MATCH)
    net.progress.sync('game', force=True)
    folder = root/'progress'
    manifest = json.loads((folder/saves.MANIFEST).read_text())
    for info in manifest['functions'].values():
        info.pop('build', None)  # (the marks are lost; the build still holds the same C)
    (folder/saves.MANIFEST).write_text(saves.manifest_text(manifest))
    missing = {'src/' + saves._source_file(name) for name in ('f', 'g')}
    assert missing <= repository_progress.owned(manifest)
    lines = []
    assert repository_progress.recover_missing_sources(net, 'game', folder, manifest, missing, lines.append)
    assert not list((folder/'src').glob('*.c'))  # nothing written back
    marked = json.loads((folder/saves.MANIFEST).read_text())
    assert {name: info.get('build') for name, info in marked['functions'].items()} == {
        'f': 'src/main/f.c', 'g': 'src/main/g.c'}
    assert not missing & repository_progress.owned(marked)
    assert any('build copies again' in line for line in lines)
    net.progress.sync('game', force=True)  # the next save keeps them as they are
    assert not list((folder/'src').glob('*.c'))
    assert all('build' in info for info in json.loads((folder/saves.MANIFEST).read_text())['functions'].values())


def test_a_first_exports_file_is_the_match_it_was_written_from(tmp_path):
    """A new repository's files have the export's header, not the sync's: taken for another C, every match of a game's
    first commit was in src/ and again in progress/src/."""
    from decompnet.rom.export import exported_source
    source = '#include "context.h"\ntypedef int T;\n\nvoid f(void) { return; }'
    guards = '#ifndef DECOMP_ONE\n#define DECOMP_ONE\n#define one() 1\n#endif\n#ifndef DECOMP_TWO\n#define DECOMP_TWO\n#endif\n'
    for prelude in ('', guards, '__asm__(".text\\n.align 3");\n'):
        for header in ('common.h', 'common_local_source_7.h'):
            text = exported_source(prelude, header, source)
            assert build_copies.same(build_copies.strip(text), source), (prelude, header)
    # a line someone added is a difference
    assert not build_copies.same(build_copies.strip('#define X 2\n' + exported_source('', 'common.h', source)), source)


def test_addresses_the_export_wrote_as_names_are_read_back_as_numbers(tmp_path):
    source = 'void f(void) { g(0x0800D234, *(int *)0x800d234u); }'
    named = {'declared': 'extern u8 D_0800D234[];\n\n',
             'numbers': [['D_0800D234', '0x0800D234'], ['D_0800D234', '0x800d234u']]}
    text = ('#include "common.h"\n\nextern u8 D_0800D234[];\n\n'
            'void f(void) { g(((u32)D_0800D234), *(int *)((u32)D_0800D234)); }\n')
    (tmp_path/'src').mkdir()
    (tmp_path/'src/f.c').write_text(text)
    (tmp_path/'build.json').write_text(json.dumps({'functions': [{'name': 'f', 'c': 'src/f.c', 'named': named}]}))
    assert build_copies.same(build_copies.read(tmp_path, 'src/f.c'), source)
    (tmp_path/'src/f.c').write_text(text.replace('((u32)D_0800D234)', '0', 1))  # edited since: no longer the match
    assert not build_copies.same(build_copies.read(tmp_path, 'src/f.c'), source)


def test_a_new_repositorys_first_save_has_no_copy_of_what_its_build_holds(tmp_path):
    net, root = full_repository(tmp_path)
    stage = tmp_path/'stage'
    (stage/'src/main').mkdir(parents=True)
    for name in ('build.py', 'build.json'):
        shutil.copyfile(root/name, stage/name)
    (stage/'src/main/f.c').write_text('#include "common.h"\n\n' + MATCH)
    files, _ = saves._render(net, 'game', stage/'progress', chosen=True)
    assert 'src/f.c' not in files and 'src/g.c' in files
    assert json.loads(files[saves.MANIFEST])['functions']['f']['build'] == 'src/main/f.c'


def test_copies_go_once_the_build_has_the_match_though_nothing_else_changed(tmp_path):
    net, root = full_repository(tmp_path)
    net.progress.sync('game', force=True)
    assert (root/'progress/src/f.c').is_file() and (root/'progress/src/g.c').is_file()
    assert build_copies.drop(net, 'game') == 0
    (root/'src/main/f.c').write_text('#include "common.h"\n\n' + MATCH)  # (a sync put it there)
    assert build_copies.drop(net, 'game') == 1
    net.progress.sync('game', force=True)
    assert not (root/'progress/src/f.c').exists() and (root/'progress/src/g.c').is_file()
    # ... and the copy comes back when the build no longer holds it, on a change to another function
    (root/'src/main/f.c').unlink()
    with net.store.tx() as db:
        db.execute("UPDATE functions SET readable=1 WHERE name='g'")
    net.progress.sync('game', force=True)
    assert (root/'progress/src/f.c').read_text().strip() == MATCH.strip()
