---
title: IDO 7.1 NCC, a weapon-effect matrix update, wrong argument order in every float call kept C attempts at 1342, a real virtual method gives both the addu and the spill slot
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

`func_8028B1F8` in `aero-fighters-assaul`, 382 instructions: moves a weapon effect's matrix by the object's state (four
arms) and pulls it towards the camera. Saved best 1342 after 87 attempts, as C (`-O3` had the lowest score). Notes from
several sessions call it "frame only" (0xC8 against 0xB0).

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py --toolchain ido-7.1-ncc`, a file written from the target with a typed record: 55 at the first compile, 0 at
the fourth variant; the app accepted it. The frame was right at once. The first score is the same under
`mipspro-7.2.1-ido5.3-ncc -O2 -mips2 -G 0 -non_shared`.

1. 55 -> 9: the three scale stores as separate statements in the target's order (`z`, then `x`, then `y`). A chain
   `p->x = p->y = s;` stores `y` first (29).
2. 9 -> 0: the call through the table at 0x1A0 as a real virtual method, `self->getEntity()`, the vtable pointer after a
   base class's data. By hand (`fn(delta + (char *) self)`) the `addu` has the pointer first and a float spilled later sits
   at 0x40($sp), not 0x3C. The other way to 0 is `(void *) (delta + (int) self)` with an `int type` local for the
   state, a word of frame above the spill.

What the saved C had wrong, each put back alone into the exact source:

- `scaleMatrix(m, x, y, 1.0f)` written `scaleMatrix(m, 1.0f, x, y)`, and two more like it: 630, almost all register rows, so
  it reads as an allocation problem. The registers say it: `mfc1 $a3` comes from the register that holds 1.0.
- `applyEntityProps(id, 1, 0x40140000, 0, 0)`: the callee is variadic and `$a2`/`$a3` hold the double 5.0, `f(id, 1, 5.0, 0)`:
  200. The sign is `addiu $a3, $zero, 0` where an integer zero is `move $a3, $zero`.
- The same statements as C under `ido-7.1`: 354 (`base + t * (b - a)` gets its operands turned round).

Failed experiments that would otherwise be repeated:

- Reordering the locals of the saved C to move its frame (1372 at best in the notes): the frame was a symptom.

What is controlled evidence and what is one function:

One function. The three figures above are single changes to the exact source. Both rewrites are on the repair list. See also
docs/learnings/finding/ido71-ncc-vtable-this-adjust-int-add.md for the `addu`.
