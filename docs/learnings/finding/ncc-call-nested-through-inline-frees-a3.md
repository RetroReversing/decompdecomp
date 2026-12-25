---
title: Nesting a call through an inline wrapper moves the vtable temporary from $v1 to $a3
kind: finding
compiler: IDO 7.1 NCC front end, IDO 5.3 back end -O2
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:
NCC C++ with virtual calls, 1548 instructions, `-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`: the compiler temporary for vtable pointers and inline `this` was in `$v1`, the target's in `$a3`.

The source change, and the measured result before and after (scores, the judge used):
`p = get(K); if (use(p))` written `if (use(wrap()))` with `inline T *wrap(void) { do { return get(K); } while (0); }`: 350 -> 0 (app judge). decomp-repair rule `call_result_nested_through_inline`.

Failed experiments that would otherwise be repeated:
Wrapping the already assigned variable does nothing (copy-propagated); a plain wrapper without `do`/`while` did nothing at the site tried.

What is controlled evidence and what is one function:
One function. In uopt a variable passed straight to a call cannot take `$v1` (read in uopt's `cupcosts`).
