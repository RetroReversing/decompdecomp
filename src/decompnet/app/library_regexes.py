"""Safe forms of the Python repair package's regular expressions that could freeze the whole app.

Each of these repeats something inside a repeat with more than one way to split the same text, so a failed match tries
every split: `(?:\\(*\\s*\\**\\s*)*` over 16 spaces took 6 s, and 80 times longer for every 4 more. Python's `re` has no limit and
keeps the interpreter lock while it searches, so one such search stopped every thread of the app, its server included: it
answered nothing for 17 minutes and ignored SIGTERM until it was killed. The Rust library gives up after a step budget
(pyre.rs, STEP_BUDGET); the Python package gets no new releases, so its functions are corrected here, on import. Each safe
form accepts exactly the same text, with one way to read it (tests/test_library_regexes.py compares them)."""
import re

from decomprepair import (
    argument_above_store,
    flag_counter_split,
    float_sum_store_fence,
    loop_global_bound_member_store,
    matched_prototype_repairs,
    zero_argument_repairs,
)
from decomprepair.integer_repair_support import IDENT

# module: {its pattern: the safe form}, for patterns its functions write inline
INLINE = {
    flag_counter_split: {rf'(?m)^\s*(?:{flag_counter_split.IDENT}\s*)+\*\s*$':
                         rf'(?m)^\s*{flag_counter_split.IDENT}(?:\s+{flag_counter_split.IDENT})*\s*\*\s*$'},
    loop_global_bound_member_store: {r'\(\s*(?:\w+\s*)+\**\s*\)': r'\(\s*\w+(?:\s+\w+)*\s*\**\s*\)'},
}
# (module, constant, the part that splits many ways, its safe form)
COMPILED = (
    (argument_above_store, '_DECLARATION', r'(?:\s+|\s*\*+\s*)+', r'[\s*]+'),
    (float_sum_store_fence, '_CALL', r'(?:\w+\s*)+', r'\w+(?:\s+\w+)*\s*'),
)


def shadowed(part, variable, context, ignore=None):
    """`zero_argument_repairs.shadowed`: whether the body declares `variable` again."""
    body = part.body
    if ignore:
        lo, hi = ignore[0]-part.opening-1, ignore[1]-part.opening-1
        body = body[:lo]+' '*(hi-lo)+body[hi:]
    aliases = re.findall(r'\btypedef\s+[^;{}]+\b('+IDENT+r')\s*;', context)
    aliases += re.findall(r'}\s*('+IDENT+r')\s*;', context)
    types = matched_prototype_repairs.TYPE+'|float|double|void'
    if aliases:
        types += '|'+'|'.join(re.escape(a) for a in set(aliases))
    if re.search(r'}\s*\**\s*'+re.escape(variable)+r'\b', body):
        return True
    return bool(re.search(r'\b(?:(?:const|volatile|static|register)\s+)*(?:'+types
                          +r'|(?:struct|union)\s+'+IDENT+r')\s[\s(*]*'
                          +re.escape(variable)+r'\s*(?=[;=,\[)])', body))


class _Re:
    """`re` for one library module: its unsafe inline patterns answered by their safe forms."""

    def __init__(self, safe):
        self._safe = safe

    def __getattr__(self, name):
        return getattr(re, name)

    def match(self, pattern, *args, **kwargs):
        return re.match(self._safe.get(pattern, pattern), *args, **kwargs)

    def sub(self, pattern, *args, **kwargs):
        return re.sub(self._safe.get(pattern, pattern), *args, **kwargs)


def install():
    zero_argument_repairs.shadowed = shadowed
    for module, constant, unsafe, safe in COMPILED:
        found = getattr(module, constant)
        setattr(module, constant, re.compile(found.pattern.replace(unsafe, safe, 1), found.flags))
    for module, patterns in INLINE.items():
        module.re = _Re(patterns)


install()
