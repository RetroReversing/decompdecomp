"""Records passed and returned by value, which m2c's draft loses (MIPS o32).

A record passed by value arrives as plain words: in $a0-$a3, which the function stores in their home slots, and on the stack
after them. m2c takes each word for a scalar, so `lbu $t9, 0xC($sp)` and `lbu $t6, 0xD($sp)`, the red and green of one colour,
both read as `arg1`, and nothing in the C still says which was which. A record returned by value is written through a hidden
pointer in $a0, and m2c prints that pointer as a parameter and a copy through it. An open function of about one in three
hundred has one or the other. Two parts:

`candidates` reads the signs in the code: a byte or halfword loaded from an argument's home anywhere but its low end (a
scalar's is the low end, on these big-endian machines), and a copy of a frame record to $a0's target with $a0 returned. The
listing is given to m2c with the home read as a pointer to the record (`lw $k0, 0xC($sp)`, `lbu $t6, 0x1($k0)`), which it
prints as `arg1->m1`; the pointer then becomes the record. One m2c run a reading, two readings at most: words side by side may
be one record or one each, and the judge says which.

`joined` works on a draft made with the callees' own prototypes (matched_types): m2c writes the words of a record argument one
by one (`length(/* Vec3+0x0 */ arg2, /* Vec3+0x4 */ arg3, ...)`), which no compiler takes. Words that are this function's own
parameters are the same record handed on, words of the frame are one local record, and a last copy of such a local through the
returned $a0 is a record returned by value.

Little-endian games (the PS1) have their low end at offset 0: a halfword or byte past it is the sign there. The PS2 and PSP
pass eight arguments in registers with no home slots (EABI), so nothing here reads them.
Project-mode games take their prototypes from their own headers; the other processors pass records their own way."""
import re

from .. import consoles

SETTING = 'by_value_records'
FAMILY = 'by_value_record'
LIMIT = 2
REVISION = 2  # bump when the drafts made here change, so functions with a verdict try the new ones
WHOLE = '\x01'  # around a record's name where it stands for all of it, until its words are written as members
_COMMENT = re.compile(r'/\*.*?\*/')
_NUMBER = r'-?(?:0x[0-9A-Fa-f]+|\d+)'
_MEMORY = re.compile(rf'(\w+)\s+(\$\w+)\s*,\s*({_NUMBER})\((\$\w+)\)\s*$')
_WIDTH = {'lb': 1, 'lbu': 1, 'sb': 1, 'lh': 2, 'lhu': 2, 'sh': 2, 'lw': 4, 'sw': 4, 'lwc1': 4, 'swc1': 4}
_TYPES = {'lb': 's8', 'lbu': 'u8', 'sb': 'u8', 'lh': 's16', 'lhu': 'u16', 'sh': 's16', 'lw': 's32', 'sw': 's32', 'lwc1': 'f32',
          'swc1': 'f32'}
_SIZES = {'s8': 1, 'u8': 1, 's16': 2, 'u16': 2}  # (4 for the rest)
_BRANCH = re.compile(r'(?:j|jr|jal|jalr|b\w*)\b(?!reak)')


def applies(cfg) -> bool:
    """Whether a project's drafts get these: on, for a MIPS console whose compilers pass arguments the o32 way (the EABI of
    the PS2 and PSP has no home slots)."""
    if not (cfg or {}).get(SETTING, True):
        return False
    console = consoles.of(cfg or {})
    return console.arch == 'mips' and '-mabi=eabi' not in (console.as_flags or ())


def marked(plan, asm, big_endian=True):
    """The draft's plan for its receipt, another one when the code shows a record: only those are drafted again."""
    if not asm or '$sp' not in asm:
        return plan
    listing = Listing(asm, big_endian)
    words, returned = listing.record_words(), listing.returned()
    return f'{plan}by-value {REVISION} {sorted(words)} {returned and returned[:2]}' if words or returned else plan


def _code(line):
    return _COMMENT.sub(' ', line).strip()


