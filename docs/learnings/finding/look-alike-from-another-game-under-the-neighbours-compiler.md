---
title: a look-alike from another game is judged under this game's neighbouring settings, not only the donor's
kind: finding
compiler: SN GCC 2.7.2 -O2; SN GCC 2.8.1 -O2; KMC GCC 2.7.2 -O2
evidence: controlled
date: 2026-12-26
---

The look-alike fit (look-alike-statements-written-from-the-target.md) had donors of the function's own game only. A sequel, a game on the same engine or
the same library routine often has the function matched already, with another compiler. The C carries over; the settings don't have to.

- Donors come from every game of the home through one kept index (`app/donor_library.py`). The similar-code pass had filled its index from a
  cache of 100,000 functions, so with 227,000 matched ones more than half were never in it: a sequel's 98 % twin was missed.
- The donor's C is measured under the function's own settings, those most of the matched functions around it use, and the donor's
  (`app/twin_elsewhere.py`), and fitted under the closest. The donor's must be 1.5 times closer: a matrix routine measured 351 with the donor's KMC GCC
  and 450 with SN GCC 2.8.1, which is what it is matched with.

What the target showed and the C needed, each a test in `tests/test_twin_fit.py`:

- `lui`/`addiu` or `lui`/`lw` pairs with no relocation recorded (a function just split off) are globals, the ones completed in a
  jump's delay slot too.
- A number loaded with `lwc1` or `ldc1` from the constants is read from the target's memory in the target's width: `1.99996` became `1.99996f`.
- `f(buf + 0x420, buf + 0x498)`: GCC keeps the first address in a register and makes the second from it with `addiu`, so no instruction
  holds the second number. Both are read from the call's arguments.
- `sw $v0` after a `jal` the look-alike has without its result is `p->member = f(...)`.
- A saved register (`sw $s0, 0x10($sp)`) and a global's store are both `sw`: they are never one store changed.

Measured with the app's judge on N64 games, functions' own settings removed: 7230, 2995, 5810, 705, 180 and 500 went to 0 (six of eight asked for).
Left: 1733 where the target has one parameter more, which guards the body, and a `% 6 + 7` for a `% 3` (`% 6` is another
multiplier and one more shift), and a scale matrix at 450. Control: 100 matched functions of four games treated as open, 9 exact before and 29 after, 26
closer, none farther, 1.5 s to 2.1 s each. 18 of the 20 new ones had identical code in another game, which the identical-code pass also finds.
PlayStation games were not run (no matched one at hand); homemade C under EE GCC 2.95.2 took the same steps without getting worse.
