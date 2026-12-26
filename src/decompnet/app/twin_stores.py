"""Where a function holds another's code, told by what the two store: a matched function the compiler inlined and scheduled into its caller.

twin_inlined.py finds an inlined function as a run of instructions. Five matrix products in a row, or a body spread through its caller's
loop, are no run any more; but each store is still there, of the same expression, once the function's parameters are read as whatever the
caller passed. So every store of the function is looked for among the target's under one value for each parameter. What the function loads
back the caller often still has in a register: then the value is the one last stored at that address.
"""
from __future__ import annotations

from collections import defaultdict

from ..arch.mips_flow import Flow, add
from . import twin_evidence, twin_inlined
from .twin_statements import places
from .twin_statements import signature as signed

SHORT = 12       # nodes of an expression that is compared whole: a longer one goes by a number, its operands too
DEEP = 4000      # nodes of an expression: a product of products is one
COVERED = .9     # of the function's stores the target has to have (the caller may overwrite the last ones)
WEIGHT = 12      # what the stores found have to compute, together: a function that clears a record is found in any other that does
COMPUTED = 3     # of them store something that is no number
SEEDS = 2        # of the function's stores tried as the first one found
WAYS = 400       # readings of one store followed
STEPS = 2000000  # of the search in one function, at most
EACH = 400000    # of them for one of the functions looked for (five products of 4x4 matrices in one caller take 270000)
COPIES = 8       # of one function in another
CONTAINED = .2   # of its runs of instructions the target has to have for a function to be looked for
DONORS = 24      # looked for in one function
KINDS = {'f32': 4, 'float': 4, 's32': 4, 'u32': 4, 'int': 4, 'long': 4, 's16': 2, 'u16': 2, 'short': 2, 's8': 1, 'u8': 1, 'char': 1, 'f64': 8, 'double': 8,
         'M2C_UNK': 4, 'M2C_UNK32': 4, 'M2C_UNK16': 2, 'M2C_UNK8': 1}


class Deep(Flow):
    """The flow with whole expressions, however long they get."""
    big = DEEP


