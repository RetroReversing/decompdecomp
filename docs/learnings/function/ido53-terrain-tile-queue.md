---
title: IDO 5.3 -O2, a float difference compared with zero is `a + -b`, and a float read as a record member is coloured otherwise than one through a cast
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 391-instruction N64 pass that queues the terrain tiles in view: float slopes of a polygon's edges kept in four frame
tables, a grid walk with early exits, a loop of `getWrappedCellNeighbor` masks, a record appended to a global table.
The
project's default is ido-7.1; the same source is 0 with ido-5.3 and 620 with ido-7.1.

The source change, and the measured result before and after (scores, the judge used):

From m2c's untouched draft, 11563 (the session's fast judge, ido-5.3), to 0. The steps worth knowing:

- `sub.s $f10, ..; c.lt.s $f18, $f10` with `$f18` zero is `(a + -b) > 0.0f`. IDO folds `(a - b) > 0.0f` to
  `c.lt.s b, a`, through a local as well (11323 -> 10323).
- Frame tables m2c shows as four scalars with cursors are arrays walked by one `for` (11558 -> 11323), and its `goto`
  loop with the cursors is `for .. if (m == 0) break;` (8852 -> 8214).
- `flags = m & ~both; if (m) {..}` computes the flag before the test (7502 -> 6779), and two quotients passed in a
  loop are locals set before it (6584 -> 5763).
- Every float `M2C_FIELD(p, f32 *, K)` read as a member (a real record, or one float in a record at `p + K`):
  456 -> 69. Converting every one scores the same as converting the ones that matter.
- An `extern M2C_UNK T` reached by a byte offset is scaled by four again; `extern char T[]` (1226 -> 920).
- Homes: every local takes a word in declaration order, used or not. Three register halfwords declared under the frame's
  own halfword take one word there and two anywhere else (4 -> 0).

Failed experiments that would otherwise be repeated:

The comparison with zero as `0`, `0.0`, operands turned round, a cast, a product by 1.0f or a local: all fold to the
direct compare under ido-5.3, ido-7.1 and ido-7.1-ncc at -O2. -O1 does not fold. Naming the member reads (`x = p->x`)
to share them costs up to 2800: the bounds' temporaries alone were 5078 -> 2231.

What is controlled evidence and what is one function:

The fold of `(a - b) > 0` is controlled (snippets under the three compilers). The members' colouring, the halfword
packing and the quotient locals are measured on this one function by changing only that; the reason given for the
members (uopt numbers a dereferenced cast's address arithmetic, and not a member's) is a hypothesis, not read in the
compiler.

Every step but one is a decomprepair rule (the draft goes to 0 with them); the one left is a float constant m2c names
as an extern (`2140143616.0f` here), whose value has to be read from the game's data.
