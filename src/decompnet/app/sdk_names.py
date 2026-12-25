"""Name SDK functions through normal, regression-checked renames, independently of C matching."""
import json
import logging
import re
import time

from ..network import NetworkError
from ..read_cache import patiently
from .function_names import BUILTIN_NAMES, chosen_by_user, generated, record, state
from .sdk_identity import identify, naming_prints

log = logging.getLogger('decompdecomp')


def name_functions(net, slug, job=None):
    """Reuse rejected ROM naming checks only while all their inputs are unchanged."""
    proj = net.project_row(slug)
    if net.cfg(proj).get('kind') == 'fork':
        return _name_functions(net, slug, job)  # Imported source files can change outside the database.
    version = (net.project_store(proj['id']).read_version('inputs', proj['id']), net.store.read_version('sdk_names'))
    cache = net.__dict__.setdefault('_sdk_name_checks', {})
    previous = cache.get(proj['id'])
    if previous and previous[0] == version and time.monotonic() - previous[1] < 60 and job is None:
        return 0
    result = _name_functions(net, slug, job)
    busy = net.project_store(proj['id']).one('SELECT 1 FROM claims c JOIN functions f ON f.id=c.function_id WHERE f.project_id=? LIMIT 1', proj['id'])
    if not busy and (job is None or not job.stop.is_set()):
        cache[proj['id']] = ((net.project_store(proj['id']).read_version('inputs',proj['id']),net.store.read_version('sdk_names')), time.monotonic())
    return result


def _name_functions(net, slug, job=None):
    renamed = _rename_functions(net, slug, job)
    # Library C detection finds is set aside after naming, never before: set aside first, a function kept its
    # func_ name and the port, which goes by names, never learned it was library code. discover_c returns at once
    # for imported builds, other processors and projects whose setting is off.
    from . import sdk_assembly, sdk_globals
    sdk_assembly.discover_c(net, net.project_row(slug), job.stop if job is not None else None)
    sdk_globals.apply_project(net, slug, allow_rename=True)
    from . import sdk_functions
    sdk_functions.apply_project(net, slug)  # after the renames: a function named after its SDK routine just now
    return renamed


