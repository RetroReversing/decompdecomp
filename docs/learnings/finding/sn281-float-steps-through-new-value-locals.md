---
title: SN GCC 2.8.1: add.s into a scratch register then mov.s into the saved one is a new value read by both stores
kind: finding
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-26
---

Two N64 functions of one game under SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64` (the
second with `-ffast-math`).

**Three loop values stepped together and converted.** A ribbon drawer (332 instructions, a loop) keeps red, green and blue
in saved float registers, and the target steps them with `add.s $f0, $f22, $f28; mov.s $f22, $f0`, where
`red += dr; green += dg; blue += db; r = red; g = green; b = blue;` adds into `$f22` itself. Scores are the isolated judge's:

| spelling of the three steps | score |
| :-- | --: |
| `r = (red += dr); ..`, or `r = red = red + dr; ..` | 3236 |
| new values in locals, `red = nr; r = red; ..` | 2217 |
| new values in locals, `r = nr; ..` in one group and `red = nr; ..` after it | 2242 |
| new values in locals, `red = nr; r = nr; green = ng; g = ng; ..` | 0 |
| the same with each pair the other way round, `r = nr; red = nr; ..` | 0 |

So both stores of a pair read the new value, and the pairs are not regrouped.

**A record member stepped twice.** `v.y += 127.0f; v.x += 2.0f; v.z += 2.0f; v.y += 150.0f;` stores `v.y` twice, because the
neighbours are loaded from the same record between the two stores; the target has one `swc1` for it. With the value
between the steps in a local, `y = v.y + 127.0f; ..; v.y = y + 150.0f;`: 255 -> 0. The other orders of the four `+=` gave 160 to 255.

Library: `stepped_triple_new_value_locals` and `record_member_stepped_twice_local` (decomp-repair #6761). The app judged both
functions 0. One function each, so the rules are verified on one case and the reason in the compiler was not traced.

Also from the first function: a 16-byte hole at the bottom of the locals with one word used in it (`sw $v1, 0x30($sp)`, read back
as `lbu 0x33($sp)`) was a four-word record declared first; as a plain `u32` read through its address the word goes to
the end of the frame.