class Side:
    """One function's stores and calls, each address as one value; `called`: {index of a call: what is called}."""

    def __init__(self, flow, called, resolve=lambda name: None, read=lambda at, size: None, longest=DEEP):
        self.flow, self.called, self.resolve, self.read, self.longest = flow, called, resolve, read, longest
        self.steps, self.held, self.named, self.numbered = self._steps(), {}, {}, []  # (`named`: {a long value: the number it goes by})
        self.stores = {i: (size, self.address(base, offset), self.plain(value)) for i, (size, base, offset, value) in sorted(flow.stores.items())}
        self.at, self.where, self.there = defaultdict(set), defaultdict(set), defaultdict(list)
        for i, ((size, _), address, value) in self.stores.items():
            self.there[address].append(i)
            self.at[address, size].add(_key(value))
            self.where[_key(value), size].add(address)

    def _steps(self):
        """{a pointer's merge: (the other pointer's, how far this one is from it)} of the pointers one loop steps by the same number."""
        flow, out, groups = self.flow, {}, defaultdict(list)
        for at, keys in flow.split.items():
            paths = list(flow.paths[at].values())
            for key in (k for k in keys if isinstance(k, int) and k < 32):
                here = ('phi', at, key)
                around = {p.get(key) for p in paths} - {here}
                stepped = {v for v in around if v and v[0] == 'op' and v[1] == '+' and v[2] == here and v[3][0] == 'int'}
                starts = around - stepped
                if len(stepped) == len(starts) == 1 and (start := starts.pop()) and start[0] in ('int', 'address', 'frame', 'param', 'op', 'load'):
                    groups[at, next(iter(stepped))[3]].append((here, self._apart(start)))
        for group in groups.values():
            group.sort(key=lambda g: g[1][1])
            for here, (base, offset) in group[1:]:
                first = next(((h, off) for h, (b, off) in group if b == base and h != here and h not in out), None)
                if first:
                    out[here] = first[0], offset - first[1]
        return out

    @staticmethod
    def _apart(value):
        """(what an address is counted from, how far it is)"""
        if value[0] == 'int':
            return None, value[1]
        if value[0] == 'frame':
            return 'frame', value[1]
        if value[0] == 'address':
            return value[:2], value[2]
        if value[0] == 'op' and value[1] == '+' and value[3][0] == 'int':
            return value[2], (value[3][1] ^ 0x80000000) - 0x80000000
        return value, 0

    def plain(self, value):
        """The value with every address a number where that is known, and of two pointers that step together only one."""
        if not isinstance(value, tuple) or not value or not isinstance(value[0], str):
            return value
        if id(value) in self.held:  # (parts are shared, and hashing one walks all of it)
            return self.held[id(value)][1]
        if value[0] == 'address':
            at = value[1] if isinstance(value[1], int) else self.resolve(value[1])
            out = value if at is None else ('int', at + value[2] & 0xffffffff)
        elif value[0] == 'phi':
            if isinstance(value[2], tuple):  # (a word of the frame the paths left different)
                out = ('load', (4, True, False), ('frame', value[2][1]), 0)
            else:
                out = add(self.steps[value][0], ('int', self.steps[value][1] & 0xffffffff)) if value in self.steps else value
        elif value[0] == 'load':
            out = ('load', value[1], self.address(value[2], value[3]), 0)
        elif value[0] == 'op':
            a, b = self.plain(value[2]), self.plain(value[3])
            out = add(a, b) if value[1] == '+' and b and b[0] == 'int' else ('op', value[1], a, b)
        elif value[0] == 'cast':
            out = ('cast', value[1], self.plain(value[2]))
        else:
            out = value
        if (bits := self._bits(out)) is not None:
            out = ('float' if out[0] != 'int' else 'int', bits)
        if _nodes(out) > self.longest:
            out = ('value', self.named.setdefault(out, len(self.named)))
        self.held[id(value)] = value, out
        return out

    def open(self, value):
        """A value with its operands, where it goes by a number."""
        if value[0] == 'value':
            if len(self.numbered) < len(self.named):
                self.numbered = list(self.named)
            return self.numbered[value[1]]
        return value

    def full(self, value):
        """A value without numbers for its parts."""
        if not isinstance(value, tuple) or not value:
            return value
        return tuple(self.full(v) for v in self.open(value))

    def shared(self, j):
        """Whether a store is of what two arms bring, and so of the end of both."""
        return self.stores[j][2][0] == 'phi'

    def address(self, base, offset):
        return add(self.plain(base), ('int', offset & 0xffffffff))

    def _bits(self, value):
        """The bits of a number, written in the code or read from the constants, or None: how it got there is the compiler's."""
        if value[0] in ('int', 'float'):
            return value[1] & 0xffffffff
        if value[0] == 'load' and value[1][2] and value[2][0] == 'int':
            data = bytes(self.read(value[2][1], value[1][0]) or b'')
            return int.from_bytes(data, 'big') if len(data) == value[1][0] else None
        return None


def _key(value):
    """A value as it is in memory: 0 and 0.0 are the same word."""
    return ('int', value[1]) if value[0] == 'float' else value


def _nodes(value):
    return 1 + sum(_nodes(v) for v in value[2 if value[0] in ('op', 'cast', 'load') else 9:] if isinstance(v, tuple)) if isinstance(value, tuple) else 0