def _rename_functions(net, slug, job=None):
    """Use a unique full-size identity from selected libraries; preserve deliberate names.

    Where the console's identities prove every byte (`Console.sdk_names_replace`), the SDK's name also replaces one an
    agent invented (an EEPROM library's StartEepromTimer was linkQueueWrite), and set-aside functions are renamed too.
    A name the user chose stays (`chosen_by_user`).

    ROM names are changed as a batch with matched-code checks. Imported builds use their normal
    file/config rename and rebuild validation, four at a time because each may rebuild the project.
    """
    proj = net.project_row(slug)
    if slug in net.links:
        return 0
    net.console(proj).scan_sdk(net, proj, job)
    from .sdk_builtin import ensure
    ensure(net)
    from .sdk_assembly import discover_known
    discover_known(net,proj)
    from .shared_reuse import machine
    processor, big = machine(net, proj)  # (the N64's built-in table is no evidence for another processor's game)
    fork = net.fork_slug(slug)
    # A ROM's set-aside library functions have their proof in verified_assembly alone. Without it here, a GBA game whose
    # library code was all set aside (no ARM signature is indexed) kept 111 proven SDK functions as sub_08021FC4.
    if (not net.store.one('SELECT 1 FROM sdk_signatures WHERE arch=? AND big_endian=? LIMIT 1', processor, big)
            and not net.project_store(proj['id']).one(
            "SELECT 1 FROM functions WHERE project_id=? AND (json_extract(meta,'$.sdk_identity') IS NOT NULL"
            + ("" if fork else " OR json_extract(meta,'$.verified_assembly.kind')='sdk'") + ") LIMIT 1", proj['id'])):
        return 0  # No evidence: do not synchronize imported projects or open their target objects.
    if not fork and not net.is_rom(proj):
        return 0
    from . import sdk_assembly
    sdk_assembly.discover(net,proj)
    # naming runs at startup and in jobs: wait out another task's build of the fingerprints (an error report)
    hints = patiently(lambda: identify(net, proj, {}, include_asm=True), what='the SDK identities')
    if not hints:
        return 0
    prints = patiently(lambda: naming_prints(net, proj), what='the twin fingerprints')
    rows = net.project_store(proj['id']).all('SELECT id,name,meta,size,status,vram FROM functions WHERE project_id=?', proj['id'])
    taken = {r['name'] for r in rows}
    replace = not fork and net.console(proj).sdk_names_replace
    if not fork:
        symbols = net.symbols(proj['id']).by_name
        taken |= set(symbols)
        if replace:  # the compiler's name for the game's own copy is already an alias of it (`Engine._add_support_names`)
            taken -= {name for r in rows for name in (hints.get(r['id']) or {}).get('names', [])
                      if name in symbols and symbols[name].address == r['vram']} - {r['name'] for r in rows}
    claimed = [r['function_id'] for r in net.project_store(proj['id']).all(
        'SELECT c.function_id FROM claims c JOIN functions f ON f.id=c.function_id WHERE f.project_id=?', proj['id'])]
    targets = []
    for row in rows:
        from .purpose_work import checkpoint
        checkpoint()
        from .maintenance import checkpoint
        checkpoint()
        if job is not None and job.stop.is_set():
            return 0
        hint = hints.get(row['id'])
        naming = state(row)
        p = prints.get(row['id'])
        names = hint['names'] if hint else []
        # Python's name rules stay here; a lone name that fails them leaves the function unnamed.
        bad = len(names) == 1 and (not re.fullmatch(r'[A-Za-z_]\w*', names[0]) or generated(names[0])
                                   or (fork and names[0] in BUILTIN_NAMES))
        named = naming['named'] or naming['renamed']
        if named and replace and hint and hint.get('exact') and names != [row['name']]:
            # (one that already gave up the SDK's name for this one isn't renamed back and forth)
            named = row['name'] not in net.console(proj).sdk_former_names and (
                (naming['naming'] or {}).get('previous_name') in names or chosen_by_user(net, proj, row))
        # a function told by its place may share its few bytes with others (`bx lr`)
        key = f"placed:{row['id']}" if hint and hint.get('placed') else p.key if p else None
        targets.append({'id': row['id'], 'key': key, 'names': names, 'skip': not hint or not p or named or bad})
    # Which functions take which name: decomp-mcp-gateway name-candidates (app/name_candidates.py).
    from .name_candidates import select
    by_id = {r['id']: r for r in rows}
    chosen = select({'targets': targets, 'taken': sorted(taken), 'claimed': claimed,
                     'unique_keys': [p.key for p in prints.values()] + [t['key'] for t in targets if str(t['key']).startswith('placed:')],
                     'limit': 4 if fork else len(targets) if replace else 128})
    candidates = [(by_id[c['id']], c['name'], hints[c['id']], prints[c['id']].key) for c in chosen]
    if not candidates:
        return 0
    # Display identities never rewrite C, prototypes or symbols. Keep them even
    # when a later guarded source rename is rejected.
    for row,name,hint,key in candidates:
        with net.project_store(proj['id']).tx() as db:
            fresh=db.execute('SELECT meta FROM functions WHERE id=?',(row['id'],)).fetchone()
            meta=json.loads(fresh['meta'] or '{}')
            display={'name':name,'fingerprint':key,'corpora':hint['corpora']}
            if meta.get('sdk_display')==display:continue
            meta['sdk_display']=display
            db.execute('UPDATE functions SET meta=? WHERE id=?',(json.dumps(meta),row['id']))
    from . import sdk_assembly
    for row,name,hint,key in candidates:
        if row['status']=='asm' and not fork:
            fn=net._function(row['name'],slug)
            sdk_assembly.verify(net,proj,fn,hint)
    # Assembly keeps its source symbol. Display identity and verification suffice;
    # rewriting caller prototypes is a separate explicit user action.
    candidates=[item for item in candidates if item[0]['status']!='asm' or replace and item[2].get('exact')]
    if not candidates:return 0
    agent, _ = net.local_agent('autopilot')
    message = 'Names inferred from library signatures'
    if not fork:
        done = _rename_batch(net, agent, slug, [(r['name'], name) for r, name, _, _ in candidates], message, job, apart=replace)
        candidates = [c for c in candidates if (c[0]['name'], c[1]) in done]
    renamed = 0
    for row, name, hint, key in candidates:
        from .maintenance import checkpoint
        checkpoint()
        if fork:
            if job is not None and job.stop.is_set():
                break
            try:
                result = net.rename_symbol(agent, slug, row['name'], name, message)
            except (NetworkError, OSError, ValueError):
                continue
            if not result.startswith('✅'):
                continue
        evidence = (f"{hint['evidence'].split(';')[0]}. {row['size']} bytes. Library: {'; '.join(hint['corpora'])}. "
                    'Named after the library; not a verified C match.' if hint.get('exact') else
                    hint.get('evidence', '') + '. ' + f"Exact relocation-normalized {row['size']}-byte function fingerprint {key}; "
                    'one name across selected SDK signatures, unique target fingerprint. Libraries: '
                    + '; '.join(hint['corpora']) + '. Name inferred from library code; not a verified C match.')
        with net.project_store(proj['id']).tx() as db:
            record(db, row['id'], row['name'], name, method='sdk_signature', source_corpora=hint['corpora'],
                   source_name=name, fingerprint=key, evidence=evidence, binary_evidence=hint.get('binary_evidence', []))
        current = net.project_store(proj['id']).one('SELECT name FROM functions WHERE id=?', row['id'])
        net.add_note(agent, slug, evidence, current['name'])
        renamed += 1
    return renamed


def _rename_batch(net, agent, slug, pairs, message, job=None, *, apart=False):
    """The (old, new) pairs renamed: all of them, checked together. `apart`: when they are refused together, each half
    alone, so one name whose callers stop matching doesn't cost the others theirs."""
    if not pairs or job is not None and job.stop.is_set():
        return set()
    try:
        result = net.rename_symbols(agent, slug, pairs, message)
    except (NetworkError, OSError, ValueError) as e:
        result = str(e)
    if result.startswith('✅'):
        return set(pairs)
    log.info('SDK names for %s rejected: %s', slug, result[:1500])
    if not apart or len(pairs) == 1:
        return set()
    half = len(pairs) // 2
    return (_rename_batch(net, agent, slug, pairs[:half], message, job, apart=True)
            | _rename_batch(net, agent, slug, pairs[half:], message, job, apart=True))


def name_projects(net):
    """Backfill existing projects at app start or after indexing a local SDK; never launch model agents."""
    if not net.store.one('SELECT 1 FROM sdk_signatures LIMIT 1'):
        return
    activity = getattr(net, 'project_activity', None)
    for row in net.store.all('SELECT slug FROM projects'):
        if activity is not None and not activity.active(row['slug']):
            continue  # Indexing a folder must not scan or synchronize idle saved projects.
        try:
            name_functions(net, row['slug'])
        except Exception:  # one unavailable checkout must not prevent other projects being named
            log.exception('SDK naming failed for %s', row['slug'])
