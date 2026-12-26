---
title: An inlined matrix product whose first matrix load stands above the previous store took a flat pointer, not rows
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 113-instruction N64 function with two
inlined 3x3 products, the second on a frame matrix. Beside two register rows, one store was out of place: the first
product's last store came three rows early. The target has `lwc1 $f3, 0x38($sp)`; `mul.s`; `swc1 $f6, 8($s2)`, ours the
store first. Only the matrix's first element moves above the store.

Why: a read `m[0]` through `f32 *m` is not marked as part of a structure (`mem:SF` in the combine dump), while `m[1]` to
`m[8]` and every read through `f32 (*m)[3]` are (`mem/s:SF`). sched.c `true_dependence` lets a read at a fixed frame
address that is not in a structure pass a store through a record pointer. So one load above such a store, with the other
elements below it, says the helper's parameter was `f32 *`.

The source change, and the measured result before and after (scores, the judge used): isolated judge, from the saved
best; the clean form is the app's match.

| Edit | score |
|---|---|
| saved best, helper takes `f32 (*m)[3]` | 70 |
| helper takes `f32 *m`, `m[r * 3 + c]`, calls pass `(f32 *) m` | 10 |
| or only `f32 *p = (f32 *) m;` at the helper's head, reads through `p` | 10 |
| either, and `*(s16 *) 0x216C26` as `extern const s16 D_216C26;` | 0 |

decomp-repair rule `inline_helper_matrix_row_parameter_flat` (PR 6343) makes the second form.

Four more bests of the same game (26, 154, 265 and 285 instructions, at 50 to 70) needed no new source shape: their raw
pool reads as ROM literals, then an existing repair. The two larger ones: 60 -> 1560 -> 0 with `block_float_literal_inline`. The
154-instruction one: 50 -> 1000 -> 0 with the loop block's `f32 k = 20.0f;` written at its reads while `f32 step = 72.0f;`
stays a local (both written out: 1947); `block_initialised_float_literal_inline_one` offers that since PR 6347. The smallest: literal, const extern
halfword and `fence_strip`, 70 -> 0. See low-best-on-raw-pool-reads-hides-the-literal-form.md.

Failed experiments that would otherwise be repeated: `*(f32 *) m` for the first element alone, `((f32 *) m)[k]` at each
use and `m[0][k]` all stay at 70. Three locals in the helper, stored last, are far worse (1615).

What is controlled evidence and what is one function: the missing structure mark on one load was read in the dumps of the
two sources; the scheduler rule comes from GCC's public source, not from a trace of SN's build. One function needed the
flat parameter: the other with such a helper (154 instructions) matches with either.