class Search:
    """`theirs`: the inlined function's Side; `ours`: the caller's. A binding is {a parameter, local or call of theirs: what it is in ours}."""

    def __init__(self, theirs, ours):
        self.theirs, self.ours, self.left = theirs, ours, STEPS
        # (its own registers saved and its own locals are no store a caller has to have)
        self.wanted = {i: s for i, s in theirs.stores.items() if s[1][0] != 'frame'}
        self.through, self.fits = defaultdict(set), {}  # {what an address starts from: what is loaded that far from it}
        for kind, base, offset in theirs.flow.loads.values():
            root, far = theirs._apart(theirs.address(base, offset))
            if isinstance(root, tuple):
                self.through[root].add((far, kind[0]))

    def _bound(self, value, given):
        """A value of theirs in ours, or None where a part of it isn't known yet."""
        kind = value[0]
        if kind in ('param', 'fparam', 'frame', 'phi', 'def'):
            return given.get(value)
        if kind == 'call':
            return ('call', given[value[:2]], value[2]) if value[:2] in given else None
        if kind in ('int', 'float'):
            return value
        parts = [v if not isinstance(v, tuple) or k == 1 else self._bound(v, given) for k, v in enumerate(value)]
        if None in parts and not (kind == 'op' and value[2] is None):
            return None
        return add(parts[2], parts[3]) if kind == 'op' and value[1] == '+' else tuple(parts)

    def unify(self, theirs, ours, given):
        """Every binding under which theirs is ours."""
        self.left -= 1
        if self.left < 0 or theirs is None or ours is None:
            if theirs is None and ours is None:
                yield given
            return
        kind = theirs[0]
        if ours[0] == 'phi' and kind in ('int', 'float', 'op', 'load', 'cast') and isinstance(ours[2], int):
            # (the ends of two arms are one piece of code: the store is of what either brings)
            for value in dict.fromkeys(path.get(ours[2]) for path in self.ours.flow.paths.get(ours[1], {}).values()):
                if value and value[0] != 'phi':
                    yield from self.unify(theirs, self.ours.plain(value), given)
            return
        if kind in ('param', 'fparam', 'frame', 'phi', 'def'):
            if theirs in given:
                if _key(given[theirs]) == _key(ours):
                    yield given
            elif kind in ('param', 'fparam') or ours[0] == kind:
                yield {**given, theirs: ours}
            return
        if kind == 'call':
            if ours[0] == 'call' and ours[2] == theirs[2] and self.theirs.called.get(theirs[1]) == self.ours.called.get(ours[1]) \
                    and given.get(theirs[:2], ours[1]) == ours[1] and (theirs[:2] in given or ours[1] not in
                                                                      [v for k, v in given.items() if k[0] == 'call']):
                yield {**given, theirs[:2]: ours[1]}
            return
        if kind in ('int', 'float'):
            if _key(ours) == _key(theirs):
                yield given
            return
        if kind == 'load':
            size, ours_open = theirs[1][0], self.ours.open(ours)
            if ours_open[0] == 'load' and ours_open[1][0] == size:
                yield from self.unify(theirs[2], ours_open[2], given)
            at = self._bound(theirs[2], given)
            if at is not None:
                if _key(ours) in self.ours.at.get((at, size), ()):  # (still in the register it was stored from)
                    yield given
            else:
                root, far = self.theirs._apart(theirs[2])
                for address in sorted(self.ours.where.get((_key(ours), size), ()), key=repr):
                    if self._filled(root, add(address, ('int', -far & 0xffffffff))):
                        yield from self.unify(theirs[2], address, given)
            return
        if kind == 'op' and theirs[1] == '+' and theirs[3][0] == 'int':
            yield from self.unify(theirs[2], add(ours, ('int', -theirs[3][1] & 0xffffffff)), given)
            return
        if kind == 'op' and theirs[1] in '+-' and theirs[2] and theirs[3][0] == 'load':  # (what is added was a zero just stored)
            for one in self.unify(theirs[2], ours, given):
                if self._bound(theirs[3], one) is not None:
                    yield from self.unify(theirs[3], ('int', 0), one)
        ours = self.ours.open(ours)
        if kind != ours[0] or theirs[1] != ours[1]:
            return
        if kind == 'cast':
            yield from self.unify(theirs[2], ours[2], given)
        elif kind == 'op':
            for left, right in ((ours[2], ours[3]), (ours[3], ours[2]))[:2 if theirs[1] in '+*&|^==!=' else 1]:
                for one in self.unify(theirs[2], left, given):
                    yield from self.unify(theirs[3], right, one)

    def _filled(self, root, at):
        """Whether ours stored most of what theirs reads from `root` when that is `at`: one number equal to what lies there is no sign."""
        if (root, at) not in self.fits:
            read = self.through.get(root, ())
            self.fits[root, at] = 2 * sum((add(at, ('int', far & 0xffffffff)), size) in self.ours.at for far, size in read) >= len(read)
        return self.fits[root, at]

    def store(self, i, j, given):
        """The bindings under which store `j` of ours is store `i` of theirs."""
        (kind, address, value), (other, place, stored) = self.wanted[i], self.ours.stores[j]
        if kind[0] != other[0]:
            return
        root, far = self.theirs._apart(address)
        if not given and isinstance(root, tuple) and root[0] == 'param' and not self._stored(root, add(place, ('int', -far & 0xffffffff))):
            return
        for one in self.unify(address, place, given):
            yield from self.unify(value, stored, one)

    def _stored(self, root, at):
        """Whether ours stores nearly all of what theirs stores from `root` when that is `at`."""
        if (root, at, 'stored') not in self.fits:
            made = [(far, kind[0]) for kind, address, _ in self.wanted.values() for start, far in [self.theirs._apart(address)] if start == root]
            self.fits[root, at, 'stored'] = sum((add(at, ('int', far & 0xffffffff)), size) in self.ours.at for far, size in made) >= COVERED * len(made)
        return self.fits[root, at, 'stored']

    def _grown(self, given, pairs, order, used=()):
        for i in order:
            if i in pairs:
                continue
            near = min(pairs.items(), key=lambda p: abs(p[0] - i))[1]
            taken = set(pairs.values())
            at = self._bound(self.wanted[i][1], given)
            for j in sorted((j for j in (self.ours.stores if at is None else self.ours.there.get(at, ())) if j not in taken and (j not in used or self.ours.shared(j))), key=lambda j: abs(j - near)):
                found = next(self.store(i, j, given), None)
                if found is not None:
                    given, pairs = found, {**pairs, i: j}
                    break
        return given, pairs

    def _called(self, given):
        """The binding with every call of theirs one of ours, and what is passed there, or None."""
        flow, mine = self.theirs.flow, self.ours.flow
        for i in sorted(flow.calls):
            if ('call', i) not in given:
                taken = {v for k, v in given.items() if k[0] == 'call'}
                known = {k[1]: v for k, v in given.items() if k[0] == 'call'}
                low = max((v for k, v in known.items() if k < i), default=-1)
                high = min((v for k, v in known.items() if k > i), default=len(mine.words))
                there = [j for j in mine.calls if j not in taken and low < j < high and self.ours.called.get(j) == self.theirs.called.get(i)]
                if not there or self.theirs.called.get(i) is None:
                    return None
                # (the last one before what follows: another copy may stand before this one)
                given = {**given, ('call', i): there[-1] if high < len(mine.words) else there[0]}
            for n in (0, 1, 2, 3, 'f12', 'f14'):
                value, passed = flow.calls[i].get(n), mine.calls[given['call', i]].get(n)
                if value and passed and self._bound(value, given) is None:  # (what else the registers held is no argument)
                    given = next(self.unify(self.theirs.plain(value), self.ours.plain(passed), given), given)
        return given

    def copies(self, named):
        """[({parameter: value}, {store of theirs: store of ours}, {call: call})], in the order of their first stores; `named`: the entry
        values of the parameters."""
        weight = {i: 0 if s[2][0] in ('int', 'float') else 1 + _nodes(s[2]) for i, s in self.wanted.items()}
        order = sorted(self.wanted, key=lambda i: (-weight[i], i))
        if sum(w > 0 for w in weight.values()) < COMPUTED or sum(w or 1 for w in weight.values()) < WEIGHT:
            return []
        # (a loop that copies or fills a block is like every other that does, and none of its lines is the copy's alone)
        if any("('phi'" in repr(address) for _, address, _ in self.wanted.values()):
            return []
        out, used = [], set()
        for i in order[:SEEDS]:
            for j in sorted(self.ours.stores):
                best = None
                for k, given in enumerate(self.store(i, j, {}) if j not in used or self.ours.shared(j) else ()):
                    if k >= WAYS or self.left < 0:
                        break
                    given, pairs = self._grown(given, {i: j}, order, used)
                    if len(pairs) < COVERED * len(order) or best and len(pairs) <= len(best[1]):
                        continue
                    given = self._called(self._tested(given, named))
                    if given is not None and all(name in given for name in named):
                        best = given, pairs
                if best and len(out) < COPIES:
                    used |= set(best[1].values())
                    given, pairs = best
                    out.append(({name: given[name] for name in named}, pairs, {k[1]: v for k, v in given.items() if k[0] == 'call'}))
        return sorted(out, key=lambda copy: min(copy[1].values()))

    def _tested(self, given, named):
        """The binding with the parameters only a test reads."""
        for _, (condition, _) in sorted(self.theirs.flow.tests.items()):
            if all(name in given for name in named):
                break
            for _, (other, _) in sorted(self.ours.flow.tests.items()):
                found = next(self.unify(self.theirs.plain(condition), self.ours.plain(other), given), None)
                if found is not None and len(found) > len(given):
                    given = found
                    break
        return given


