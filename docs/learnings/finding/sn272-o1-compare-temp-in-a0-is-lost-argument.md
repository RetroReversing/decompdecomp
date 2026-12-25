---
title: A compare's temporary held in $a0 before a call with no arguments is the call's lost argument
kind: finding
compiler: SN64 GCC 2.7.2 (sn-n64-272-0001) -G0 -mips3 -O1 -mgas -meb -mhard-float
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 398-instruction display-list loop (SN64 GCC 2.7.2, `-G0 -mips3 -O1 -mgas -meb -mhard-float`): for each `u16` id of a
list, `if (id != prev) { t = &table[id]; ...packets...; if (state(...)) ...` and so on. Written typed from the target it
was exact except three register rows at the head of the `if`:

    target                       ours
    andi $a0, $s4, 0xffff        andi $v1, $s4, 0xffff     the u16 id, extended for the compare
    beq  $a0, $v0, skip          beq  $v1, $v0, skip
    sll  $v1, $a0, 4             sll  $v1, $v1, 4          the table index

The first call after it, `jal state`, sets up no argument register in the target (its delay slot holds an unrelated
`sw`), so m2c drafted the callee as `s32 state(void)`, and the call-signature check agreed (the callee was unmatched).

The source change, and the measured result before and after (scores, the judge used):

- `state()` -> `state(id)` with a `u8 state(u16)` prototype: 615 -> 0 (`fast_judge.py`, then the app's judge:
  byte-identical).

Why (the `greg` dump through `passes.py`): the extension is one pseudo used by the compare and the index, allocated by
global.c. Without the argument it conflicts only with `$v0` and prefers `$v1` (the shift it dies in). With the
argument, expand emits `(set (reg:SI 4) (reg ext))` in front of the call; cse reuses the extension already computed
for the compare, the pseudo gets a copy preference for `$a0` (global.c `find_reg` takes copy preferences first), and
the move becomes a no-op that is deleted. So the argument leaves no instruction at the call: its only trace is a
value that sits in `$a0` (or `$a1`..) from an earlier use with nothing else to explain that register.

The check that settles it: the callee's own target assembly reads `$a0` before writing it (`andi $v0, $a0, 0xFFFF`
among its first instructions). An argument register read before it is written in a callee is a parameter, matched
or not.

With it, on the same function (each measured with `fast_judge.py`):

- The display-list cursor as a scalar `extern Gfx *cursor;` gives `lui` per access (25457). As the first member of a
  record (`typedef struct { Gfx *p; } DL; extern DL dl; ... Gfx *_g = dl.p++;`) loop.c hoists the symbol's address into
  a saved register and every packet reloads the cursor through it, as the target does (615 before the argument).
  A local `Gfx **p = &cursor;` hoists the address too but cse then forwards the cursor from packet to packet with
  no reload (worse).
- A texture load whose target folds part of the SDK macro (`(w * h + 3 >> 2) - 1` is `0x3FF`, `0x800 + MAX(1, w / 16)
  - 1` is `0x803`) but keeps `w >> 4` tested and divided at run time is `gDPLoadTextureBlock_4b` on `u16 w, h` locals
  set to constants in that arm: at `-O1` cse carries the constants only to the first label the macro's `MIN`/`MAX`
  make.

Failed experiments that would otherwise be repeated:

- Spellings of the table address (`&table[id]`, `table + id`, byte arithmetic with casts, `prev != id`): all 615 or
  worse; the register is not decided there.
- The address computed above the `if`: the temporary lands in `$a0` (it becomes block-local and is coloured after
  the shift and the symbol) but the `lui`/`addiu`/`addu` then sit before the branch (985).
- An `s32` width local shared with the compare (`w = id; if (w != prev)`) moves the temporary to `$a0` and breaks
  the width's own rows (610): a coincidence, not the source.

What is controlled evidence and what is one function:

One function, verified by the judge. The mechanism (copy preference from the call's argument move) is read from the
allocation dump of the two sources, which differ only in the argument.
