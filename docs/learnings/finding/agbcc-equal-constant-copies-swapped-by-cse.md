---
title: Two locals set to the same constant come out copied the other way round (cse's REG0/REG1 exchange)
kind: finding
compiler: agbcc_arm -mthumb-interwork -O2
evidence: verified
date: 2026-12-30
---

What it looked like: a 47-instruction Galois-field table builder, `agbcc_arm -mthumb-interwork -O2`, every row right but
two `mov`s before the first loop. The target copies the 1 into the value first and the index from it (`mov ip, r3;
mov r4, ip`, `r4` the index of `strb ip, [r0, r4]`); ours had `mov r4, r3; mov ip, r4`.

The rule, from the pass dumps and gcc_arm/cse.c: of two pseudos set to one constant, the one whose last use is later is
the canonical register of that value (`make_regs_eqv`). When the second set becomes a copy of the first and its
destination is the canonical one, cse exchanges the two insns if the first set is the insn directly before it ("Special
handling for (set REG0 REG1)"). The index outlives the value, so `v = 1; i = 1` in either order gives index first. An
insn between the two sets stops the exchange, but it has to exist during the first cse.

The source change and result (standalone judge, then the app):

    v = 1;                                      v = 1;
    for (i = 1; i < n - 1; i++) {       ->      i = 0;
                                                while (++i < n - 1) {

450 (saved best) -> 10 (typed rewrite with the `for`) -> 0. `i = 0` stands between the sets, the copied loop test folds
`++i` to 1, and `i = 0` is then dead. `i = 0; i++; while (i < n - 1) { ...; i++; }` is exact too.

Failed, so not worth repeating: every order of the three initialisations (5 to 200; `v = 1` before `n = 1 << bits` gives
the right copies but shifts `v`'s register, 5), an unused `mask = n - 1` between the sets (jump deletes it before cse),
declaration order, separate counters for the later loops.

One function; the pass and the condition are read from the compiler's source.