def _reach(donor, named):
    """{a parameter's entry value: (the bytes the function uses through it, the type of all of them or None)}"""
    out = {}
    accesses = [(kind, base, offset) for kind, base, offset, *_ in [*donor.flow.stores.values(), *donor.flow.loads.values()]]
    for name, declared in named.items():
        used = [(offset, kind[0], kind[-1]) for kind, root, offset in ((kind, *donor._apart(donor.address(base, offset))) for kind, base, offset in accesses)
                if root == name]
        if used and min(used)[0] >= 0:
            word = declared.rstrip('* ').removeprefix('const ')
            real = {k for _, _, k in used if k}
            kind = word if all(size == KINDS.get(word) for _, size, _ in used) else None
            out[name] = max(offset + size for offset, size, _ in used), kind or ('f32' if real and all(size == 4 for _, size, _ in used) else None)
    return out


def _calls(words, refs, resolve):
    """{index of a `jal`: the address called}"""
    out = {}
    for i, word in enumerate(words):
        if word >> 26 == 3:
            ref = refs.get(i)
            at = (ref[1] if isinstance(ref[1], int) else resolve(ref[1])) if ref else (word & 0x3ffffff) << 2 | 0x80000000
            out[i] = None if at is None else at + (ref[2] if ref else 0) & 0xffffffff
    return out


