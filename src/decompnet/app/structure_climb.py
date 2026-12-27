"""The shape of the C first: the repairs that write one exact shape, several in a step, before the ones that tune registers.

A machine draft is far from the source in several places at once, and each place has a rule written for it. A chain that takes
one child a step, the best of every family, reached 2495 from an N64 function's 7719 after 1,500 judged children and 2042 from
another's 8411: every step judged 700 children again, and children that only move registers were judged beside the ones that
undo what m2c wrote. Both drafts had every rule they needed. Three things get further for less:

- `stack`: a step's improving children that touch different text are taken together, each kept while it still helps.
- `climb`: the families of `families()` alone, a tenth of a step's children, until none improves; then a few detours: a
  child that scores worse, and what this climb makes of it (a goto draft restructured is 2077 -> 2112, and 33 three steps on).
- `plain_first`: a `volatile` on ordinary memory often scores better, for keeping two reads apart that the wrong C joined,
  and stops the rule that would have written the right C. Such a child waits until no other improves.

Pure search: the caller generates and judges, and bounds both."""
import re
from functools import lru_cache

from decomprepair import compose

SIGNATURE = 'structure-climb-v1:'  # of a saved run (deep_permuter.structure_pass)
SITES = 2  # children of a family judged in one step of `climb`: its first ones
STACKED = 16  # merges judged in one step
STEPS = 8
DETOURS = 6
DETOUR_STEPS = 3
WORSE, SLACK = 1.7, 300  # a detour starts from a child of at most `best * WORSE + SLACK`
PAIRS = 60  # merges of a literal with another family's child, at a stalled step
SHARE = .5  # of a capped search's variants, for its climb

# Rules that move registers, one site or one statement at a time: the search has them anyway, and here they would lead away
# from the shape before it is right.
LEVERS = re.compile(r'volatile|fence|weight|ladder|scope|widen|barrier|swap|order|stage|dead_debug|^mined_|line_(?:join|split)'
                    r'|_one$|static$')
# The analyses that rewrite a whole draft; they are modules, not rules.
SHAPES = frozenset(('typed_draft', 'typed_record_loops', 'record_view_merge', 'masked_counters_plain', 'scaffolded_loops_plain',
                    'm2c_spelling', 'goto_draft_restructured', 'float_argument_prototype',
                    'goto_loop_exits_while_break', 'range_assignment_switch', 'default_nest_ladder', 'local_web_split',
                    'constant_local_narrow', 'join_store_else_copy', 'call_into_arms',
                    'call_negative_byte_literal_unsigned', 'field_width', 'narrow_call_widen'))

LITERALS = ('float_literal_global', 'double_literal_global')

# a memory-mapped register, as a number or in a symbol's name: N64, PS1, PS2, GBA/DS, GameCube/Wii
_REGISTER = r'(?:0x|D_)(?:A[3-6]|BF|1F80|1[0-2]00|0?40[0-9]|CC0)[0-9A-Fa-f]{3,6}\b'
_VOLATILE = re.compile(r'\bvolatile\b(?![^;{}]{0,60}?' + _REGISTER + ')')


def added_volatile(parent, child):
    """Whether `child` has more `volatile` on ordinary memory than `parent`."""
    return child.count('volatile') > parent.count('volatile') and len(_VOLATILE.findall(child)) > len(_VOLATILE.findall(parent))


@lru_cache(maxsize=4)
def _rules(_key):
    from . import library_registry
    return frozenset(family for repair in library_registry.everything() if getattr(repair, 'rule', None)
                     for family in repair.families if not LEVERS.search(family))


def families():
    from . import library_registry
    return SHAPES | _rules(len(library_registry.library_rules()))


def stack(current, improving, score, limit=STACKED):
    """The best of `improving` ([(score, family, child)] of `current`) with every other that still helps on top of it:
    (score, families joined by `+`, source, merges judged)."""
    ranked = sorted(improving, key=lambda row: row[0])
    best, family, source = ranked[0]
    shape = families()  # on top of the best one, the C's shape before what moves registers: that may block it
    ranked[1:] = sorted(ranked[1:], key=lambda row: row[1] not in shape)
    tokens, held = compose.edits(current, source)
    names, judged, tried = [family], 0, {source}
    for _, family, child in ranked[1:]:
        if judged >= limit or best == 0:
            break
        if family in names:
            continue
        own = compose.edits(current, child)[1]
        merged = compose._apply(tokens, held + own)
        if merged is None or merged in tried:
            continue
        tried.add(merged)
        judged += 1
        result = score([merged])[0]
        if result is not None and result < best:
            best, source, held = result, merged, held + own
            names.append(family)
    return best, '+'.join(names), source, judged


