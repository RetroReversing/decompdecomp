---
title: A sparse switch of random rolls against halfword tables, written with subscripts in a real loop, is exact at once where m2c's goto draft stalls (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-25
---

A 259-instruction N64 function (`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`): it seeds the random
generator from its arguments, then loops: ask an object for a halfword, `switch` on it (five sparse cases, no jump table:
`beq`, `slti`, `beqz`, `beq`, `beq`, `bne`), pick the next value by rolls against halfword tables, tell the object. The six
calls are virtual, through `{s16 delta; s16 index; fn}` entries (`lw; lw; lh $a0, 0x20($v0); lw $v0, 0x24($v0); jalr`).

The saved best stood at 5520 after 50 attempts. Written from the target it was 0 at the first compile (the app's judge), as
C++ with a class of eight virtual methods, and also as C with the entries read by hand:

    p = getPoints(self);
    while (!self->rack->finished()) {
        s16 next = self->rack->standing();
        s16 pins = next;
        switch (next) {
        case 0x7FE0:
            if (roll(1000) < T0[p]) next = 0; else if (roll(1000) < T5[p]) next = 0x200; ...
        }
        self->rack->knock(pins, next, self->out);
    }

What decided it, each undone alone or added to m2c's draft:

- **Subscripts inside a real loop.** The target keeps four table addresses in saved registers and builds four others in the
  loop. `T[p]` everywhere in a `while` gives exactly that. The same source with a `goto` loop is 8620, with the four pointers
  as locals 1893. From the draft, neither half helps alone: 160 -> 1868 (the loop with pointer locals) or thousands (the
  subscripts in the goto loop), together 0.
- **`s16` for both copies of the value** (`s32`: 1840).
- **The arms in the order of their blocks**, the case the dispatch falls into first (4025 with that arm last).
- **The shared last test written in both arms.** `slt; bnel; li 0x380` appears once in the target, reached by a `j` from the
  other arm; that is cross jumping (1625 -> 655 for the copy).
- **Two steps for the seed**, `v += a * K; v += b * L;`. As one statement the seed ends in `$a1` with a `move $a0, $a1`
  before the call (295).
- **The third argument of the call**, `self + 0x48`, set in the `jalr`'s delay slot; the saved best had lost it (2070).

C++ is not needed here: no iterator slots, and the C form is also 0.

From m2c's untouched draft, decomp-repair #5619's nine rules reach 0 with every step an improvement: 11216 -> 10616 ->
9641 -> 7736 -> 6235 -> 1625 -> 655 -> 360 -> 160 -> 0. `m2c_object_vtable_delta_bytes`, `symbol_offset_word_read_halfword`
and `unsigned_callee_signed_compare` repair errors of the draft (a delta scaled by 4, words read for halfwords, `sltu` for
`slt`), so they come before any question of shape.

One function is the evidence. That loop.c's hoisting explains the four saved addresses is a hypothesis from the
measurements; no compiler dump was read.
