"""Translates one of ProDG for GBA's compilers (a 32-bit Windows program, GCC under the GPL) to C that runs natively.

    python recompile.py cc1thm.exe OUT_DIR [PARTS]

Writes OUT_DIR/part*.c and table.c, to compile with runtime.c (__init__.py does it all). The program's data isn't in
them: the result reads it from the original .exe, given as its first argument, and refuses any other file.

Each x86 function becomes a C function. The registers live in a global struct between functions and in locals inside
one, the 4 GB the program can address is one mapping at a fixed place, and its stack is in there, so splitting the code
into functions differently never changes what it does. Whatever isn't translated (a longjmp, an indirect call to an
address nobody found, an instruction no compiler writes) ends the program with TRAP_STATUS, and the caller runs the
original instead: it may fail, never print something else.
"""

import struct
import sys
from pathlib import Path

from capstone import CS_ARCH_X86, CS_MODE_32, Cs
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_OP_REG

REGS = ("eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi")
WORDS = {r[1:]: r for r in REGS}
LOW = {"al": "eax", "cl": "ecx", "dl": "edx", "bl": "ebx"}
HIGH = {"ah": "eax", "ch": "ecx", "dh": "edx", "bh": "ebx"}
CONDITIONS = {"e": "zf", "ne": "!zf", "l": "sf!=of", "ge": "sf==of", "le": "(zf||sf!=of)", "g": "(!zf&&sf==of)",
              "b": "cf", "ae": "!cf", "be": "(cf||zf)", "a": "(!cf&&!zf)", "s": "sf", "ns": "!sf", "p": "PF",
              "np": "!PF", "o": "of", "no": "!of"}
IMPORTS = 0xF0000000  # what the import table holds: this plus the import's number (runtime.c calls it)


class Program:
    def __init__(self, path):
        self.data = data = Path(path).read_bytes()
        pe = struct.unpack_from("<I", data, 60)[0]
        count, optional = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
        self.base = struct.unpack_from("<I", data, pe + 52)[0]
        self.entry = self.base + struct.unpack_from("<I", data, pe + 40)[0]
        self.sections = []
        for i in range(count):
            vsize, va, size, offset = struct.unpack_from("<IIII", data, pe + 24 + optional + 40 * i + 8)
            self.sections.append((self.base + va, vsize, offset, size))
        self.text, vsize, offset, size = self.sections[0]
        self.code = data[offset:offset + size]
        self.end = self.text + min(vsize, size)
        self.imports = self._imports(struct.unpack_from("<I", data, pe + 128)[0])
        self.md = Cs(CS_ARCH_X86, CS_MODE_32)
        self.md.detail = True
        self.insns, self.tables, self.functions = {}, {}, set()

    def at(self, rva):
        for va, _, offset, size in self.sections:
            if 0 <= self.base + rva - va < size:
                return offset + self.base + rva - va
        raise ValueError(hex(rva))

    def _name(self, rva):
        o = self.at(rva)
        return self.data[o:self.data.index(b"\0", o)].decode()

    def _imports(self, rva):
        out = []
        o = self.at(rva)
        while True:
            names, _, _, dll, slots = struct.unpack_from("<IIIII", self.data, o)
            if not dll:
                return out
            assert self._name(dll).upper() == "KERNEL32.DLL", self._name(dll)
            i = 0
            while hint := struct.unpack_from("<I", self.data, self.at(names or slots) + 4 * i)[0]:
                out.append((self.base + slots + 4 * i, self._name(hint + 2)))
                i += 1
            o += 20

    def inside(self, a):
        return self.text <= a < self.end

    def word(self, a):
        return struct.unpack_from("<I", self.code, a - self.text)[0] if self.text <= a <= self.end - 4 else 0

    def starts(self, v):
        """Whether a number could be a function's address. GCC's own are aligned; the C runtime's assembly only follows
        another function's return or padding; SN's additions, built without optimising, open by setting up ebp."""
        if not self.inside(v):
            return False
        o = v - self.text
        return (v % 16 == 0 or self.code[o:o + 3] == b"\x55\x8b\xec" or self.code[o - 1] in (0xC3, 0xCC, 0x90)
                or self.code[o - 3] == 0xC2 and not self.code[o - 1])

    def discover(self):
        """Every instruction reachable from the entry point, from calls, and from what looks like a function's address
        in the data or an instruction (a wrong guess only adds code nobody runs)."""
        todo = [self.entry]
        self.functions.add(self.entry)
        for va, _, offset, size in self.sections[1:]:
            for o in range(offset, offset + size - 3, 4):
                v = struct.unpack_from("<I", self.data, o)[0]
                if self.starts(v):
                    self.functions.add(v)
                    todo.append(v)
        while todo:
            a = todo.pop()
            while self.inside(a) and a not in self.insns:
                i = next(self.md.disasm(self.code[a - self.text:a - self.text + 16], a, 1), None)
                self.insns[a] = i
                if i is None:
                    break
                branch = i.mnemonic[0] == "j" or i.mnemonic.startswith("loop")
                for op in i.operands:
                    if op.type == X86_OP_IMM and self.inside(v := op.imm & 0xFFFFFFFF):
                        if i.mnemonic == "call" or not branch and self.starts(v):
                            self.functions.add(v)
                            todo.append(v)
                        elif branch:
                            todo.append(v)
                if i.mnemonic == "jmp" and (op := i.operands[0]).type == X86_OP_MEM and op.mem.index:
                    # a switch; memcpy's tables are indexed backwards from their end too
                    table = op.mem.disp & 0xFFFFFFFF
                    targets, p = set(), table
                    if not self.inside(self.word(p)):  # (memcpy's has no entry 0: it never jumps by it)
                        p += 4
                    while self.inside(v := self.word(p)):
                        targets.add(v)
                        p += 4
                    p = table - 4
                    while self.inside(v := self.word(p)):
                        targets.add(v)
                        p -= 4
                    self.tables[a] = targets
                    todo += targets
                if i.mnemonic in ("ret", "jmp"):
                    break
                a += i.size


