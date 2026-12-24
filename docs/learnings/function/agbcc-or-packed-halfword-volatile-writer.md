---
title: a packed control-word writer needs halfword parameters and a volatile destination
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

A leaf that ORs many parameters into one halfword and stores it. The draft typed every parameter as a word and the
destination as a plain `u16 *`: the prologue did not save the high registers the target uses, and the score was 2606.

All parameters declared `u16` together (2606 -> 200, app's isolated judge): the prologue, the stack loads and the OR
order then agree. Only the zero-extension before the `strh` is missing. A `volatile u16 *` destination keeps it
(200 -> 0); accepted by the app.

Do not repeat: a `u16` or word local holding the OR, an explicit `(u16)` cast, or an inline `u16` pack function all
stay at 200 with a plain pointer, because the halfword store absorbs the extension. With `volatile` but word
parameters it stays at 2606.

One function. The rules `or_packed_halfword_parameters_u16` and `halfword_store_volatile_pointer_parameter`
(RetroReversing/decomp-repair#5527) reproduce both steps from the draft.
