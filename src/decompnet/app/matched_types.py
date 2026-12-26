"""A machine draft made with the types the project's matched functions already use, judged beside m2c's plain one.

m2c is given the shared header and its matched callees' prototypes (callee_prototypes), but a project's record types mostly
live in its matched functions' own sources: `typedef struct { f32 x, y, z; } Vec3f; extern Vec3f gPoints[];`. Without them m2c
splits the table into one unknown symbol per field (`D_80012348` is `gPoints[0].z`), reads floats as words and writes byte
offsets where the source has members, and each of those is then an edit somebody makes by hand. This module reads

- the declarations of the globals this function uses from the matched functions that use them too: the declaration most of
  them agree on, a record before a scalar, with the typedefs it needs. A symbol inside a declared record is given to m2c as
  the record's address plus an offset, so it prints the member;
- the matched callees' prototypes with their own types: pointers to records, records passed and returned by value, `...`;
- the function's own parameters from its matched callers: how many they pass, and which are records or floats.

One more m2c run writes the draft. m2c adds bytes to a pointer whatever it points to, which only a `void *` (GCC) or
`s8 *` reads that way, so `scaled` turns its sums on the now typed pointers into elements or byte casts.

A hypothesis, never the seed: autopilot judges it beside the plain draft and keeps the better. Nothing is written to the
shared header. Bound: one m2c run and at most LIMIT compiles a function, none when no matched function types anything the
header doesn't. ROM projects with MIPS code: a project-mode function's file includes its own headers, and the symbol offsets
are written with MIPS relocations (ROADMAP.md).
"""
import hashlib
import re
from collections import Counter

from ..forks.csource import _blank, find
from ..network import NetworkError
from ..seeds import DraftError, HeaderIndex, c_only
from . import by_value_records, call_signatures, callee_prototypes, xref_evidence

SETTING = 'matched_types'
REVISION = 1       # bump when the drafts made here change, so functions with a verdict try the new ones
LIMIT = 2          # candidates a function
DONORS = 48        # matched functions read, most shared globals first
CALLERS = 8        # matched callers read for the function's own parameters
CROWDED = 200      # a global with more users than this chooses no donors (it still takes a type from them)
MAX_CONTEXT = 48_000
_WIDTHS = {'char': 1, 's8': 1, 'u8': 1, 'short': 2, 's16': 2, 'u16': 2, 'int': 4, 'long': 4, 's32': 4, 'u32': 4, 'unsigned': 4,
           'signed': 4, 'float': 4, 'f32': 4, 'double': 8, 'f64': 8, 's64': 8, 'u64': 8, 'M2C_UNK': 4, 'M2C_UNK8': 1, 'M2C_UNK16': 2, 'M2C_UNK32': 4}
_MACROS = re.compile(r'#ifndef M2C_DEFINES.*?#endif\n?', re.S)
_M2C_LINE = re.compile(r'^\s*(?:typedef\s+\w+\s+M2C_\w+|extern\s+\w+\s+m2c_\w+)\s*;.*$', re.M)
_EXTERN = re.compile(r'\s*extern\s+(?P<base>(?:(?:const|volatile|unsigned|signed|struct|union|enum)\s+)*[A-Za-z_]\w*(?:\s+(?:int|char|short|long)\b)*'
                     r'|(?:struct|union)\s*\w*\s*\{.*\})\s*(?P<rest>[^{}()]*);\s*', re.S)
_DECLARATOR = re.compile(r'\s*(?P<stars>[\s*]*)(?P<name>[A-Za-z_]\w*)\s*(?P<dims>(?:\[[^\]]*\]\s*)*)')


def enabled(cfg) -> bool:
    return bool((cfg or {}).get(SETTING, True))


# ---------------------------------------------------------------- type layouts

