"""The target's assembly as a repair family should read it: callees and data under the names the C uses.

A function's stored assembly keeps the names it was split with (`jal func_8005BB50`); a symbol identified or renamed
later (`sprintf`) is what drafts and agents' C call. (What the split names functions is the console's to say:
`Console.split_functions`, `sub_0800ABCD` on GBA, where one listing in five calls a function renamed since.) Families
that pair the C's calls with the target's `jal`s then see no call of that name and propose nothing: an 84-instruction N64 function's missing `sprintf` argument was offered in a
run on the renamed text and never in prove_chain.

Drafts also read calls the console respells (`Console.draft_call_names`: on GBA a call to a bare luvdis label, and one
to a libgcc call-through-a-register thunk), so a source drafted that way calls a name the stored assembly doesn't have.
The two go opposite ways: a renamed symbol is taken up when the source spells its new name; a respelled call is taken
up unless the source still calls the stored name. Saved drafts from before still call `sub_X` for a thunk, and
`arm_call_veneer_indirect` finds those calls only under that name: naming the thunk for them took its children away on
five open functions of a GBA game.

Drafts read more code than the split listed, too (`Console.code_listing`: on GBA a switch's arms, `.byte` rows in the
stored listing). The families read the same (`listing`): given the stored rows, none that reads the assembly saw
what stands in an arm of a function whose draft has the whole switch."""
import re

_WORD = re.compile(r'\b[A-Za-z_]\w*')
_DATA = re.compile(r'D_[0-9A-F]{8}')
_RESPELLED = 'call '  # before a call's stored name in `renames`, when the console respells it: read by another rule
# data the split filed as another symbol plus an offset: `%lo(D_80022B20 + 0x204)` is what the C calls D_80022D24
_OFFSET = re.compile(r'%(hi|lo)\((?:func|D)_([0-9A-F]{8}) \+ (0x[0-9A-Fa-f]+|\d+)\)')
_CALL = re.compile(r'^(\s*bl\s+)(\w+)', re.M)
# the other way round: a split's own label inside a symbol (`%lo(D_80238618)`), which the C writes as that symbol plus
# an offset
_OPERAND = re.compile(r'%(hi|lo|gp_rel)\((D_[0-9A-F]{8})\)')
_LABEL = re.compile(r'(\w+)\+(0x[0-9A-F]+)')


def _address_name(match) -> str:
    return f'D_{int(match[2], 16) + int(match[3], 0):08X}'


def listing(net, proj, fn) -> str:
    """The function's stored assembly with the code its split left as bytes written out, as drafts read it. `fn`: its
    row, or any mapping with its `asm`; the bytes and address, when it has them, find more. Every lane that gives a
    listing to the repair library starts from this one; the stored text itself is never changed."""
    fn = dict(fn)
    asm = fn.get('asm') or ''
    known = getattr(net, 'console', None)
    if not asm or known is None:
        return asm
    return known(proj).code_listing(asm, lambda address: net.symbols(proj['id']).name_at(address), fn)


def renames(net, proj, asm: str) -> dict:
    """{name in `asm`: the name drafts read there now}: automatic names renamed since the split, and, as `call NAME`,
    the calls the console respells."""
    if not asm:
        return {}
    from .. import consoles
    found, texts = {}, [asm]
    known = getattr(net, 'console', None)
    console = known(proj) if known is not None else consoles.Console()
    if known is not None:
        respelled = console.draft_call_names(asm, lambda address: net.symbols(proj['id']).name_at(address))
        if respelled != asm:
            texts.append(respelled)  # (a call may be respelled as the split's name of a function renamed since)
            found = {_RESPELLED + old: new for old, new in _respelled_calls(asm, respelled)}
    rename = getattr(net, 'rename_tokens', None)
    if rename is not None:
        tokens = {word for text in texts for word in set(_WORD.findall(text)) if _automatic(console, word)}
        tokens |= {_address_name(m) for m in _OFFSET.finditer(asm)}
        found |= {token: now for token in tokens if (now := rename(proj, token)) != token}
    return found


def _respelled_calls(asm: str, respelled: str):
    """(stored name, new name) of each call `respelled` writes otherwise. It may hold more calls than `asm` (a switch's
    arms read as code, 100 of 15,782 GBA listings), so the two lists are aligned, not paired by position."""
    from difflib import SequenceMatcher
    old, new = ([call[1] for call in _CALL.findall(text)] for text in (asm, respelled))
    for tag, a, b, c, d in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == 'replace' and b - a == d - c:
            yield from zip(old[a:b], new[c:d])


def _automatic(console, word: str) -> bool:
    """Whether `word` is a name the split gave a function or data."""
    return bool(_DATA.fullmatch(word)) or console.split_address(word) is not None


def apply(asm: str, names: dict, source: str) -> str:
    """`asm` with each of `names` under the name `source` reads it by; unchanged otherwise."""
    if not asm:
        return ''
    from ..rom.split import masks_as_numbers, pool_loads_as_numbers
    asm = pool_loads_as_numbers(masks_as_numbers(asm))
    words = set(re.findall(r'\b[A-Za-z_]\w*', source or ''))
    # a source still written with the old name keeps it
    calls = {stored: now for token, now in names.items()
             if token.startswith(_RESPELLED) and (stored := token.removeprefix(_RESPELLED)) not in words}
    spelled = {token: now for token, now in names.items() if token not in words and now in words}
    if calls:  # first: one respelled as a function's old name is then read under its new one
        asm = _CALL.sub(lambda m: m[1] + calls.get(m[2], m[2]), asm)
    if spelled:
        asm = _WORD.sub(lambda m: spelled.get(m[0], m[0]), asm)
    inside = {token: f'{m[1]} + {m[2]}' for token, now in names.items()
              if token not in words and (m := _LABEL.fullmatch(now)) and m[1] in words
              and re.search(rf'\b{m[1]}\b(?!\s*\()', source)}  # read as data: not only a function it calls
    if inside:  # written as the split writes an offset, which rules' `%lo\(sym[ \t]*\+[ \t]*K\)` guards read
        asm = _OPERAND.sub(lambda m: f'%{m[1]}({inside.get(m[2], m[2])})', asm)

    def named(match):
        # only when the source declares or reads that address by name: a rule's `%lo\(name\)` guard then fires
        target = _address_name(match)
        spelled = next((word for word in (names.get(target), target) if word in words), None)
        return f'%{match[1]}({spelled})' if spelled else match[0]
    return _OFFSET.sub(named, asm)


def current(net, proj, fn, source: str) -> str:
    """The assembly of `fn` (as `listing` takes it) as a repair family reading `source` should see it."""
    asm = listing(net, proj, fn)
    return apply(asm, renames(net, proj, asm), source)


def canonical(net, proj, fn) -> str:
    """The target's current symbol names, even when a donor source does not yet spell them."""
    asm = listing(net, proj, fn)
    names = renames(net, proj, asm)
    return _WORD.sub(lambda match: names.get(match[0], match[0]), asm)