class Climb:
    """One search's climbs. `pairs(source, families)` -> [(family, child)] (repair_follow.generator's), `score([sources])`,
    `allowed`: the families the caller named (None: all), `left`: how many children may be judged."""

    def __init__(self, pairs, score, check=lambda: None, left=float('inf'), allowed=None):
        self.pairs, self.score, self.check, self.left = pairs, score, check, left
        self.families = families() if allowed is None else families() & set(allowed)
        self.judged = 0
        self.worse = {}  # source -> its children that scored worse, for `detours`

    def _score(self, sources):
        self.check()
        self.judged += len(sources)
        self.left -= len(sources)
        return self.score(sources)

    def step(self, source, best):
        """The next (score, families, source), or None."""
        counts, options, seen = {}, [], {source}
        for family, child in self.pairs(source, self.families):
            if child in seen or added_volatile(source, child):
                continue
            seen.add(child)
            counts[family] = counts.get(family, 0) + 1
            if counts[family] <= SITES:
                options.append((counts[family], family, child))
        options.sort(key=lambda option: option[0])  # stable: every family's first child before any second one
        options = options[:int(max(0, min(self.left, len(options))))]
        if not options:
            return None
        scored = [(value, family, child) for value, (_, family, child)
                  in zip(self._score([child for *_, child in options]), options) if value is not None]
        self.worse[source] = [row for row in scored if row[0] > best]
        improving = [row for row in scored if row[0] < best]
        if not improving:
            return None
        return stack(source, improving, self._score, min(STACKED, max(0, self.left)))[:3]

    def climb(self, source, best, steps=STEPS):
        """(source, score, [(families, score)]) where no such repair improves any more."""
        taken = []
        while best and self.left > 0 and len(taken) < steps:
            found = self.step(source, best)
            if found is None:
                break
            best, family, source = found
            taken.append((family, best))
        return source, best, taken

    def detours(self, source, best):
        """What `climb` makes of the children of `source` that scored worse, nearest first: the first end below `best`, or None.
        The first, not the lowest: making one source's children takes seconds, and the climb goes on from there anyway."""
        tried = set()
        near = best * WORSE + SLACK
        for value, family, child in sorted(self.worse.get(source, ()), key=lambda row: row[0]):
            if len(tried) >= DETOURS or self.left <= 0 or value > near:
                break
            if family in tried:
                continue
            tried.add(family)
            end, reached, taken = self.climb(child, value, DETOUR_STEPS)
            if reached < best:
                return end, reached, [(family, value), *taken]
        return None

    def undone(self, source, best):
        """(source, score, path): every rule for m2c's own spelling that made `source` score worse, taken together, and the climb from
        there; None without one. They are the source's shape and pay off only with what the other families do next, so a
        search that ends above 0 may go on from here (from 610, two of them and the climb are 1685; one step of every
        family later, 20)."""
        rows = {}
        for value, family, child in self.worse.get(source, ()):
            if family.startswith('m2c_'):
                rows.setdefault(family, (value, child))
        tokens, held, merged, names = compose.TOKEN.findall(source), [], None, []
        for family, (_, child) in sorted(rows.items(), key=lambda row: row[1][0])[:DETOURS]:
            own = compose.edits(source, child)[1]
            text = compose._apply(tokens, held + own)
            if text is not None:
                merged, held = text, held + own
                names.append(family)
        if merged is None or self.left <= 0:
            return None
        value = self._score([merged])[0]
        if value is None:
            return None
        end, reached, taken = self.climb(merged, value, DETOUR_STEPS)
        return end, reached, [('+'.join(names), value), *taken]

    def run(self, source, best, detours=True):
        """`climb` and `detours` in turn until neither gets lower: (source, score, [(families, score)]). Out of time (`check`
        or `score` raises TimeoutError), it is what was reached."""
        path = []
        try:
            while True:
                while best and self.left > 0 and len(path) < STEPS and (found := self.step(source, best)):
                    best, family, source = found
                    path.append((family, best))
                found = self.detours(source, best) if detours and best and self.left > 0 else None
                if found is None:
                    break
                source, best, taken = found
                path += taken
        except TimeoutError:
            pass
        return source, best, path


def plain_first(source, options, first):
    """(`options`, a step's [(family, child)] whose first `first` are judged before one is taken, with the children that add a
    `volatile` after those; how many come before one)."""
    late = {child for _, child in options if added_volatile(source, child)}
    if not late:
        return options, first
    plain = [option for option in options if option[1] not in late]
    first -= sum(child in late for _, child in options[:first])
    return [*plain[:first], *(option for option in options if option[1] in late), *plain[first:]], first


def literal_pairs(source, options, limit=PAIRS):
    """A float global written as its literal, with the first child of every other family: [(families, merged source)]. The value
    is known, so the literal is right whatever it scores alone; what it moves is often put right by one more repair
    (`float_literal_global` 15, `float_select_arms_mirrored` 25, both 0 from 10)."""
    literals, others = [], {}
    for family, child in options:
        if family in LITERALS:
            literals.append((family, child))
        else:
            others.setdefault(family, child)
    out, seen = [], {source, *(child for _, child in options)}
    for literal, base in literals[:1]:
        for family, child in others.items():
            if len(out) >= limit:
                break
            merged = compose.merge(source, [base, child])
            if merged is not None and merged not in seen:
                seen.add(merged)
                out.append((f'{literal}+{family}', merged))
    return out
