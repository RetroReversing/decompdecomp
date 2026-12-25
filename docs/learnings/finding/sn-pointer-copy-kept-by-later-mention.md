---
title: SN GCC keeps a pointer copy (move $a1,$a0; lbu $a0,K($a1)) only when the copy is mentioned again after its block
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-25
---

A 525-instruction N64 announcement formatter (jump tables, string calls). It loads a record pointer from a global table
at its head, tests one member, and at the head of an else arm copies the pointer before reading two bytes through it:
`move $a1, $a0; lbu $a0, 0x19($a1); sltiu $v0, $a0, 7`. Every natural spelling read the bytes from `$a0`.

**The rule** (`make_regs_eqv` in cse.c, read in the source and checked against this function's pass dumps). After
`q = rec;` cse rewrites uses of `q` to `rec`, and the copy goes, unless `q` becomes the class's canonical register.
It does when `q`'s last mention lies after the end of the extended basic block (or its first before the start) and
later than `rec`'s last mention. A dead store counts as a mention: dead sets are deleted after the first cse only when
nothing else uses the register, so one of a variable with other uses is still there for the second cse and flow
removes it later. It leaves no instruction.

The source change: `q = rec;` at the head of the arm, the byte tests through `q`, and `q = table[i];` before a later
call, its value unused. Fast judge (app's own, isolated), everything else exact: neither 2975, the copy alone 2975,
both 0. The app then judged the source byte-identical.

Two more shapes of the same function, each measured by undoing it in the exact source:

- **Two copies leave `lw $v0, G; move $a2, $v0; slti $v0, $a2, 2`.** The global is read through an inline getter into a
  local, which an inline predicate then takes. Reading the global straight into the local: 2955.
- **A two-return getter for a guarded pointer member**, `if (p->m != NULL) return p->m; return NULL;`, gives
  `lw $v0, K($a0); beqz $v0; move $s0, $zero; move $s0, $v0`. `s = NULL; if (p->m != NULL) s = p->m;` written in the
  function: 2975.
- **A bound test through an inline**, `return G >= 6;`, gives `slti; xori 1; beqz`; `if (G >= 6)` in place: 3150.

Failed: the same `q` used by the later member reads instead of the unused store (2890 to 2910, the load moves to `$v1`);
the store placed after the call instead of before it (3820); `q` shared with another pointer of the function
(2905 to 3010); the getter with a result local (3905) or a ternary (4685 to 5635).

The unused store is what this compiler needs, not evidence of the original statement: the source probably had another
later use of the same variable. The mechanism is read from the compiler's source; the measurements are one function.
The library has the shapes as the rules `byte_pair_test_copied_record_kept_alive`, `global_count_plural_through_inlines`,
`loaded_member_two_return_getter` and `threshold_test_inline_predicate` (decomp-repair #5637).