class Function:
    def __init__(self, program, entry):
        self.p, self.entry, self.used, self.labels = program, entry, {"esp"}, set()

    def reg(self, name):
        self.used.add(WORDS.get(name) or LOW.get(name) or HIGH.get(name) or name)
        if name in REGS:
            return name
        if name in WORDS:
            return f"(u16){WORDS[name]}"
        if name in LOW:
            return f"(u8){LOW[name]}"
        if name in HIGH:
            return f"(u8)({HIGH[name]}>>8)"
        raise NotImplementedError(name)

    def address(self, i, op):
        m = op.mem
        parts = [f"0x{m.disp & 0xFFFFFFFF:x}u"]
        if m.base:
            parts.append(self.reg(i.reg_name(m.base)))
        if m.index:
            parts.append(f"{self.reg(i.reg_name(m.index))}*{m.scale}u")
        if m.segment:
            if i.reg_name(m.segment) != "fs":
                raise NotImplementedError("segment")
            parts.append("TIB")
        return "(u32)(" + "+".join(parts) + ")"

    def get(self, i, op):
        if op.type == X86_OP_REG:
            return "(" + self.reg(i.reg_name(op.reg)) + ")"
        if op.type == X86_OP_IMM:
            return f"0x{op.imm & ((1 << 8 * op.size) - 1):x}u"
        return f"M{8 * op.size}({self.address(i, op)})"

    def put(self, i, op, value):
        if op.type == X86_OP_MEM:
            return f"M{8 * op.size}({self.address(i, op)})={value};"
        name = i.reg_name(op.reg)
        self.reg(name)
        if name in REGS:
            return f"{name}={value};"
        if name in WORDS:
            r = WORDS[name]
            return f"{r}=({r}&0xffff0000u)|(u16)({value});"
        if name in LOW:
            r = LOW[name]
            return f"{r}=({r}&0xffffff00u)|(u8)({value});"
        r = HIGH[name]
        return f"{r}=({r}&0xffff00ffu)|((u32)(u8)({value})<<8);"

    def jump(self, target):
        if target == self.entry or target in self.body and target not in self.p.functions:
            self.labels.add(target)
            return f"goto L{target:x};"
        return f"SPILL f{target:x}(); return;"

    def switch(self, a):
        cases = "".join(f"case 0x{t:x}u: {self.jump(t)}\n" for t in sorted(self.p.tables[a]))
        return cases

    def blocks(self):
        """The instructions of this function: what its entry reaches without calling, up to other functions."""
        p, self.body, todo = self.p, set(), [self.entry]
        while todo:
            a = todo.pop()
            while a not in self.body and (a == self.entry or a not in p.functions) and p.inside(a):
                self.body.add(a)
                i = p.insns.get(a)
                if i is None or i.mnemonic == "ret":
                    break
                if i.mnemonic[0] == "j" or i.mnemonic.startswith("loop"):
                    if i.operands[0].type == X86_OP_IMM:
                        todo.append(i.operands[0].imm & 0xFFFFFFFF)
                    todo += p.tables.get(a, ())
                    if i.mnemonic == "jmp":
                        break
                a += i.size

    def translate(self, unknown):
        self.blocks()
        lines = []
        for a in sorted(self.body):
            i = self.p.insns.get(a)
            try:
                text = self.one(i) if i is not None else "TRAP(0x%xu);" % a
            except NotImplementedError:
                unknown[f"{i.mnemonic} {i.op_str}"] = unknown.get(f"{i.mnemonic} {i.op_str}", 0) + 1
                text = f"TRAP(0x{a:x}u);"
            lines.append((a, text))
            if i is not None and i.mnemonic not in ("ret", "jmp"):
                follow = a + i.size
                if follow not in self.body or follow in self.p.functions:  # runs on into another function
                    text = self.jump(follow) if self.p.inside(follow) else "TRAP(0);"
                    lines[-1] = (a, lines[-1][1] + " " + text)
                elif (at := follow) in self.body:
                    # (sorted order keeps it next, unless instructions overlap)
                    lines[-1] = (a, lines[-1][1], at)
        used = [r for r in REGS if r in self.used]
        out = [f"void f{self.entry:x}(void){{",
               "u32 " + ",".join(f"{r}=cpu.{r}" for r in used) + "; u32 cf=0,of=0,zf=0,sf=0,pr=0; (void)pr;",
               "#define SPILL " + "".join(f"cpu.{r}={r};" for r in used),
               "#define RELOAD " + "".join(f"{r}=cpu.{r};" for r in used)]
        for n, line in enumerate(lines):
            if len(line) == 3 and (n + 1 == len(lines) or lines[n + 1][0] != line[2]):
                self.labels.add(line[2])
                lines[n] = (line[0], line[1] + f" goto L{line[2]:x};")
        if lines[0][0] != self.entry:
            self.labels.add(self.entry)
            out.append(f"goto L{self.entry:x};")
        for line in lines:
            out.append((f"L{line[0]:x}:; " if line[0] in self.labels else "") + line[1])
        out.append("TRAP(1);}\n#undef SPILL\n#undef RELOAD")
        return "\n".join(out)

    def one(self, i):
        m, ops = i.mnemonic, i.operands
        prefix, _, bare = m.rpartition(" ")
        if bare[:4] in ("movs", "stos", "scas", "cmps", "lods") and bare[4:] in ("b", "w", "d"):
            return self.string(prefix, bare[:4], {"b": 8, "w": 16, "d": 32}[bare[4:]])
        if m[0] == "f" or m == "wait":
            return self.fpu(i, m, ops)
        n = 8 * ops[0].size if ops else 32
        if m == "mov":
            return self.put(i, ops[0], self.get(i, ops[1]))
        if m == "lea":
            return self.put(i, ops[0], self.address(i, ops[1]))
        if m in ("movsx", "movzx"):
            cast = "s" if m == "movsx" else "u"
            return self.put(i, ops[0], f"(u32)({cast}{8 * ops[1].size}){self.get(i, ops[1])}")
        if m == "push":
            if n != 32:
                raise NotImplementedError
            v = self.get(i, ops[0]) if ops[0].type != X86_OP_IMM else f"0x{ops[0].imm & 0xFFFFFFFF:x}u"
            return f"{{u32 t={v}; esp-=4; M32(esp)=t;}}"
        if m == "pop":
            if n != 32:
                raise NotImplementedError
            return f"{{u32 t=M32(esp); esp+=4; {self.put(i, ops[0], 't')}}}"
        if m == "call":
            back = f"0x{i.address + i.size:x}u"
            if ops[0].type == X86_OP_IMM:
                target = ops[0].imm & 0xFFFFFFFF
                if not self.p.inside(target):
                    raise NotImplementedError
                return f"esp-=4; M32(esp)={back}; SPILL f{target:x}(); RELOAD"
            return f"{{u32 t={self.get(i, ops[0])}; esp-=4; M32(esp)={back}; SPILL indirect(t); RELOAD}}"
        if m == "ret":
            extra = ops[0].imm if ops else 0
            return f"esp+={4 + extra}; SPILL return;"
        if m == "jmp":
            if ops[0].type == X86_OP_IMM:
                target = ops[0].imm & 0xFFFFFFFF
                if not self.p.inside(target):
                    raise NotImplementedError
                return self.jump(target)
            if i.address in self.p.tables:
                return (f"{{u32 t={self.get(i, ops[0])}; switch(t){{\n{self.switch(i.address)}"
                        f"default: TRAP(0x{i.address:x}u);}}}}")
            if ops[0].type == X86_OP_MEM and ops[0].mem.base:
                raise NotImplementedError  # longjmp
            return f"{{u32 t={self.get(i, ops[0])}; SPILL indirect(t); return;}}"
        if m == "jecxz":
            self.used.add("ecx")
            return f"if(!ecx){{{self.jump(ops[0].imm & 0xFFFFFFFF)}}}"
        if m[0] == "j" and m[1:] in CONDITIONS:
            return f"if({CONDITIONS[m[1:]]}){{{self.jump(ops[0].imm & 0xFFFFFFFF)}}}"
        if m.startswith("set") and m[3:] in CONDITIONS:
            return self.put(i, ops[0], f"({CONDITIONS[m[3:]]})")
        if m in ("add", "sub", "cmp", "and", "test", "or", "xor", "adc", "sbb"):
            same = ops[0].type == ops[1].type == X86_OP_REG and ops[0].reg == ops[1].reg
            name = {"cmp": "sub", "test": "and"}.get(m, m)
            a, b = self.get(i, ops[0]), self.get(i, ops[1])
            if m == "xor" and same:
                a = b = "0u"
            keep = "" if m in ("cmp", "test") else self.put(i, ops[0], "r")
            return f"{{u{n} a={a},b={b},r; {name.upper()}({n}); {keep}}}"
        if m in ("inc", "dec", "neg"):
            return f"{{u{n} a={self.get(i, ops[0])},r; {m.upper()}({n}); {self.put(i, ops[0], 'r')}}}"
        if m == "not":
            return self.put(i, ops[0], f"(u{n})~{self.get(i, ops[0])}")
        if m in ("shl", "sal", "shr", "sar", "rol", "ror", "rcr"):
            count = self.get(i, ops[1]) if len(ops) > 1 else "1u"
            name = "SHL" if m == "sal" else m.upper()
            return f"{{u32 c={count}&31u; if(c){{u{n} a={self.get(i, ops[0])},r; {name}({n}); {self.put(i, ops[0], 'r')}}}}}"
        if m in ("shld", "shrd") and n == 32:
            return (f"{{u32 c={self.get(i, ops[2])}&31u; if(c){{u32 a={self.get(i, ops[0])},b={self.get(i, ops[1])},r; "
                    f"{m.upper()}(32); {self.put(i, ops[0], 'r')}}}}}")
        if m == "xchg":
            if ops[0].type == X86_OP_MEM:
                ops = ops[::-1]
            return (f"{{u{n} a={self.get(i, ops[0])},b={self.get(i, ops[1])}; {self.put(i, ops[1], 'a')} "
                    f"{self.put(i, ops[0], 'b')}}}")
        if m == "cdq":
            self.used |= {"eax", "edx"}
            return "edx=(u32)((s32)eax>>31);"
        if m == "cwde":
            self.used.add("eax")
            return "eax=(u32)(s32)(s16)eax;"
        if m == "imul" and len(ops) > 1:
            a, b = (ops[0], ops[1]) if len(ops) == 2 else (ops[1], ops[2])
            return (f"{{s64 t=(s64)(s{n}){self.get(i, a)}*(s{n}){self.get(i, b)}; cf=of=t!=(s{n})t; "
                    f"{self.put(i, ops[0], f'(u{n})t')}}}")
        if m in ("mul", "imul", "div", "idiv") and n == 32:
            self.used |= {"eax", "edx"}
            return f"{{u32 b={self.get(i, ops[0])}; {m.upper()}32(0x{i.address:x}u);}}"
        if m == "leave":
            self.used.add("ebp")
            return "esp=ebp; ebp=M32(esp); esp+=4;"
        if m in ("cld", "std"):
            return f"cpu.back={int(m == 'std')};"
        if m in ("clc", "stc"):
            return f"cf={int(m == 'stc')};"
        if m == "sahf":
            self.used.add("eax")
            return "{u32 h=eax>>8; sf=(h>>7)&1; zf=(h>>6)&1; pr=(h&4)?0:1; cf=h&1;}"
        if m == "nop":
            return ";"
        raise NotImplementedError

    def string(self, prefix, what, n):
        self.used |= {"edi", "ecx"} | ({"esi"} if what in ("movs", "cmps", "lods") else set()) | (
            {"eax"} if what in ("stos", "scas", "lods") else set())
        return f"{what.upper()}({n},{ {'': 0, 'rep': 1, 'repe': 1, 'repne': 2}[prefix]});"

    def fpu(self, i, m, ops):
        def value(op):
            if op.type == X86_OP_REG:
                return f"ST({i.reg_name(op.reg)[3:-1] or 0})"
            return f"load_f{8 * op.size}({self.address(i, op)})"

        def integer(op):
            return f"(double)(s{8 * op.size})M{8 * op.size}({self.address(i, op)})"

        if m in ("wait", "fninit", "fnclex"):
            return ";"
        if m == "fld":
            if ops[0].type == X86_OP_MEM and ops[0].size not in (4, 8):
                raise NotImplementedError
            return f"{{double v={value(ops[0])}; PUSH(v);}}"
        if m == "fild":
            return f"{{double v={integer(ops[0])}; PUSH(v);}}"
        if m in ("fld1", "fldz"):
            return f"PUSH({float(m == 'fld1')});"
        if m in ("fst", "fstp"):
            op = ops[0]
            pop = "POP();" if m == "fstp" else ""
            if op.type == X86_OP_REG:
                return f"{value(op)}=ST(0);{pop}"
            if op.size not in (4, 8):
                raise NotImplementedError
            return f"store_f{8 * op.size}({self.address(i, op)},ST(0));{pop}"
        if m in ("fist", "fistp"):
            n = 8 * ops[0].size
            return f"M{n}({self.address(i, ops[0])})=(u{n})to_int(ST(0),{n});" + ("POP();" if m == "fistp" else "")
        if m == "fldcw":
            return f"cpu.cw=M16({self.address(i, ops[0])});"
        if m == "fnstcw":
            return f"M16({self.address(i, ops[0])})=cpu.cw;"
        if m == "fnstsw" and ops[0].type == X86_OP_REG:
            self.used.add("eax")
            return "eax=(eax&0xffff0000u)|status();"
        if m == "fchs":
            return "ST(0)=-ST(0);"
        if m == "fabs":
            return "ST(0)=__builtin_fabs(ST(0));"
        if m == "fxch":
            other = value(ops[0]) if ops else "ST(1)"
            return f"{{double v=ST(0); ST(0)={other}; {other}=v;}}"
        if m in ("fcom", "fcomp", "fcompp", "fucom", "fucomp", "fucompp"):
            pops = m.count("p")
            other = "ST(1)" if not ops else value(ops[-1])
            return f"compare({other});" + "POP();" * pops
        whole = m[1] == "i"
        core = m[2:] if whole else m[1:]
        pop = core.endswith("p")
        core = core[:-1] if pop else core
        if core not in ("add", "sub", "subr", "mul", "div", "divr"):
            raise NotImplementedError
        sign = {"add": "+", "sub": "-", "mul": "*", "div": "/"}[core[:3]]
        if ops and ops[0].type == X86_OP_MEM:
            to, a, b = "ST(0)", "ST(0)", integer(ops[0]) if whole else value(ops[0])
        else:
            to = value(ops[0]) if ops else "ST(1)"
            a, b = to, "ST(0)" if pop or len(ops) == 2 and i.reg_name(ops[1].reg) == "st(0)" else value(ops[-1])
            if not pop and len(ops) == 1:
                to = a = "ST(0)"
        if core.endswith("r"):
            a, b = b, a
        return f"{to}={a}{sign}{b};" + ("POP();" if pop else "")