class Listing:
    """What a listing does with its frame: its size, and each load and store through $sp."""

    def __init__(self, asm, big_endian=True):
        self.lines = asm.split('\n')
        self.codes = [_code(line) for line in self.lines]
        self.big = big_endian
        self.frame = 0
        for code in self.codes:
            if hit := re.match(rf'addiu\s+\$sp\s*,\s*\$sp\s*,\s*-({_NUMBER})$', code):
                self.frame = int(hit[1], 0)
                break
            if _BRANCH.match(code):
                break
        self.uses = {}  # line: (mnemonic, register, offset)
        for i, code in enumerate(self.codes):
            hit = _MEMORY.match(code)
            if hit and hit[4] == '$sp' and hit[1] in _WIDTH:
                self.uses[i] = (hit[1], hit[2], int(hit[3], 0))

    def low_end(self, offset, width):
        """Whether a scalar argument of this width is read at this offset of its word."""
        return offset % 4 == (4 - width if self.big else 0)

    def record_words(self):
        """The argument words (0 is $a0) read in parts no scalar has, those that are homed or came on the stack."""
        homed = {(offset - self.frame) // 4 for _, (op, register, offset) in self.uses.items()
                 if op == 'sw' and register == f'$a{(offset - self.frame) // 4}'}
        found = set()
        for op, _, offset in self.uses.values():
            word = (offset - self.frame) // 4
            if op[0] == 'l' and _WIDTH[op] < 4 and word >= 0 and (word in homed or word > 3) and not self.low_end(offset, _WIDTH[op]):
                found.add(word)
        return found

    def returned(self):
        """(frame offset, size, lines of the copy) of the record this function copies to the pointer it got in $a0 and
        returns, or None. The pointer may wait in its home slot or in another register until then; every use of it must be
        that copy's: its stores at 0, 4, ... of words loaded from the frame."""
        held, bases, stored, lines, ended = {}, {}, {}, set(), False
        pointer, homes = {'$a0'}, set()  # where the result's address is: registers, and frame offsets
        second = ('swr', 'lwr') if self.big else ('swl', 'lwl')  # the half of an unaligned pair that names the word's last byte
        leaving = None  # the jump whose delay slot is being read
        for i, code in enumerate(self.codes):
            if not code or code.endswith(':'):
                continue
            jump, leaving = leaving, None
            hit = _MEMORY.match(code)
            copy = re.fullmatch(r'(?:move|or|addu|daddu)\s+(\$\w+)\s*,\s*(\$\w+)(?:\s*,\s*(?:\$zero|\$0))?', code)
            target = re.match(r'(?!s[bhwd]|swc1|b|j)\w+\s+(\$\w+)', code)
            target = target and target[1]
            read = code[code.index(target) + len(target):] if target else code
            if hit and hit[4] in pointer:
                op, register, at = hit[1], hit[2], int(hit[3], 0) - 3 * (hit[1] == second[0])
                if op not in ('sw', 'swl', 'swr', 'sh', 'sb') or register not in held:
                    return None
                source, loads = held[register]
                if stored.setdefault(at, (source, {'sh': 2, 'sb': 1}.get(op, 4)))[0] != source:
                    return None
                lines |= {i, *loads}
            elif copy and copy[2] in pointer:
                lines.add(i)
                pointer.add(copy[1])
            elif hit and hit[1] == 'sw' and hit[2] in pointer and hit[4] == '$sp':
                lines.add(i)
                homes.add(int(hit[3], 0))
            elif any(re.search(re.escape(r) + r'\b', read) for r in pointer):
                return None
            elif hit and hit[1] == 'lw' and hit[4] == '$sp' and int(hit[3], 0) in homes:
                lines.add(i)
                pointer.add(hit[2])
                held.pop(hit[2], None)
                bases.pop(hit[2], None)
            else:
                if target:
                    pointer.discard(target)
                if base := re.fullmatch(rf'addiu\s+(\$(?!sp\b)\w+)\s*,\s*\$sp\s*,\s*({_NUMBER})', code):
                    bases[target] = (int(base[2], 0), i)
                    held.pop(target, None)
                elif hit and (hit[4] == '$sp' or hit[4] in bases) and hit[1] in ('lw', 'lwl', 'lwr', 'lh', 'lhu', 'lb', 'lbu'):
                    offset = int(hit[3], 0) - 3 * (hit[1] == second[1]) + (bases[hit[4]][0] if hit[4] in bases else 0)
                    loads = {i} | ({bases[hit[4]][1]} if hit[4] in bases else set())
                    if hit[1] in ('lwl', 'lwr') and held.get(target, (None,))[0] == offset:
                        held[target][1].update(loads)
                    else:
                        held[target] = (offset, loads)
                elif target:
                    held.pop(target, None)
                    bases.pop(target, None)
            if jump == 'return':
                if '$v0' not in pointer:
                    return None
                ended = True
            elif jump == 'call':  # (what a call leaves: the saved registers)
                pointer = {r for r in pointer if r[1] == 's'}
                held, bases = {}, {r: v for r, v in bases.items() if r[1] == 's'}
            if re.match(r'jalr?\b', code):
                leaving = 'call'
            elif re.match(r'jr\s+\$ra\b', code):
                leaving = 'return'
        size = 0
        for at in sorted(stored):
            if at != size or stored[at][0] - at != stored[0][0]:
                return None
            size += stored[at][1]
        return (stored[0][0], size, lines) if size and ended else None