def candidates(net, proj, fn, words):
    """The matched functions some of whose instructions the target has, those with the most of them first."""
    return twin_inlined.donors(net, proj, fn, words, CONTAINED, DONORS)


class Copy:
    """One copy of a matched function in the target."""

    def __init__(self, donor, given, pairs, calls, reach, theirs, side):
        self.donor, self.name, self.theirs, self.side = donor, donor['name'], theirs, side
        self.given, self.pairs = given, pairs  # ({parameter's entry value: what was passed}, {the donor's store: the target's})
        self.calls, self.reach = calls, reach  # (the target's calls that are the copy's; `_reach`)


def copies(proj, fn, fit, inside):
    """[Copy] of the matched functions `inside` the target's stores show."""
    big, words, ours, found, taken, left = bool(proj['big_endian']), fit.target.words, None, [], set(), STEPS
    for donor in sorted(inside, key=lambda donor: -len(donor['target'])):  # (a product of matrices is made of products with vectors)
        signature = signed(donor['matched_source'], donor['name'])
        if not signature or '...' in donor['matched_source'][slice(*signature[3])]:
            continue
        code = twin_evidence.words(donor['target'], big)
        theirs = Side(Deep(code, {}, donor['name']), _calls(code, {}, fit.syms.resolve), fit.syms.resolve, fit.read)
        if ours is None:
            ours = Side(Deep(words, fit.target.refs, fn['vram']), _calls(words, fit.target.refs, fit.syms.resolve), fit.syms.resolve, fit.read, SHORT)
        named = {key: kind for (_, kind), key in zip(signature[2], places(signature[2]))}
        search = Search(theirs, ours)
        search.left = each = min(left, EACH)
        for given, pairs, calls in search.copies(list(named)):
            if not taken & {j for j in pairs.values() if not search.ours.shared(j)}:
                taken |= set(pairs.values())
                found.append(Copy(donor, {key: ours.full(value) for key, value in given.items()}, pairs, set(calls.values()), _reach(theirs, named), theirs, ours))
        left -= each - search.left
        if left <= 0:
            break
    return found
