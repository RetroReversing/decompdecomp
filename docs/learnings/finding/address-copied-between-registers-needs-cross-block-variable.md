---
title: A global's address stored from $v0 and then copied to $a0 is a variable other blocks use
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 144-instruction N64 function whose inlined list insert stores one global object's address to several stack slots and
passes it, with the address of another slot, to a call. SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64`. The rows that stayed different (175):

    target                              ours
    addiu $a1, $sp, 0x48                lui   $a0, %hi(G)
    lui   $v0, %hi(G)                   addiu $a0, $a0, %lo(G)
    addiu $v0, $v0, %lo(G)              sw    $a0, 0x28($sp)
    sw    $v0, 0x28($sp)                addiu $a1, $sp, 0x48
    move  $a0, $v0
    addiu $v0, $s0, 8                   addiu $v0, $s0, 8

Two separate causes, each decided by a pass and not by spelling.

**1. `sw $v0; move $a0, $v0`: two pseudos for one address.** Each of these is needed:

- cse merges a copy of the address into the older register, unless the copy's variable is also used outside the block and
  its last use is later than the older register's (`make_regs_eqv` in cse.c). A block-local `T *p = &G;` can never
  qualify. One function-wide `p`, set to `&G` again before each use, does.
- The first store must use the expression itself (`slot = &G; p = &G;`), so that it keeps the older register.
- sched moves that store below the copy, and then `optimize_reg_copy_1` in local-alloc.c rewrites it to the copy's
  register. A loop note between them stops both: `do { slot = &G; } while (0);`.

**2. `addiu $a1, $sp, 0x48` above the first store.** The slot's address was computed there and copied into the argument
later. combine always folds such a pointer local (`void *a = &slot; ... f(p, a)`) back into the argument copy, so the
`addiu` lands beside the call. It does not look past the end of a basic block. Equal arms round the last store before the
call (`if (q != 0) { s = p; } else { s = p; }`, `q` a pointer already in a saved register) end the block, are merged after
reload, and leave no instruction.

| source | score (isolated judge) |
| --- | --- |
| saved best: block-local `p`, one loop round all the stores and the call | 175 |
| function-wide `p` set again, first store `&G`, no loop note | 410 |
| the same with the loop round the first store only | 60 |
| and the slot's address taken first, with equal arms round the last store | 0 (also the app's judge) |

decomp-repair #5344: `address_local_reset_after_first_store` (175 -> 60), then `call_slot_address_across_equal_arms`
(60 -> 0).

What did not work, on the 60 source unless it says otherwise:

- The pointer local alone, set before or inside the loop: 60, folded back by combine.
- A second use of the pointer (`a[-1] = p`) does keep the `addiu` early, but that store stays `sw $a0, -8($a1)`: 150.
- `volatile` slots with no loop: 796. A volatile first store only: 410.
- Equal arms with no loop round the first store: 681. Equal arms that also set the address: 110, both in `$a0`.
- Before the cause was known, about 2,000 statement orders, inline helpers and slot types all left the 175 rows.

The scores and the exact match are measured. The passes were read in the public GCC 2.8.1 source, which is not SN's own
build, and agree with SN's own `cse`, `combine`, `sched` and `lreg` dumps of these sources. The one-shot loop and the equal
arms are scaffolding: they reproduce where the original's compile had a boundary, not what its source said. The original
is probably C++ (an inlined list template), which may have had its boundaries for another reason.