def _merge(members, more):
    """The members of two views of one record ({offset: type}). Bytes also read as a halfword or word are bytes: a whole
    word is how a record is copied or compared, whatever it holds."""
    out = {}
    for offset, kind in sorted([*members.items(), *more.items()], key=lambda item: _SIZES.get(item[1], 4)):
        width = _SIZES.get(kind, 4)
        if not any(other < offset + width and offset < other + _SIZES.get(theirs, 4) for other, theirs in out.items()):
            out[offset] = kind
    return out


def _filled(members, size):
    """The members with the gaps named too, so the record has its size."""
    out, at = {}, 0
    for offset in [*sorted(members), size]:
        while at < offset:
            width = 4 if at % 4 == 0 and offset - at >= 4 else 2 if at % 2 == 0 and offset - at >= 2 else 1
            out[at] = {4: 's32', 2: 's16', 1: 'u8'}[width]
            at += width
        if offset < size:
            out[offset] = members[offset]
            at = offset + _SIZES.get(members[offset], 4)
    return out


def _head(draft, name):
    """(start, end of the parameter list, return type, [parameters]) of `name`'s definition in a draft, or None."""
    hit = re.search(rf'(?m)^(\w[\w \t]*?[ \t*]+){re.escape(name)}\(([^()]*)\)[ \t]*\{{', draft)
    return hit and (hit.start(), hit.end(), hit[1].strip(), [p.strip() for p in hit[2].split(',') if p.strip() and p.strip() != 'void'])


def _groups(words, merged):
    out = []
    for word in sorted(words):
        if merged and out and out[-1][-1] == word - 1:
            out[-1].append(word)
        else:
            out.append([word])
    return out


