---
title: SN 2.8.1 - a zero local held in a saved register from the function's start was set twice, and a scalar store left in the jal's slot is a record member
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-25
---

What the function looked like and the exact compiler and flags: a 168-instruction N64 screen start, SN GCC 2.8.1
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. It appends a node to a list (inlined C++), clears a few
members, checks the controller pak and opens one of two menus. 69 attempts had stopped at 2278.

    move $s3, $zero          # among the list code's instructions, before the first call
    move $s0, $s3            # failed = 0
    move $a1, $s3            # f(pak, 0), twice
    beqz $s0, ...            # if (failed)
    move $a0, $s3            #     g(0, 1, 1)

The source change, and the measured result before and after (the app's judge; each step on the last):

| step | score |
| --- | --- |
| typed C++ from the target, with the list class of `sn281-inlined-list-code-is-cplusplus-write-the-class.md` (`end()` returns the global list pointer) | 3204 |
| the 0/1 tests as `static inline` predicates | 1254 |
| the menu's `c ? A : B` argument in a local first | 734 |
| the global stored last before the call as a record's member (`G.m0 = 1;` for `G = 1;`) | 354 |
| `s32 slot = 0;` after the list append, and a second set of it that never runs (`if (failed > 1) slot = 0;`) | 0 |

What decides each of the last two:

- **The member store.** The target leaves `sw $v0, %lo(G)` in the `jal`'s delay slot, behind stores of `p->a = 0`. sched.c lets
  a store to a fixed-address scalar pass a member store at a varying address (MEM_IN_STRUCT_P), so `G = 1;` rises. A member
  store may conflict and stays last. A one-member record is enough.
- **The second set.** All uses of the 0 in its own block are literals that `reload_cse_regs` turns into `$s3`; the one real use is
  behind a label. With one set the register is equivalent to the constant (local-alloc: two references, so no
  register), and with more references `birthing_insn_p` (REG_N_SETS == 1) launches the set at the end of its block. Both go when the
  set count is 2 after combine. flow recounts it, so a dead second set doesn't count; combine lowers it for each `x = call();
  if (x)` it folds, so reusing the local for later results doesn't either. A set under a test that combine folds from known bits
  (`failed` is 0 or 1, so `failed > 1` is never true) does: its arm is only removed after reload.

Failed experiments that would otherwise be repeated:

- `do { } while (0)` round the append, the clears, the checks or the call: 265 to 1563; a never-entered loop: 685 to 1480;
  `-fno-rerun-cse-after-loop`: 354 to 1350.
- The local reused for the result of one or several later calls: 310. `slot = (s16) slot`, `slot &= 3`, `!!slot` in the failing arm:
  105 (the extra references put it before the pak pointer in the allocation order).
- `union { s32 n; } s = { 0 };`: 310, or 120 with the pak's address in an earlier local (the CLOBBER counts as a set, but keeps the
  register's save behind it). A `union { s32; f32; }` set as `s.f = 0.0f`: 15 (a SUBREG destination is no birth either, but `0.0` is
  not the `0` that reload_cse_regs looks for).
- Ctor or setter methods on a one-word class: 1603 (the object stays in the frame).

What is controlled evidence and what is one function: one function; the pass behaviour was read in its `-da` dumps. The never-true
test is scaffolding: the original's second set is not known. decomp-repair rules
`scalar_extern_store_after_members_record` (734 -> 354, 245 -> 0) and `flag_guarded_constant_second_set` (354 -> 0), and
`flag_guarded_set_as_condition_value` for the menu's `(a || b) && c` flag (written `F = 0; if (..) { F = 1; }` the exact source is 945;
as `F = (a || b) && c;` or an inline predicate it is 0).
