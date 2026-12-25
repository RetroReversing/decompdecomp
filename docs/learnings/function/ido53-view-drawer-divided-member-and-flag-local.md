---
title: IDO 5.3 -O2: a quotient of a record's member, not of the local just set from it, stays ahead of the next test; a flag local fills the frame's hole (4723 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 427-instruction N64 function (`aero-fighters-assaul` `func_80205FA0`) that draws one view: fifteen two-word display-list packets
through a global cursor, then two dozen calls. With the fade near one value it sets the view's box twice, first scaled, and
draws in two depth ranges. The best was 4723, an m2c draft under the project's ido-7.1. The exact source scores 620 there.

The source change, and the measured result before and after (scores, `fast_judge` under ido-5.3, then the app's verdict):

Typed from the target: `{ GfxCmd *g = G++; g->w0 = A; g->w1 = B; }` a packet, the view and the terrain as records, six
floats copied from the record into locals, `|0.996f - fade| < 0.0001f` as a conditional expression. That gave 3237. Then

| `scale = .. / (.. * 50.0f);`, with `z1 = view->z1; y1 = view->y1;` just before | score |
|---|---|
| `z1 / (y1 * 50.0f)` | 3237 |
| `view->z1 / (view->y1 * 50.0f)` | 2513 |
| `z1 / (view->y1 * 50.0f)` | 2317 |
| `view->z1 / (y1 * 50.0f)` | 27 |

The target has the `div.s` before the test of the next value (`c.lt.s`), in the block that loads the floats. From the two
locals, IDO moved the division past the test, to the call that uses it, and gave the registers to other floats.

The last 27 were stack rows: two one-word holes, one above the six floats and one below. The test's result in a word local,
`near = (..) ? 1 : 0; if (near && terrain != NULL)`, fills one and `scale` the other, either way round (0). Two unnamed pads in
the same places were worse (50), so the holes were real locals.

Failed experiments that would otherwise be repeated:

- With both operands locals: `scale` set after the test, in two steps, with `/=`, with an integer 50, the product's operands
  exchanged, the test turned round: 3237 to 3402, no instruction moved. A double 50.0: 3670.
- The next value as a conditional expression or set in both arms: 3481.

What is controlled evidence and what is one function:

One function. The four spellings differ in nothing else, so the member read is what decides here; why IDO moves the one and not the other
was not read from the optimiser. m2c's draft reaches 0 by library steps (4930 -> 2615 -> 1352 -> 70 -> 39 -> 0, `prove_chain.py` in five stages);
decomp-repair #6111 has the three that were missing. There the first step, `m2c_float_member_temp_reread`, is the same finding.
