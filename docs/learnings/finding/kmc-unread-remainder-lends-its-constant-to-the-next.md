---
title: "A remainder nobody reads still moves the next one's constant: the same roll written twice (KMC GCC 2.7.2)"
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

The target calls `guRandom` twice in a row, drops the first result and takes the second one `% 15`, yet the `lui $s0, 0x8888; ori $s0` of
that remainder stands above the first `jal`, in a saved register. A discarded call, `guRandom(); r = guRandom() % 15;`, loads the constant
after the second `jal` in `$v1` (405). The source rolled twice into the same local:

    r = guRandom() % 15;
    r = guRandom() % 15;

cse gives the second remainder the first one's constant register before flow deletes the first remainder's arithmetic (the passes'
order is from the compiler's design, not traced here), so the load stays where the deleted code was, with a life across the call. 0.

The tell: a division constant in `$sN` loaded before a call it has nothing to do with, and used once. In the same function another roll whose
result is dropped has no later remainder to share with; `guRandom();` and `r = guRandom() % 15;` are the same code there.

Case: a 1278-instruction N64 effect routine, a `switch` of four cases that each roll and start sprites through a nine-argument call. The
saved best (103018) was m2c's draft; written once from the target with its matched caller's prototypes and `(G ? a : b)` picks in the
arguments, one call an arm, it was exact at the first compile (func_8002E4F8's entry,
`kmc-effect-spawner-kind-ladder-integer-abs-local`, has the picks). decomp-repair rule `discarded_call_same_remainder_as_next` makes the edit,
on m2c's draft too. One function.
