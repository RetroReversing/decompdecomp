---
title: "A move into $a1 from $v0 in the jal delay slot, where the parameter was already in $a1, is a static inline helper with an early return"
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

**Function.** A 32-instruction N64 function (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`) that uses its second argument
as a pointer when it is negative and looks it up with a call otherwise. The target copies the argument to `$v0`, tests
it, and fills the `jal` delay slot with `move $a1, $v0`. Drafts got a `nop` there, since the argument is still in `$a1`.

**Change.** `static inline u8 *name(Vm *vm, s32 id) { if (id < 0) return (u8 *) id; return lookup(vm->table, id); }`,
called once. The helper's parameter is the copy.

**Measured (decompdecomp's standalone judge; the match confirmed by the app).** 210 -> 0.

**Failed before.** Earlier agents' notes list 26 tries over three attempts, with locals: a second local, a pointer local, passing
the copy, chained assignment, `if`/`else`; GCC folds the copy every time. The repair library's own families stopped at
15, and only by adding an unused float parameter to the signature.

**Evidence.** One function. Rule in decomp-repair: `kept_or_looked_up_value_inline_helper`.
