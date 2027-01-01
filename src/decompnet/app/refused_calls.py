"""Exact C that the library's call-argument guard would throw away.

decomp-repair refuses any child that passes a call less than the target may pass it (`call_slots`, its #8713 and #8728):
one instruction closer and calling its callee wrongly, such a child was saved as a function's best. The listing cannot
always show that a register is no argument, so a few refused children are the function's exact C (eight functions in two
measured samples). A byte-identical result is right by definition, so Autopilot, when nothing else matched, asks the
library for what it refused of the saved best, and `prove_chain`, before its first step, for what it refused of the
revision. Both judge it for exactness only: what is not exact is dropped, never saved as a best or a near match, recorded
as repair evidence or searched from.

Nothing else receives these children: the library answers them only under `NAME`, which no repair pass runs. A library
older than that answers that it knows no such repair, and then this step does nothing.
"""
from __future__ import annotations

import hashlib
import logging

from ..network import NetworkError
from ..repair_feedback import trial as repair_trial

NAME = 'call_slots.refused'
MOST = 6            # compiles of one saved source
# A dropped argument is an instruction or two: the sources whose refused child was exact scored 135 to 425, and a draft
# thousands away is not one call from matching. So it is not asked about, which keeps this at a few compiles in a hundred
# open drafts.
NEAR = 1000
FAMILY = 'refused_call_argument'
_log = logging.getLogger('decompdecomp')


def children(net, proj, fn, header: str, source: str | None = None) -> list[str]:
    """The refused children of `source` (default: `fn`'s saved best), the modules' before the rules', or [] without a
    library that has them."""
    from ..repairs import _registry
    from . import library_registry, repair_asm
    try:
        if source is None:
            source, asm = fn['best_source'], net._asm_text(fn, proj)
        else:  # (the listing under the names this source calls)
            asm = repair_asm.current(net, proj, fn, source)
        context = library_registry.draft_context(source, fn['name'], header, proj['arch'], asm, _flags(net, proj, fn))
        found = _registry.run_json(NAME, context)
    except Exception:  # noqa: BLE001 - an older library, or none built: there is nothing to ask it for
        _log.debug('no refused call children for %s', fn['name'], exc_info=True)
        return []
    return [child for _, child in found if child != source][:MOST]


def _flags(net, proj, fn):
    from ..project import compiler_for
    return compiler_for(net.cfg(proj), fn['vram'], fn).get('flags') or ()


def run(net, agent, proj, fn) -> bool:
    """Whether a refused child of `fn`'s saved best is exact (it is then saved as the match). Asked once per source and
    library; a function the user stops Autopilot on is asked again."""
    if (proj['arch'] != 'mips' or fn is None or fn['status'] != 'open' or not fn['best_source']
            or fn['best_score'] is None or fn['best_score'] > NEAR):
        return False
    store = net.project_store(proj['id'])
    key = f"refused-calls:{fn['id']}"
    asked = hashlib.sha256(f"{_library()}\0{fn['best_source']}".encode()).hexdigest()
    if (row := store.one('SELECT value FROM settings WHERE key=?', key)) and row['value'] == asked:
        return False
    ctx = net._context(proj['id'], fn['unit'])
    stop = net.autopilots.get(proj['slug'], {}).get('stop')
    from .engine.judging import search_evaluation
    for child in children(net, proj, fn, ctx['header']):
        if stop and stop.is_set():
            return False
        try:
            with search_evaluation(), repair_trial({'kind': 'machine draft', 'family': FAMILY}):
                if net._try_quietly(agent, proj, fn, child, exact_only=True)['matched']:
                    return True
        except NetworkError:  # matched or claimed elsewhere, or a boundary to review
            return False
    with store.tx() as db:
        db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)', (key, asked))
    return False


def exact(net, proj, fn, source: str, score):
    """For a search that records nothing by judging (`prove_chain`): what `prove_chain.chain` returns for a refused
    child of `source` that `score([sources])` finds exact, or None. The others are dropped, never searched from."""
    if proj['arch'] != 'mips':
        return None
    from . import prove_chain
    source = prove_chain.current_name(source, fn['name'], fn['vram'], fn['asm'] or '', prove_chain._meta(fn))
    ctx = net._context(proj['id'], fn['unit'])
    found = children(net, proj, fn, ctx['header'] if ctx else '', source)
    for child, value in zip(found, score(found) if found else []):
        if value == 0:
            return child, 0, [(FAMILY, 0, len(found), len(found))], []
    return None


def _library() -> str:
    """Which library would answer: a newer one is asked again."""
    from . import native_library
    try:
        return native_library.repair_library_pin()['ref']
    except Exception:  # noqa: BLE001 - a run with no pin asks once per source
        return ''
