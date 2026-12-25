---
title: effect object update spilled argument and doubled call
kind: function
compiler: IDO 7.1 -O2, IDO 5.3 -O2
evidence: verified
date: 2026-12-25
---

A 371-instruction N64 per-frame update of an effect object: it copies a frame matrix, switches on the object's kind
and effect, spawns further effects, rotates a step vector and tests for contact and ground height. Profile ido-7.1
`-O2 -mips2 -G 0 -non_shared -Xcpluscomm`; ido-5.3 gives the same bytes. m2c's draft scores 13472, the source below 0
(the matching skill's judge, both compilers).

What each edit was for, in the target's terms:

- A lost second argument. The target loads `lw $a1, 0x40($sp)` before the `beq` to a `case` arm and sets only `$a0`
  before the arm's `jal`. The callee's matched C had one parameter, because it only hands `$a1` on to its own call.
  Passing the address restores the instruction (647 to 349).
- A call's result inside a product is the first operand (`mul.s $ft3, $fv0, $ft2`); kept in a local first, the product
  follows the source, `scale * root` (10 a product).
- `(x - f(..)) <= 0.0f` is compiled as `x <= f(..)` with no `sub.s`. A local for the difference keeps
  `sub.s` and the comparison with zero (349 to 97).
- `12.0f + f() * 2.0f`: a product with the literal `2.0f` becomes `add.s $f, $fv0, $fv0`. The target has `mul.s`,
  which `f() * 2` (an integer constant) keeps. The constant is the sum's first operand only when the sum is
  accumulated: `r = f(); v = 12.0f; v += r * 2;` (0). `v = 12.0f; v += f() * 2;` scores 70, `r = f() * 2; 12.0f + r` 75.
- `p->x += y` adds the field first, `p->x = p->x + y` does not always (50 in register rows for six updates).
- Two `switch`es on the effect, one of them with an empty second case: the target still tests that constant.
- The frame: a 4x4 matrix and four `f32[3]` vectors where m2c shows scalars, and no local for a value only kept in a
  register. Every declared scalar has a word of the frame, so the frame rows go only when the last extra one does.

The decomp-repair rules from pull request 5828 carry these edits; with them a proof from m2c's untouched draft reaches 0.
