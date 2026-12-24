---
title: a store both arms end with was written once after the if
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: an 87-instruction N64 menu-entry builder,
sn-n64-281 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. Both arms of an `if`/`else` call a printf-like
function on `base + off` and then store `base + off` to the same record. The target computes `base + off` straight into
`$a0` for the call and again into `$v0` for one `sw` after the join; m2c's draft stored in each arm through a
temporary, which keeps the address in one more callee-saved register.

The source change, and the measured result before and after (scores, the judge used): from the saved best (561), the
two arm stores replaced by one `*entry = base + off;` after the `if` gave 185, and decomprepair `fence_strip` then
gave 0 (app judge and `fast_judge`). The rule is decomp-repair `arm_temp_store_hoisted_after_if` (#5305). The typed
form the match was found in: subscripts, both loops as `for (;;) { if (i < n) { ...; i++; continue; } break; }`, the
second loop with its own counter, and the two record pointers as block locals, name record first (with the other order
two saved registers swap, score 155; with one shared counter, 75).

Failed experiments that would otherwise be repeated: in a `goto` loop with hand-stepped cursors, spellings of the
store (`(s32)menu + off`, `off + menu`, `&menu[off]`, a temporary for the nested call's result) all scored 3305 while
the store stayed in the arms. A plain `for` loop is rotated and hoists the count's `lui`, unlike the target.

What is controlled evidence and what is one function: one function.