class Layouts:
    """Sizes and members of the record types some declarations define (o32: natural alignment, 4-byte pointers)."""

    def __init__(self, declarations):
        self.bodies, self.known = {}, {}
        for text in declarations:
            clean = _blank(text)
            if hit := re.fullmatch(r'\s*typedef\s+(.*?)\s*;\s*', clean, re.S):
                inner = hit[1]
                if enum := re.fullmatch(r'enum\b[^{]*(?:\{.*\})?\s*(\w+)', inner, re.S):
                    self.bodies[enum[1]] = ('alias', ('int', 0, ''))
                    continue
                if body := re.fullmatch(r'(struct|union)\s*(\w*)\s*(\{.*\})\s*([^{}]*)', inner, re.S):
                    names = [body[1] + ' ' + body[2]] if body[2] else []
                    names += [n.strip() for n in body[4].split(',') if re.fullmatch(r'\s*\w+\s*', n)]
                    for name in names:
                        self.bodies[name] = (body[1], body[3])
                elif alias := re.fullmatch(r'([^{}()]*?)([\s*]+)(\w+)\s*((?:\[[^\]]*\]\s*)*)', inner, re.S):
                    self.bodies[alias[3]] = ('alias', (alias[1], alias[2].count('*'), alias[4]))
            elif hit := re.match(r'\s*(struct|union)\s+(\w+)\s*(\{.*\})', clean, re.S):
                self.bodies[hit[1] + ' ' + hit[2]] = (hit[1], hit[3])

    def of(self, base, stars=0, dims=''):
        """(size, alignment) of a type, or None when it isn't known."""
        counts = _counts(dims)
        if counts is None:
            return None
        inner = (4, 4) if stars else self._named(base)
        if inner is None:
            return None
        size = inner[0]
        for count in counts:
            size *= count
        return size, inner[1]

    def record(self, base):
        """The struct or union body `base` names, or None."""
        base = ' '.join(w for w in base.split() if w not in ('const', 'volatile')) if '{' not in base else base
        if '{' in base:
            kind, body = re.match(r'\s*(?:(?:const|volatile)\s+)*(struct|union)\s*\w*\s*(\{.*\})', base, re.S).groups()
            return kind, body
        for _ in range(8):
            found = self.bodies.get(base)
            if not found or found[0] != 'alias':
                return found
            if found[1][1] or found[1][2].strip():
                return None
            base = ' '.join(found[1][0].split())
        return None

    def first(self, kind):
        """The scalar type at offset 0 of `kind` (a type, maybe with stars), or None."""
        base, stars, dims = kind.replace('*', '').strip(), kind.count('*'), ''
        for _ in range(8):
            if stars:
                return base + ' ' + '*' * stars
            if not (record := self.record(base)):
                words = base.split()
                return base if words and words[-1] in _WIDTHS else None
            members = _members(record[1][1:-1])
            if not members or not members[0]:
                return None
            _, base, stars, dims = members[0]
            if dims and base in ('u8', 's8', 'char', 'unsigned char'):
                return 's32'  # (padding: nobody named what is there, and a word is what m2c would have read)
        return None

    def _named(self, base):
        if '{' in base:
            return self._record(self.record(base))
        words = [w for w in base.split() if w not in ('const', 'volatile')]
        name = ' '.join(words)
        if name in self.known:
            return self.known[name]
        if words and words[-1] in _WIDTHS and name not in self.bodies:
            width = 2 if 'short' in words else 1 if 'char' in words else 8 if words.count('long') > 1 else _WIDTHS[words[-1]]
            return width, width
        self.known[name] = None  # (a type inside itself ends here)
        found = self.bodies.get(name)
        if found:
            self.known[name] = self.of(*found[1]) if found[0] == 'alias' else self._record(found)
        return self.known[name]

    def _record(self, record):
        if not record:
            return None
        kind, body = record
        size, widest = 0, 1
        for member in _members(body[1:-1]):
            shape = member and self.of(*member[1:])
            if not shape:
                return None  # a bit-field, a function pointer or an unknown type: no layout
            if kind == 'union':
                size = max(size, shape[0])
            else:
                size = (size + shape[1] - 1) // shape[1] * shape[1] + shape[0]
            widest = max(widest, shape[1])
        return ((size + widest - 1) // widest * widest, widest) if size else None


def _counts(dims):
    """The element counts of `[4][0x34 - 0x10]`, or None when one isn't written in numbers."""
    out = []
    for text in re.findall(r'\[([^\]]*)\]', dims):
        terms = re.findall(r'([-+*])?\s*(0[xX][0-9A-Fa-f]+|\d+)\s*', text)
        if not terms or ''.join(a + b for a, b in terms) != re.sub(r'\s', '', text):
            return None
        total, product = 0, 0
        for sign, number in terms:
            if sign == '*':
                product *= int(number, 0)
            else:
                total, product = total + product, int(number, 0) * (-1 if sign == '-' else 1)
        if total + product <= 0:
            return None
        out.append(total + product)
    return out


def _members(body):
    """[(name, base, stars, dims)] of a record's members; None for one this can't read."""
    out, depth, start = [], 0, 0
    parts = []
    for i, ch in enumerate(body):
        depth += (ch == '{') - (ch == '}')
        if ch == ';' and depth == 0:
            parts.append(body[start:i])
            start = i + 1
    for part in parts:
        if not part.strip():
            continue
        nested = re.fullmatch(r'\s*((?:struct|union)\s*\w*\s*\{.*\})(.*)', part, re.S)
        plain = nested or re.fullmatch(r'\s*((?:\w+\s+)*?\w+)((?:[\s*]+)\w+\s*(?:\[[^\]]*\]\s*)*(?:,.*)?)', part, re.S)
        if not plain or '(' in part.split('{')[0] or ':' in plain[2]:
            out.append(None)
            continue
        for item in plain[2].split(',') if plain[2].strip() else ['_']:
            hit = _DECLARATOR.fullmatch(item)
            out.append((hit['name'], plain[1], hit['stars'].count('*'), hit['dims']) if hit else None)
    return out


# ---------------------------------------------------------------- what one matched source declares

class Source:
    """A matched function's declarations: its externs of data, and the type declarations they need."""

    def __init__(self, name, text, header):
        self.name, self.text = name, text
        self.index = HeaderIndex(_M2C_LINE.sub('', c_only(_MACROS.sub('', text))))
        self.types = [d for d in self.index.decls if _is_type(d.text)]
        self.layouts = Layouts([d.text for d in header.decls if _is_type(d.text)] + [d.text for d in self.types])
        self.externs = {}
        for decl in self.index.decls:
            for name_, base, stars, dims in _externs(decl.text):
                self.externs[name_] = (base, stars, dims)

    def closure(self, words):
        return [d for d in self.index.used(set(words)) if _is_type(d.text)]


def _is_type(text):
    clean = _blank(text).lstrip()
    return bool(re.match(r'typedef\b|(?:struct|union|enum)\b[^;()]*\{', clean))


def _externs(text):
    hit = _EXTERN.fullmatch(_blank(text))
    if not hit:
        return
    for item in hit['rest'].split(','):
        if found := _DECLARATOR.fullmatch(item):
            yield found['name'], ' '.join(hit['base'].split()), found['stars'].count('*'), ''.join(found['dims'].split())


class Prelude:
    """The type declarations taken from the sources, each once: a name two of them give different meanings is renamed."""

    def __init__(self, header):
        self.header = {}
        for decl in header.decls:
            self.header.update(dict.fromkeys(_keys(decl), _same(decl.text)))
        self.taken, self.lines = {}, []

    def _clash(self, key, spelled):
        return any(key in known and known[key] != _same(spelled) for known in (self.header, self.taken))

    def add(self, source, text):
        """`text` (a declaration of `source`) with the types it needs added here and spelled as they are here."""
        wanted = source.closure(re.findall(r'[A-Za-z_]\w*', text))
        names, numbers = {}, Counter()
        for _ in range(4 * len(wanted) + 1):  # (a type renamed changes the text of those that use it)
            clash = next((key.split()[-1] for d in wanted for key in _keys(d) if key not in _WIDTHS and self._clash(
                _renamed(key, names), _renamed(d.text, names))), None)
            if clash is None:
                break
            numbers[clash] += 1
            names[clash] = f'{clash}_{numbers[clash] + 1}'
        for decl in wanted:
            spelled = _renamed(decl.text, names)
            keys = [_renamed(key, names) for key in _keys(decl) if key not in _WIDTHS]
            if keys and not all(key in self.header or key in self.taken for key in keys):
                self.lines.append(_blank(spelled).strip())
                self.taken.update(dict.fromkeys(keys, _same(spelled)))
        return _renamed(text, names)


def _keys(decl):
    """What a type declaration defines: `struct Obj` apart from the typedef `Obj`, which C lets differ (`typedef struct
    Obj Obj;` before the record itself)."""
    clean = _blank(decl.text).strip()
    tag = re.match(r'(typedef\s+)?(struct|union|enum)\s+(\w+)\s*(\{)?', clean)
    keys = {f'{tag[2]} {tag[3]}'} if tag and tag[4] else set()
    typedefs = decl.names if clean.startswith('typedef') else ()
    if tag and tag[1] and not re.search(rf'\W{tag[3]}\s*[,;\[]', clean[tag.end():] if tag[4] else clean[tag.end(3):]):
        typedefs = [n for n in typedefs if n != tag[3]]
    return sorted(keys | set(typedefs)) or sorted(decl.names)


def _same(text):
    return ''.join(_blank(text).split())


def _renamed(text, names):
    return re.sub(r'\b(' + '|'.join(map(re.escape, names)) + r')\b', lambda m: names[m[1]], text) if names else text


# ---------------------------------------------------------------- the globals

def addresses(net, proj, names):
    symbols = net.symbols(proj['id'])
    out = {}
    for name in names:
        address = symbols.resolve(name)
        if address is not None:
            out[name] = address
    return out


def donors(net, proj, fn, used, header):
    """The matched functions that use the same data, those sharing most of it first."""
    refs = net.xrefs(proj, fn)
    shared = Counter()
    for address in used:
        users = refs.get('used_by', {}).get(address, ())
        weight = 1 if len(users) <= CROWDED else 0.01
        for vram in users:
            if vram != fn['vram']:
                shared[vram] += weight
    store = net.project_store(proj['id'])
    out = []
    order = [vram for vram, _ in sorted(shared.items(), key=lambda item: (-item[1], item[0]))]
    # A global few others use may be typed by one of them only: its nearest users come before the rest.
    first = []
    for address in used:
        users = [v for v in refs.get('used_by', {}).get(address, ()) if v != fn['vram']]
        first += sorted(users, key=lambda v: (-shared[v], v))[:3]
    order = list(dict.fromkeys(order[:DONORS // 2] + first + order))[:DONORS]
    for start in range(0, len(order), 400):
        part = order[start:start + 400]
        rows = {r['vram']: r for r in store.all(
            "SELECT name, vram, matched_source FROM functions WHERE project_id=? AND status='matched' AND matched_source IS NOT "
            f"NULL AND gone_mark IS NULL AND vram IN ({','.join('?' * len(part))})", proj['id'], *part)}
        out += [Source(rows[v]['name'], rows[v]['matched_source'], header) for v in part if v in rows]
    return out


def declared(net, proj, used, sources):
    """{address used: (address, source, name, base, stars, dims, element size)}: the declaration covering each address."""
    known = addresses(net, proj, {name for s in sources for name in s.externs})
    found, votes = {}, Counter()
    for source in sources:
        for name, (base, stars, dims) in source.externs.items():
            address = known.get(name)
            if address is None or re.match(r'(?:M2C_)?UNK', base) or base == 'void' and stars < 2:
                continue
            element = source.layouts.of(base, stars)
            if not element:
                continue
            counts = _counts(re.sub(r'^\[\s*\]', '[1]', dims))
            if counts is None:
                continue
            size = element[0]
            for count in counts:
                size *= count
            record = source.layouts.record(base)
            shape = _same(record[1]) if record else base
            key = (address, shape, stars, bool(dims))
            votes[key] += 1
            old = found.get(key)
            if old is None or size > old[-1]:
                found[key] = (address, source, name, base, stars, dims, element[0], bool(record), size)
    chosen = {}
    for address in sorted(used):
        inside = [c for c in chosen.values() if c[0] <= address < c[0] + c[-1]]
        if inside:
            chosen[address] = inside[0]
            continue
        options = [(votes[key] * (3 if entry[7] else 2 if entry[5] else 1), -entry[0], key) for key, entry in found.items()
                   if entry[0] <= address < entry[0] + entry[-1]]
        if options:
            chosen[address] = found[max(options, key=lambda o: o[:2] + (repr(o[2]),))[2]]
    return chosen


def renamed_symbols(asm, places):
    """`asm` with each symbol of `places` ({name: (its record's symbol, offset)}) reached from the record's address: m2c
    names a member or element from `la $r, gPoints` and `0x8($r)`, and only an address from `%hi(gPoints + 0x8)`.
    A symbol whose %hi and %lo aren't all plain pairs stays as it is."""
    from .. import m2c_shared_hi
    asm = m2c_shared_hi.split(asm)
    for name, (base, offset) in places.items():
        spelled = re.escape(name)
        high = re.compile(rf'\blui(\s+)(\$\w+)\s*,\s*%hi\(\s*{spelled}\s*\)')
        low = re.compile(rf'%lo\(\s*{spelled}\s*\)')
        address = re.compile(rf'\baddiu(\s+)(\$\w+)\s*,\s*(\$\w+)\s*,\s*%lo\(\s*{spelled}\s*\)')
        mentions = len(re.findall(rf'(?<![\w.$]){spelled}(?!\w)', re.sub(r'/\*.*?\*/', '', asm)))
        highs, lows = len(high.findall(asm)), len(low.findall(asm))
        if not highs or not lows or mentions != highs + lows:
            continue
        asm = high.sub(rf'la\1\2, {base}', asm)
        asm = address.sub(lambda m, o=offset: f'addiu{m[1]}{m[2]}, {m[3]}, {o:#x}' if o else
                          'nop' if m[2] == m[3] else f'move{m[1]}{m[2]}, {m[3]}', asm)
        asm = low.sub(f'{offset:#x}', asm)
    return asm


# ---------------------------------------------------------------- the callees

def prototype(source, name, prelude):
    """`name`'s prototype from its matched definition with the types it is written with, or None."""
    span = find(source.text, name)
    head = span and re.match(rf'\s*([^(){{}};=#]*?)\b{re.escape(name)}\s*\(([^(){{}};]*)\)\s*\{{', _blank(source.text[span[0]:span[1]]))
    if not head or re.search(r'\b(?:static|inline|extern)\b', head[1]) or not head[2].strip():
        return None
    if callee_prototypes.empty_definition(source.text, name):
        return None
    parameters = head[2]
    known = {n for d in source.index.decls for n in d.names} | set(_WIDTHS) | set(prelude.header) | {
        'void', 'const', 'volatile', 'struct', 'union', 'register', 'enum'}
    words = re.findall(r'[A-Za-z_]\w*', head[1])
    for parameter in parameters.split(','):
        words += re.findall(r'[A-Za-z_]\w*', re.sub(r'\[[^\]]*\]', '', parameter))[:-1]
    if any(word not in known for word in words):
        return None
    return prelude.add(source, f"{' '.join(head[1].split())} {name}({' '.join(parameters.split())});")


def _variables(body):
    """({name: (base, stars, dims)}, where the statements start) of a definition's parameters and leading locals."""
    head = body.index('{')
    opening = re.match(r'\{\s*\n(?:[ \t]*[A-Za-z_][\w \t]*[ *]+\w+[ \t]*(?:\[\w*\][ \t]*)*;[^\n]*\n)*', body[head:])
    listed = body[body.index('(') + 1:head].rstrip().rstrip(')').split(',') + (opening[0][1:].split(';') if opening else [])
    kinds = {}
    for item in listed:
        if hit := re.fullmatch(r'\s*((?:\w+\s+)*?\w+)([\s*]+)(\w+)\s*((?:\[\w*\]\s*)*)', item):
            kinds[hit[3]] = (' '.join(hit[1].split()), hit[2].count('*'), hit[4].strip())
    return kinds, head + (len(opening[0]) if opening else 0)


def _type_of(text, kinds, layouts):
    """(base, stars) of an argument's text, or None when it isn't a variable, a member, an address or a cast."""
    text = text.strip()
    if cast := re.match(r'\(\s*((?:struct\s+)?\w+)\s*(\*+)\s*\)', text):
        return cast[1], len(cast[2])
    address = text.startswith('&')
    hit = re.fullmatch(r'(\w+)((?:(?:->|\.)\w+|\[[^\[\]]*\])*)', text.lstrip('& '))
    found = hit and _chain_type(hit[1], hit[2], kinds, layouts)
    if not found:
        return ('f32', 0) if re.fullmatch(r'-?(?:\d+\.\d*|\.\d+)[fF]', text) else None
    base, stars, dims = found
    if dims.count('[') > 1 or dims and address:
        return None
    return base, stars + bool(dims) + address


def _chain_type(name, steps, kinds, layouts):
    """(base, stars, dims) of `name` followed by `steps` (`->items[i].next`), or None."""
    if name not in kinds:
        return None
    base, stars, dims = kinds[name]
    for step in re.findall(r'(?:->|\.)(\w+)|(\[)', steps):
        if step[1]:
            dims, stars = (dims[dims.find(']') + 1:], stars) if dims else ('', stars - 1)
            continue
        record = layouts.record(base)
        member = next((x for x in _members(record[1][1:-1]) if x and x[0] == step[0]), None) if record else None
        if not member:
            return None
        _, base, stars, dims = member
    return base, stars, dims


def own_prototype(net, proj, fn, asm, header, prelude, draft):
    """`fn`'s own prototype as its matched callers use it: how many arguments they pass, the records and floats among them,
    with the rest and the result as the plain draft (`draft`) has them. '' when they say no more than
    the plain draft does, disagree, or pass fewer than the code reads."""
    name = fn['name']
    refs = net.xrefs(proj, fn)
    passed = []
    for address in sorted(refs.get('called_by', {}).get(fn['vram'], ()))[:CALLERS]:
        row = xref_evidence.row(net, proj, refs, address)
        if not row or row['status'] != 'matched' or not row['matched_source'] or row['name'] == name:
            continue
        source = Source(row['name'], row['matched_source'], header)
        span = find(source.text, row['name'])
        if not span:
            continue
        body = _blank(source.text[span[0]:span[1]])
        kinds = {**source.externs, **_variables(body)[0]}
        passed += [(source, [_type_of(a, kinds, source.layouts) for a in call['args']])
                   for call in call_signatures.calls(body, {name})]
    if not passed or len({len(args) for _, args in passed}) != 1:
        return ''
    span = find(draft, name)
    if not span:
        return ''
    mine, _ = _variables(_blank(draft[span[0]:span[1]]))
    read = {int(n[3:]): kind for n, kind in mine.items() if re.fullmatch(r'arg\d', n)}  # (m2c names them by position)
    returns = ' '.join(draft[span[0]:span[1]].split(name)[0].split())
    types, told = [], len(read) != len(passed[0][1])
    for position in range(len(passed[0][1])):
        votes, spelled = Counter(), {}
        for source, args in passed:
            if not (kind := args[position]):
                continue
            base, stars = kind
            record = source.layouts.record(base)
            if record or not stars and base in ('f32', 'float'):
                key = (_same(record[1]) if record else 'f32', stars)
                votes[key] += 1
                spelled.setdefault(key, (source, f"{base} {'*' * stars}".strip()))
        base, stars, _ = read.get(position, ('M2C_UNK', 0, ''))
        if votes:
            types.append(prelude.add(*spelled[votes.most_common(1)[0][0]]))
            told = told or types[-1] != f"{base} {'*' * stars}".strip()
        else:  # what m2c read from the code
            types.append(f"{base} {'*' * stars}".strip() if base in _WIDTHS or base == 'void' else 'M2C_UNK')
    if not told or not any(t in ('f32', 'float') for t in types) and call_signatures.entry_params(asm) > len(types):
        return ''
    return f"{returns} {name}({', '.join(types) or 'void'});"


# ---------------------------------------------------------------- m2c's byte sums on typed pointers

def _operand(text, at):
    """The end of the operand that starts at `at`: a name, a number or a bracketed expression with what follows it."""
    from decomprepair.m2cfix import _closing
    if text[at] == '(':
        return _closing(text, at + 1)
    hit = re.compile(r'-?\w+').match(text, at)
    return hit.end() if hit else at


def _elements(text, size):
    """The element count of a byte offset (`0x18`, `(i * 0xC)`, `(i << 4)`), or None."""
    inner = text.strip()
    while inner.startswith('(') and inner.endswith(')') and _operand(inner, 0) == len(inner):
        inner = inner[1:-1].strip()
    if re.fullmatch(r'0x[0-9A-Fa-f]+|\d+', inner):
        value = int(inner, 0)
        return str(value // size) if value % size == 0 else None
    if hit := re.fullmatch(r'(.+?)\s*(\*|<<)\s*(0x[0-9A-Fa-f]+|\d+)', inner, re.S):
        if hit[1].count('(') != hit[1].count(')') or re.search(r'[-+|&^]', re.sub(r'\(.*\)|->', '', hit[1])):
            return None
        scale = int(hit[3], 0) if hit[2] == '*' else 1 << int(hit[3], 0)
        if scale and scale % size == 0:
            return hit[1] if scale == size else f'{hit[1]} * {scale // size}'
    return None


_CHAIN = re.compile(r'(?<![\w.>&*])(?<!s8 \*\))(\w+)((?:(?:->|\.)\w+|\[[^\[\]]*\])+)(?=\s*[-+]\s*[^=>+-])')
_FIELD_SUM = re.compile(r'(?<!s8 \*\))\bM2C_FIELD\((?=(?:[^()]|\((?:[^()]|\([^()]*\))*\))*, (?!void|s8|u8)\w+ \*\*, [^,()]*\) [-+] )')


_ADDRESS_SUM = re.compile(r'(?<![\w)\]*&])(\*\()?(&(\w+)((?:(?:->|\.)\w+|\[[^\[\]]*\])*))(?=\s*[-+]\s)')
_ADDRESS_ADDED = re.compile(r'(\+\s+)(&(\w+)((?:(?:->|\.)\w+|\[[^\[\]]*\])*))(?![\w.\[(]|->)')


def _address_sums(text, kinds, layouts):
    """The same for the address of a declared object (`&gMatrix + i`, `x + &gRecords[i]`), and what a read through it is."""
    def typed(name, steps):
        found = _chain_type(name, steps, kinds, layouts)
        if not found:
            return None
        base, stars, dims = found
        shape = layouts.of(base, stars, dims)
        return base + ' ' + '*' * stars if shape and shape[0] != 1 else None

    def summed(m):
        kind = typed(m[3], m[4])
        first = kind and layouts.first(kind)
        if not kind or m[1] and not first:
            return m[0]
        return (f'*({first} *)(' if m[1] else '') + '(s8 *)' + m[2]
    text = _ADDRESS_SUM.sub(summed, text)
    return _ADDRESS_ADDED.sub(lambda m: m[1] + '(s8 *)' + m[2] if typed(m[3], m[4]) else m[0], text)


def _member_sums(text, kinds, layouts):
    """Byte sums on a pointer read from a member (`p->items + 0x10`) or through M2C_FIELD, as sums of bytes."""
    def chain(m):
        found = _chain_type(m[1], m[2], kinds, layouts)
        if not found:
            return m[0]
        base, stars, dims = found
        if not dims and (not stars or base == 'void' and stars == 1):
            return m[0]
        return '(s8 *)' + m[0]
    return _FIELD_SUM.sub('(s8 *)M2C_FIELD(', _CHAIN.sub(chain, text))


def scaled(draft, name, types, layouts):
    """The draft with the byte sums m2c wrote on typed pointers and addresses written as C means them (`&D_80012340 + i * 4`
    of an `extern s32` steps 16 bytes an entry). `types`: {global: (base, stars, dims)} of those declared elsewhere; the
    draft's own externs, locals and parameters are read from it."""
    span = find(draft, name)
    if not span:
        return draft
    body = draft[span[0]:span[1]]
    types = {**{n: (b, s, d) for line in draft[:span[0]].splitlines() for n, b, s, d in _externs(re.sub(r'/\*.*?\*/', '', line))}, **types}
    pointers = {}
    for global_name, (base, stars, dims) in types.items():
        if dims or stars:
            level = stars - (0 if dims else 1)
            pointers[global_name] = (base + ' ' + '*' * level if level else base,
                                     layouts.of(base, level, dims[dims.find(']') + 1:] if dims else ''), bool(dims))
    found, head = _variables(body)  # (the statements only: a declaration's `Rec *p` is no read through p)
    kinds = {**types, **found}
    for local, (base, stars, dims) in found.items():
        if not stars or dims or base == 'void' and stars == 1:
            continue
        pointers[local] = (base + (' ' + '*' * (stars - 1) if stars > 1 else ''), layouts.of(base, stars - 1), False)
    out = _member_sums(body[head:], kinds, layouts)
    out = _address_sums(out, kinds, layouts)
    for pointer, (kind, shape, array) in pointers.items():
        size = shape[0] if shape else None
        if size == 1 or not re.search(rf'\b{pointer}\b', out):
            continue
        spelled = re.escape(pointer)
        if not array:
            def step(m, size=size, kind=kind, pointer=pointer):
                count = _elements(m[2], size) if size else None
                return f'{pointer} {m[1]}= {count};' if count else f'{pointer} = ({kind} *)((s8 *){pointer} {m[1]} {m[2]});'
            out = re.sub(rf'(?<![\w.>*]){spelled}\s*([-+])=\s*([^;]+);', step, out)
        at = 0
        while hit := re.compile(rf'(?<![\w.>&*])(?<!s8 \*\)){spelled}\s*([-+])\s*(?![=>+-])').search(out, at):  # NAME + offset
            end = _operand(out, hit.end())
            count = _elements(out[hit.end():end], size) if size else None
            deeper = re.match(r'\s*[*/]', out[end:])  # (`p + i * 4` without brackets: the sum's rest isn't read here)
            new = f'{pointer} {hit[1]} ({count})' if count and not deeper else f'(s8 *){pointer} {hit[1]} ' + out[hit.end():end]
            out, at = out[:hit.start()] + new + out[end:], hit.start() + len(new)
        def added(m, pointer=pointer):  # (two addresses don't add: a file's offset made a pointer in place)
            return f"{m[1]}{m[2]}({'s32' if kinds.get(m[1], ('', 0))[1] else 's8 *'}){pointer}"
        out = re.sub(rf'((?:\b\w+|[)\]]))(\s*\+\s*){spelled}\b(?!\s*(?:->|\[|\(|\.))', added, out)
        if first := layouts.first(kind):  # `*(NAME + offset)` read the first member: the cast must say which type that is
            out = re.sub(rf'(?<![\w)\]])\*(?=\((?:\(s8 \*\){spelled} [-+]|[^()]* \+ \(s8 \*\){spelled}\)))', f'*({first} *)', out)
            if layouts.record(kind):
                out = re.sub(rf'(?<![\w)\]])\*{spelled}\b(?!\s*(?:\)\s*)?(?:->|\[|\.))', f'*({first} *){pointer}', out)
    # two addresses don't add: one of them is a file's offset being made a pointer in place
    out = re.sub(r'(\(s8 \*\)\w+(?:(?:->|\.)\w+|\[[^\[\]]*\])*\s*\+\s*)\(s8 \*\)', r'\1(s32)', out)
    return draft[:span[0]] + body[:head] + out + draft[span[1]:]


# ---------------------------------------------------------------- the draft

def prepare(net, proj, fn, asm, header, context, draft=''):
    """(assembly, context, declarations for the draft, {global: type}, layouts), or None when nothing new is known."""
    if proj['arch'] != 'mips' or not asm:
        return None
    index = HeaderIndex(c_only(header))
    names = {n for n in re.findall(r'%(?:hi|lo|gp_rel)\(\s*([A-Za-z_]\w*)\s*\)', asm)}
    at = {n: a for n, a in addresses(net, proj, names).items() if n not in index.by_name}
    sources = donors(net, proj, fn, set(at.values()), index) if at else []
    chosen = declared(net, proj, set(at.values()), sources)
    prelude, externs, types, places = Prelude(index), {}, {}, {}
    for name, address in sorted(at.items(), key=lambda item: item[1]):
        if address not in chosen:
            continue
        start, source, base_name, base, stars, dims = chosen[address][:6]
        if base_name in index.by_name:
            continue
        if base_name not in externs:
            line = prelude.add(source, f"extern {base} {'*' * stars}{base_name}{dims};")
            externs[base_name] = line
            types[base_name] = next(_externs(line))[1:]
        if chosen[address][7] or dims or name != base_name:
            places[name] = (base_name, address - start)
    callees = {}
    for line in context.splitlines():
        if hit := re.search(r'([A-Za-z_]\w*)\([^()]*\);\s*' + re.escape(callee_prototypes.CALLEE_MARK), line):
            callees[hit[1]] = line
    store = net.project_store(proj['id'])
    called = sorted({n for n in re.findall(r'\bjal\s+([A-Za-z_]\w*)', asm) if n != fn['name'] and n not in index.by_name})
    typed = {}
    if called:
        rows = store.all("SELECT name, matched_source FROM functions WHERE project_id=? AND status='matched' AND matched_source IS "
                         f"NOT NULL AND name IN ({','.join('?' * len(called))}) ORDER BY name", proj['id'], *called)
        for row in rows:
            if callee_prototypes.forwarded(row['matched_source'], row['name']):
                continue
            if line := prototype(Source(row['name'], row['matched_source'], index), row['name'], prelude):
                typed[row['name']] = line
    own = '' if fn['name'] in index.by_name else own_prototype(net, proj, fn, asm, index, prelude, draft)
    if not externs and not prelude.lines and not own:
        return None
    replaced = [n for n in typed if n in callees] + ([fn['name']] if own else [])
    lines = [line for line in context.splitlines() if not any(re.search(rf'\b{re.escape(n)}\(', line) for n in replaced)]
    needed = index.used({w for text in (*prelude.lines, *externs.values(), *typed.values(), own) for w in re.findall(r'[A-Za-z_]\w*', text)})
    have = _same('\n'.join(lines))
    scalars = [d.text for d in needed if not d.text.startswith('#') and _same(d.text) not in have]
    declarations = '\n'.join([*prelude.lines, *externs.values(), *typed.values()])
    text = '\n'.join([*scalars, *lines, declarations, own])
    # (a matched definition may still have one of m2c's own types; only then, because m2c prints its unknown types as `s32`
    # once they are declared, and what sizes a stack buffer reads `M2C_UNK sp38`)
    unknown = [f'typedef s32 {n};' for n in ('M2C_UNK', 'M2C_UNK8', 'M2C_UNK16', 'M2C_UNK32')
               if re.search(rf'\b{n}\b', declarations + own)]
    text = '\n'.join([*unknown, text])
    if len(text) > MAX_CONTEXT:
        return None
    layouts = Layouts([d.text for d in index.decls if _is_type(d.text)] + prelude.lines)
    return renamed_symbols(asm, places), text, declarations, types, layouts


def _returners(net, proj, declarations):
    """The matched callees of `declarations` that return their first parameter unchanged, a pointer they wrote through."""
    names = re.findall(r'(?m)^\w[\w ]*\*+\s*(\w+)\([^;]*\);', declarations)
    if not names:
        return []
    out = []
    for row in net.project_store(proj['id']).all(
            "SELECT name, matched_source FROM functions WHERE project_id=? AND status='matched' AND matched_source IS NOT NULL "
            f"AND name IN ({','.join('?' * len(names))})", proj['id'], *names):
        span = find(row['matched_source'], row['name'])
        body = _blank(row['matched_source'][span[0]:span[1]]) if span else ''
        first = re.search(r'\(\s*(?:\w+\s+)*?\w+[\s*]+(\w+)\s*[,)]', body)
        if first and set(re.findall(r'\breturn\b\s*([^;]*);', body)) == {first[1]} and not re.search(rf'(?<![*\w)])\s{first[1]}\s*(?:[-+]?=(?!=)|\+\+)', body):
            out.append(row['name'])
    return out


def candidates(net, proj, fn, asm, header, context, generate, draft=''):
    """[(family, source)]: the draft with the matched functions' types. `generate(asm, context)` runs m2c; `draft` is the
    plain one."""
    try:
        ready = prepare(net, proj, fn, asm, header, context, draft)
        typed = ready and generate(*ready[:2])
    except (DraftError, NetworkError, OSError):  # (a matched source with a type m2c's parser doesn't know)
        return []
    if not typed:
        return []
    _, _, declarations, types, layouts = ready
    draft = typed
    draft = scaled(draft, fn['name'], types, layouts)
    declarations, draft = _completed(declarations, draft, fn['name'])
    source = declarations + '\n' + draft
    # a record argument written word by word doesn't compile: the records whole
    source = by_value_records.joined(source, fn['name'], layouts, _returners(net, proj, declarations)) or source
    out = [('matched_types', source)]
    if (fixed := _refined(source, fn['name'], proj['arch'], asm, header)) != source:
        out.append(('matched_types_refined', fixed))
    return out[:LIMIT]


def marked(plan, net, proj, fn, header, context):
    """The draft's plan with what `candidates` would be made from, for its receipt: `plan` itself when nothing is known, so
    a function whose neighbours type nothing keeps the verdict it has, and one whose neighbours match later is drafted
    again."""
    if not enabled(net.cfg(proj)) or not fn['asm']:
        return plan
    try:
        ready = prepare(net, proj, fn, net._asm_text(fn, proj), header, context, fn['seed'] or '')
    except (NetworkError, OSError):
        return plan
    if not ready:
        return plan
    records = f'records {by_value_records.REVISION}' if by_value_records.taken(ready[2], ready[4]) else ''
    return plan + hashlib.sha256(f'{REVISION}{records}{ready[1]}'.encode()).hexdigest()


def _completed(declarations, draft, name):
    """m2c prints a record again with the members it inferred (`} Slot; /* size = 0x38 */`): that one replaces ours."""
    span = find(draft, name)
    if not span:
        return declarations, draft
    ours = {n: d.text for d in HeaderIndex(declarations).decls if _is_type(d.text) for n in d.names}
    for decl in HeaderIndex(draft[:span[0]]).decls:
        mine = {ours[n] for n in decl.names if n in ours} if _is_type(decl.text) else ()
        if not mine:
            continue
        draft = draft.replace(decl.text, '', 1)
        listed = [d for d in HeaderIndex(declarations).decls]
        place = next(i for i, d in enumerate(listed) if d.text in mine)
        listed = [d for d in listed if d.text not in mine]
        # (a member it inferred may be of a type declared further down)
        place = max([place, *(i + 1 for i, d in enumerate(listed) if d.names & decl.uses and _is_type(d.text))])
        listed.insert(place, decl)
        declarations = '\n'.join(d.text for d in listed)
    return declarations, draft


def _refined(source, name, arch, asm, header):
    """The draft through the passes the plain one gets one compile each for, all in one."""
    from decomprepair import m2c_field_record_view

    from .. import m2cfix
    from . import draft_cleanup
    source = m2cfix.refine_draft(source, name, asm) or source
    for _, cleaned in draft_cleanup.cleaned(source, name, arch, asm, header)[-1:]:
        source = cleaned
    for _, viewed in m2c_field_record_view.variants(source, name)[:1]:
        source = viewed
    return source