def _reading(name, draft, context, generate, listing, groups, returned):
    """One draft with the records of `groups` (lists of argument words) as parameters, or None."""
    head = _head(draft, name)
    if not head:
        return None
    lines, frame, big_endian = list(listing.lines), listing.frame, listing.big
    members, sizes = {}, {}
    for group in groups:
        first = frame + 4 * group[0]
        seen = {}
        for i, (op, register, offset) in listing.uses.items():
            if not first <= offset < first + 4 * len(group):
                continue
            word = (offset - frame) // 4
            if op == 'sw' and register == f'$a{word}' and word < 4:
                if word != group[0]:
                    lines[i] = 'nop'  # (the rest of the record: the one pointer stands for it)
                continue
            seen = _merge(seen, {offset - first: _TYPES[op]})
            read = lines[i].replace(listing.codes[i], f'{op} {register}, {offset - first:#x}($k0)')
            pointer = f'lw $k0, {first:#x}($sp)'
            before = next((k for k in range(i - 1, -1, -1) if listing.codes[k]), None)
            if before is not None and _BRANCH.match(listing.codes[before]):
                lines[before] = pointer + '\n' + lines[before]  # (its delay slot)
                lines[i] = read
            else:
                lines[i] = pointer + '\n' + read
        members[group[0]], sizes[group[0]] = seen, 4 * len(group)
    if returned:
        start, size, copied = returned
        seen = {}
        for op, _, offset in (use for i, use in listing.uses.items() if i not in copied):
            if start <= offset < start + size:
                seen = _merge(seen, {offset - start: _TYPES[op]})
        members['ret'], sizes['ret'] = seen, size
    types, of = [], {}
    for key, seen in members.items():
        for at, (size, known) in enumerate(types):
            if size == sizes[key]:
                types[at], of[key] = (size, _merge(known, seen)), at
                break
        else:
            of[key] = len(types)
            types.append((sizes[key], seen))
    names = [f'Rec_{name}' + (f'_{n + 1}' if n else '') for n in range(len(types))]
    declared = [f"typedef struct {{ {' '.join(f'{kind} m{at:X};' for at, kind in sorted(_filled(known, size).items()))} }} {type_name};"
                for (size, known), type_name in zip(types, names)]
    # The parameters by position: m2c names them so, whatever the count it guessed.
    kinds = {}
    for parameter in head[3]:
        if (hit := re.fullmatch(r'(.*?[\s*])arg(\d+)', parameter)) and 'M2C' not in hit[1]:
            kinds[int(hit[2])] = hit[1].strip()
    stack = [(offset - frame) // 4 for op, _, offset in listing.uses.values() if op[0] == 'l' and offset >= frame + 16]
    last = max([*kinds, *stack, *(group[-1] for group in groups)], default=-1)
    inside = {word for group in groups for word in group[1:]}
    parameters = [f'{names[of[word]]} *arg{word}' if word in of else f"{kinds.get(word, 's32') if word not in inside else 's32'} arg{word}"
                  for word in range(last + 1)]
    returns = 'void' if returned else head[2]
    if returned:  # (the copy stays for m2c to read: without it the record's stores look like a next call's arguments)
        parameters[0:1] = ['void *arg0']
    prototype = f"{returns} {name}({', '.join(parameters) or 'void'});"
    known = '\n'.join(line for line in context.splitlines() if not re.search(rf'\b{re.escape(name)}\(', line))
    scalars = '\n'.join(f'typedef {spelled} {kind};' for kind, spelled in (
        ('s8', 'signed char'), ('u8', 'unsigned char'), ('s16', 'short'), ('u16', 'unsigned short'), ('s32', 'int'),
        ('u32', 'unsigned int'), ('f32', 'float'), ('f64', 'double'), ('s64', 'long long'), ('u64', 'unsigned long long'))
        if not re.search(rf'\b{kind}\s*[;,]', known))
    made = generate('\n'.join(lines), '\n'.join(part for part in (scalars, known, *declared, prototype) if part))
    head = made and _head(made, name)
    if not head:
        return None
    start, end, _, _ = head
    body = made[end:]
    for group in groups:
        own, kind = f'arg{group[0]}', names[of[group[0]]]
        body = re.sub(rf'\b{own}->', f'{own}.', body)
        body = re.sub(rf'\bM2C_FIELD\({own}, ', f'M2C_FIELD(&{own}, ', body)
        if len(group) == 1:  # the word itself, read from the register it came in
            word = f'*(s32 *)&{own}'
            body = re.sub(rf'\b{own} = \({kind} \*\) ', f'{own} = ', body)
            body = re.sub(rf'\bM2C_UNALIGNED32\({own}\)', word, body)
            body = re.sub(rf'(?:\((?:s32|u32)\) )?\*{own}\b(?!\.)', word, body)  # (m2c's `(s32) *arg4`: a pointer is never multiplied)
            body = re.sub(rf'(?:\((?:s32|u32)\) )?(?<!&)\b{own}\b(?!\.)', word, body)
            low = f'm{3 if big_endian else 0:X}'
            if _filled(types[of[group[0]]][1], 4).get(int(low[1:], 16)) in ('u8', 's8'):  # (a byte cleared in the register)
                body = body.replace(f'{word} = (({word} >> 8) << 8);' if big_endian else '\0', f'{own}.{low} = 0;')
        if re.search(rf'(?<!&)\b{own}\b(?!\.)', body) or any(re.search(rf'\barg{word}\b', body) for word in group[1:]):
            return None  # (the pointer itself was used: these are no record's words)
    kept = [re.sub(r'\s*\*(?=arg)', ' ', p) if n in of else p for n, p in enumerate(parameters) if n not in inside]
    if returned:
        kept = kept[1:]
        body = _returned(body, returned[0], returned[1], _filled(types[of['ret']][1], returned[1]), names[of['ret']])
        if body is None:
            return None
        returns = names[of['ret']]
    listed = [line for line in declared if not re.search(rf'\}}\s*{line.split()[-1][:-1]}\s*;', made[:start])]
    return '\n'.join([*listed, made[:start] + f"{returns} {name}({', '.join(kept) or 'void'}) {{" + body])


def _returned(body, start, size, members, kind):
    """The body with the frame record at `start` as the local `ret`, returned, and the copy to the result's address gone."""
    body = re.sub(r'(?m)^[ \t]*(?:M2C_FIELD\(arg0, [^;=]*?, \w+\)|\*arg0|arg0->\w+) = [^;]*;[^\n]*\n', '', body)
    for temp in set(re.findall(r'(?m)^[ \t]*(\w+) = (?:\(\w+(?: \*)?\) )?&?sp[0-9A-F]+;', body)):
        if len(re.findall(rf'\b{temp}\b', body)) == 2:  # (its declaration and this: it only fed the copy)
            body = re.sub(rf'(?m)^[ \t]*(?:[A-Za-z_][\w \t]*[ \t*]{temp};|{temp} = [^;]*;)[^\n]*\n', '', body)
    for offset in range(size):
        slot = f'sp{start + offset:X}'
        if not re.search(rf'\b{slot}\b', body):
            continue
        body = re.sub(rf'(?m)^[ \t]*[A-Za-z_][\w \t]*[ \t*]{slot}(?:\[\w*\])?;[^\n]*\n', '', body, count=1)
        if offset not in members:
            return None
        body = re.sub(rf'\b{slot}\b', f'ret.m{offset:X}', body)
    if re.search(r'\barg0\b', body):
        return None
    body = re.sub(r'\breturn;', 'return ret;', body)
    close = body.rstrip().rfind('}')
    if close < 0:
        return None
    ending = '' if re.search(r'return ret;\s*$', body[:close]) else '    return ret;\n'
    return f'\n    {kind} ret;' + body[:close] + ending + body[close:]


def candidates(asm, name, draft, context, generate, big_endian=True):
    """[(family, source)]: `draft` made again with the records its code passes or returns by value. `generate(asm, context)`
    runs m2c."""
    if not draft or not asm or '$sp' not in asm:
        return []
    listing = Listing(asm, big_endian)
    words, returned = listing.record_words(), listing.returned()
    if returned:
        words -= {0}
    if not words and not returned:
        return []
    out = []
    readings = [_groups(words, True), _groups(words, False)]
    for groups in readings[:1] if readings[0] == readings[1] else readings:
        source = _reading(name, draft, context, generate, listing, groups, returned)
        if source and source not in out:
            out.append(source)
    return [(FAMILY, source) for source in out[:LIMIT]]


# ---------------------------------------------------------------- a draft whose callees take records

_WORD = re.compile(r'/\*\s*([A-Za-z_]\w*)\+0x([0-9a-f]+)\s*\*/\s*')
_RAW = r'(?:s32|u32|M2C_UNK32|M2C_UNK)'


def _expression_end(text, at):
    depth = 0
    for i in range(at, len(text)):
        if text[i] in '([{':
            depth += 1
        elif text[i] in ')]}':
            if not depth:
                return i
            depth -= 1
        elif text[i] == ',' and not depth:
            return i
    return len(text)


def _runs(body, layouts):
    """[(start, end, type, words, [expressions])] of the record arguments m2c wrote word by word, or None when one isn't
    whole. A 64-bit scalar written in two words is not a record, and stays."""
    out, marks, at = [], list(_WORD.finditer(body)), 0
    while at < len(marks):
        kind = marks[at][1]
        record, size = layouts.record(kind), layouts.of(kind)
        if not record or not size:
            at += 1
            continue
        count, parts = size[0] // 4, []
        for k, mark in enumerate(marks[at:at + count]):
            if mark[1] != kind or int(mark[2], 16) != 4 * k or k and body[parts[-1][1]:mark.start()].strip() != ',':
                return None
            parts.append((mark.end(), _expression_end(body, mark.end())))
        if len(parts) != count or size[0] % 4:
            return None
        out.append((marks[at].start(), parts[-1][1], kind, count, [body[a:b].strip() for a, b in parts]))
        at += count
    return out


def _member(layouts, kind, offset):
    """(path, type) of the scalar member of record `kind` at `offset`, or None."""
    from .matched_types import _counts, _members
    record = layouts.record(kind)
    if not record or record[0] != 'struct':
        return None
    at = 0
    for member in _members(record[1][1:-1]):
        if not member:
            return None
        name, base, stars, dims = member
        whole, one = layouts.of(base, stars, dims), layouts.of(base, stars)
        if not whole:
            return None
        at = (at + whole[1] - 1) // whole[1] * whole[1]
        if at <= offset < at + whole[0]:
            inside, path = offset - at, '.' + name
            for count in range(len(_counts(dims) or ())):
                rest = layouts.of(base, stars, ''.join(f'[{n}]' for n in _counts(dims)[count + 1:]))[0]
                path, inside = f'{path}[{inside // rest}]', inside % rest
            if not stars and layouts.record(base):
                deeper = _member(layouts, base, inside)
                return deeper and (path + deeper[0], deeper[1])
            return (path, base + ' *' * stars) if inside == 0 and one else None
        at += whole[0]
    return None


def _flat(layouts, kind):
    size = layouts.of(kind)
    return size and (size, [(at, found[1]) for at in range(size[0]) if (found := _member(layouts, kind, at))])


class _Objects:
    """The records found: each a name (`arg2`, `sp40`), its type and its words."""

    def __init__(self, layouts):
        self.layouts, self.kinds = layouts, {}

    @staticmethod
    def words(name, count):
        if name.startswith('arg'):
            return [f'arg{int(name[3:]) + k}' for k in range(count)]
        return [f'sp{int(name[2:], 16) + 4 * k:X}' for k in range(count)]

    def add(self, name, kind):
        """The type `name` has, adding it as `kind`; None when it overlaps another record or has another size."""
        size = self.layouts.of(kind)[0]
        if name in self.kinds:
            return self.kinds[name] if self.layouts.of(self.kinds[name])[0] == size else None
        if name.startswith('sp'):
            start = int(name[2:], 16)
            for other, theirs in self.kinds.items():
                if other.startswith('sp') and start < int(other[2:], 16) + self.layouts.of(theirs)[0] and int(other[2:], 16) < start + size:
                    return None
        elif any(other.startswith('arg') and int(name[3:]) < int(other[3:]) + self.layouts.of(theirs)[0] // 4
                 and int(other[3:]) < int(name[3:]) + size // 4 for other, theirs in self.kinds.items()):
            return None
        self.kinds[name] = kind
        return kind


def taken(declarations, layouts) -> bool:
    """Whether a prototype here has a record parameter that isn't a pointer: `joined` changes its callers' drafts."""
    return any(layouts.record(parameter[1]) for line in re.findall(r'(?m)^\w[^;{}=]*\w\(([^()]*)\);', declarations)
               for parameter in re.finditer(r'(?:^|,)\s*((?:struct\s+)?\w+)(?:\s+\w+)?\s*(?=,|$)', line))


def joined(source, name, layouts, returners=()):
    """`source` (m2c's draft with its declarations) with its record arguments, copies and result whole, or None when it has
    none or one can't be read. `returners`: the matched callees that return their first parameter, a result pointer."""
    head = _head(source, name)
    if not head:
        return None
    start, end, returns, parameters = head
    top, body = source[:start], source[end:]
    runs = _runs(body, layouts)
    if runs is None:
        return None
    objects, same = _Objects(layouts), {}
    pieces, last = [], 0
    for begin, stop, kind, count, words in runs:
        first = re.sub(r'^\(\w+\)\s*', '', words[0])
        if not re.fullmatch(r'arg\d+|sp[0-9A-F]+', first) or [re.sub(r'^\(\w+\)\s*', '', w) for w in words] != objects.words(first, count):
            return None
        held = objects.add(first, kind)
        if held is None:
            return None
        if held != kind:
            if _flat(layouts, held) != _flat(layouts, kind):
                return None
            same[kind] = held
        pieces += [body[last:begin], WHOLE + first + WHOLE]
        last = stop
    body = ''.join([*pieces, body[last:]])
    body, returned = _result(body, objects, layouts, top, returners)
    if not runs and not returned:
        return None
    body = _copies(body, objects)
    if returned:
        returns, calls = returned
        parameters = [p for p in parameters if not re.search(r'\barg0$', p)]
        for callee in calls:
            top = re.sub(rf'(?m)^\w[\w ]*[ *]+{re.escape(callee)}\([^,()]*(?:,\s*)?([^()]*)\);',
                         lambda m, c=callee: f"{returned[0]} {c}({m[1] or 'void'});", top, count=1)
    for record, kind in objects.kinds.items():
        body = _members_of(body, record, kind, layouts, parameters)
        if body is None:
            return None
        if record.startswith('arg'):
            words = set(objects.words(record, layouts.of(kind)[0] // 4))
            at = next((i for i, p in enumerate(parameters) if p.split()[-1].lstrip('*') == record), None)
            if at is None:
                return None
            parameters[at] = f'{kind} {record}'
            parameters = [p for i, p in enumerate(parameters) if i == at or p.split()[-1].lstrip('*') not in words]
        else:
            body = f'\n    {kind} {record};' + body
    for kind, held in same.items():  # (two names of one layout: C takes them for two types)
        if len(first := re.findall(r'\}\s*(' + re.escape(kind) + '|' + re.escape(held) + r')\s*;', top)) != 2:
            return None
        plain = [d for d in re.finditer(r'typedef\s+struct\s*\w*\s*\{[^{}]*\}\s*(\w+)\s*;', top) if d[1] == first[1]]
        if not plain:
            return None
        top = top[:plain[0].start()] + f'typedef {first[0]} {first[1]};' + top[plain[0].end():]
    return top + f"{returns} {name}({', '.join(parameters) or 'void'}) {{" + body.replace(WHOLE, '')


def _copy(objects, target, source):
    """The statement that copies one record of the frame to another, or None when they aren't."""
    kind = objects.kinds.get(source) or objects.kinds.get(target)
    if not kind or objects.add(target, kind) is None or objects.add(source, kind) is None:
        return None
    return f'{WHOLE}{target}{WHOLE} = {WHOLE}{source}{WHOLE};'


_MOVE = re.compile(r'(?m)^([ \t]*)(sp[0-9A-F]+) = (sp[0-9A-F]+);[ \t]*$')


def _copies(body, objects):
    """Word after word copied from one record of the frame to another, as one assignment."""
    for _ in range(8):
        for hit in _MOVE.finditer(body):
            kind = objects.kinds.get(hit[3]) or objects.kinds.get(hit[2])
            if not kind:
                continue
            count = objects.layouts.of(kind)[0] // 4
            wanted = [f'{a} = {b};' for a, b in zip(objects.words(hit[2], count), objects.words(hit[3], count))]
            lines = body[hit.start():].split('\n', count)
            if [line.strip() for line in lines[:count]] != wanted or not (whole := _copy(objects, hit[2], hit[3])):
                continue
            body = body[:hit.start()] + '\n'.join([hit[1] + whole, *lines[count:]])
            break
        else:
            return body
    return body


def _result(body, objects, layouts, top, returners):
    """(body, (type, [callees that return the record too])) when the draft ends by copying a frame record through the
    returned `arg0`; else (body, None)."""
    hit = re.search(rf'(?:^[ \t]*M2C_FIELD\(arg0, {_RAW} \*, {_NUMBER}\) = sp[0-9A-F]+;[ \t]*\n)+[ \t]*return arg0;', body, re.M)
    if not hit or re.search(r'\barg0\b', body[:hit.start()] + body[hit.end():]):
        return body, None
    stores = re.findall(rf'M2C_FIELD\(arg0, {_RAW} \*, ({_NUMBER})\) = (sp[0-9A-F]+);', hit[0])
    if [int(at, 0) for at, _ in stores] != [4 * k for k in range(len(stores))] or [w for _, w in stores] != objects.words(stores[0][1], len(stores)):
        return body, None
    first, size = stores[0][1], 4 * len(stores)
    fitting = [kind for kind in objects.kinds.values() if layouts.of(kind)[0] == size] or [
        kind for kind in re.findall(r'\}\s*(\w+)\s*;', top) if layouts.record(kind) and (layouts.of(kind) or [0])[0] == size]
    if not fitting or objects.add(first, fitting[0]) is None:
        return body, None
    kind, before = objects.kinds[first], body[:hit.start()]
    # The words were often copied to the result's own local first, and that copy is the source's `result = temp;`.
    out = first
    for move in _MOVE.finditer(before):
        if move[3] == first and before[move.start():].split('\n')[len(stores):] and move[2] not in objects.kinds and not re.search(
                rf'\b{move[2]}\b', before[:move.start()].split(f'{move[2]};')[-1]):
            out = move[2]
    calls = []
    for callee in returners:
        call = re.search(rf'(?m)^([ \t]*){re.escape(callee)}\(&{first}(?:,\s*|(?=\)))', before)
        if call and len(re.findall(rf'\b{re.escape(callee)}\(', before)) == 1:
            before = before[:call.start()] + f'{call[1]}{WHOLE}{first}{WHOLE} = {callee}(' + before[call.end():]
            calls.append(callee)
    return before + f'    return {WHOLE}{out}{WHOLE};' + body[hit.end():], (kind, calls)


def _members_of(body, record, kind, layouts, parameters):
    """The body with the words of `record` as members of it, or None when a word isn't there as expected."""
    size, framed = layouts.of(kind)[0], record.startswith('sp')
    for offset in range(0, size, 1 if framed else 4):
        if framed:
            word, declared = f'sp{int(record[2:], 16) + offset:X}', ''
            if hit := re.search(rf'(?m)^[ \t]*([A-Za-z_][\w \t]*?[ \t*]+){word}(\[\w*\])?;[^\n]*\n', body):
                declared = hit[1].strip()
                body = body[:hit.start()] + body[hit.end():]
        else:
            word = f'arg{int(record[3:]) + offset // 4}'
            found = [p for p in parameters if p.split()[-1].lstrip('*') == word]
            if not found:
                return None
            declared = found[0][:found[0].rindex(word)].strip()
        member = _member(layouts, kind, offset)
        kinds = {declared, member[1]} if member else set()
        if len(kinds) == 1 or kinds and kinds <= {'s32', 'u32', 'int'}:
            text = WHOLE + record + WHOLE + member[0]
        else:  # (read or written as something else than the member is: the same bytes)
            raw = 's32' if not declared or 'UNK' in declared else declared
            text = f'*({raw} *)&{WHOLE}{record}{WHOLE}{member[0]}' if member else f'*({raw} *)((s8 *)&{WHOLE}{record}{WHOLE} + {offset:#x})'
        if offset == 0:
            body = re.sub(rf'&{word}\b', f'&{WHOLE}{word}{WHOLE}', body)
        body = re.sub(rf'(?<!{WHOLE})\b{word}\b(?!{WHOLE})', lambda m, text=text: text, body)
        body = body.replace(f'&*({raw} *)&', '&') if len(kinds) != 1 and not (kinds and kinds <= {'s32', 'u32', 'int'}) else body
    return body