def main(path, out, parts=12):
    p = Program(path)
    p.discover()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    # what a function jumps on into, or jumps to outside itself, is a function too
    unknown, texts = {}, {}
    todo = sorted(p.functions)
    while todo:
        entry = todo.pop()
        if entry not in texts:
            texts[entry] = Function(p, entry).translate(unknown)
    names = sorted(texts)
    declared = "\n".join(f"void f{a:x}(void);" for a in names)
    (out / "functions.h").write_text(declared + "\n")
    chunks = [[] for _ in range(int(parts))]
    sizes = [0] * len(chunks)
    for a in sorted(names, key=lambda a: -len(texts[a])):
        k = sizes.index(min(sizes))
        chunks[k].append(texts[a])
        sizes[k] += len(texts[a])
    for k, chunk in enumerate(chunks):
        (out / f"part{k}.c").write_text('#include "runtime.h"\n#include "functions.h"\n' + "\n".join(chunk) + "\n")
    digest = 0xCBF29CE484222325
    for (word,) in struct.iter_unpack("<I", p.data[:len(p.data) & ~3]):
        digest = ((digest ^ word) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    (out / "table.c").write_text(
        '#include "runtime.h"\n#include "functions.h"\n'
        + "const struct function functions[]={" + ",\n".join(f"{{0x{a:x}u,f{a:x}}}" for a in names) + "};\n"
        + f"const u32 function_count={len(names)};\n"
        + "const struct section sections[]={" + ",".join(
            "{0x%xu,0x%xu,0x%xu,0x%xu}" % s for s in p.sections) + "};\n"
        + f"const u32 section_count={len(p.sections)}, entry_point=0x{p.entry:x}u, program_size={len(p.data)}u;\n"
        + f"const u64 program_digest=0x{digest:x}ull;\n"
        + "".join(f"void api_{n}(void);\n" for _, n in p.imports)
        + "const struct import imports[]={" + ",".join(f'{{0x{a:x}u,"{n}",api_{n}}}' for a, n in p.imports) + "};\n"
        + f"const u32 import_count={len(p.imports)};\n")
    print(f"{Path(path).name}: {len(names)} functions, {len(p.insns)} instructions, {len(p.imports)} imports; "
          f"not translated: {unknown}")


if __name__ == "__main__":
    main(*sys.argv[1:])
