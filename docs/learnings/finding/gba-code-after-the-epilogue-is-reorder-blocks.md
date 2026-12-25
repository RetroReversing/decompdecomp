---
title: Code after a GBA function's epilogue means GCC 2.96 with -freorder-blocks, at -O1 or -O2
kind: finding
compiler: camelot-gcc (GCC 2.96) -O1 -mthumb -mthumb-interwork -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 21-instruction range check whose epilogue is in
the middle. `cmp r5, r4; bls ONE; ZERO: movs r0, #0; END: pop {r4, r5}; pop {r1}; bx r1; ONE: movs r0, #1; b END`. The
saved best was 850 under `camelot-gcc -O2`, with `movs r3, #0` before each compare and one epilogue at the end.

The rule: only `-freorder-blocks` moves a block past the return, and GCC 2.96 leaves it off at every `-O` level, so no
level alone gets there. Try it at `-O1` as well as `-O2`: `ifcvt.c` (`find_if_case_1`, `find_if_case_2`) gives up on a block
with more instructions than `BRANCH_COST`, which `config/arm/arm.h` sets for Thumb to `optimize > 1 ? 1 : 0`. At `-O2` the
`return 1` arm becomes a `movs r0, #1` above the compare; at `-O1` both arms stay.

The source change, and the measured result before and after (scores, the judge used): none was needed. In the isolated
judge, once the target was trimmed (below), m2c's form with one result local and the form with early returns are both 0
at `-O1 -freorder-blocks`; at `-O2 -freorder-blocks` they are 750 and 470. The app recorded four functions of one game
matched this way: the check, its neighbour with the same body, and the copy of each.

A function that ends in `b` can also hold a halfword that is not its own. These four ended `b END; 0000`: the zeros align
the next function, and the app's splitter leaves them out after a `bx` but kept them here. They cost 100 (`movs r0, r0`
missing) and no C writes them. `split_function` at that halfword's address sets it aside as padding.

Failed experiments that would otherwise be repeated:

- At `-O2 -freorder-blocks`, one `return 0` shared by both tests (`||`, `goto`, or a nested `if` with a trailing
  `return 0`) scored 270 untrimmed, the best at that level, but still had `movs r0, #1` above the compare. At `-O1` the
  nested `if` is wrong (330 untrimmed).
- Adding `-fexpensive-optimizations`, `-fregmove` or `-fschedule-insns2` to the `-O1` flags changed nothing.

What is controlled evidence and what is one function: the flag comparison ran on one function and its three copies are
the same code. The `BRANCH_COST` rule is read in the compiler's source. A 10-instruction function of the same game, `cmp`
on the call's own result, was exact at `-O2 -freorder-blocks`, so that game's level is not settled by this.
