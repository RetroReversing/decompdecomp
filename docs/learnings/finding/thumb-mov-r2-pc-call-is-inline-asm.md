---
title: mov r2,pc; adds r2,#5; mov lr,r2; bx r1 is inline assembly in a C function, not an agbcc call
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

Four functions of a GBA game's sound library call code copied to RAM with `str r0, [sp, #K]; ...; adds r1, r3, #0;
ldr r0, [sp, #K]; mov r2, pc; adds r2, #5; mov lr, r2; bx r1; nop`. `mov r2, pc` reads its own address plus 4, so
`lr` is the `nop` after the `bx`, with the Thumb bit set. The rest of each function is ordinary compiled C, and one of
them also makes a normal call through `bl _call_via_r3`.

What it means:

- No C gives the sequence. The indirect call patterns in agbcc's `thumb.md` only print `bl _call_via_rN`. Three typed
  sources with a plain call through a function pointer all came out with the `bl`.
- The splitter ends the function at the `bx r1`, so the epilogue and literal pool are listed as a second function. The
  `mov lr, r2; bx r1; nop` at the end of an extent is the sign: the return address is the next instruction, so join
  the pieces. Joining alone does not make it match.

The source change, and the measured result before and after (scores, the judge used):

The app's judge, on the first piece of each function. None is matched.

- A 5-word argument record as `args = (Args){ ... };` and the call through `Args *volatile p = &args;` in a block
  after it: 1735 -> 1355. The volatile local gives the target's `str r0, [sp, #K]; ldr r0, [sp, #K]`; declared at the
  top of the function instead, it takes the wrong stack slot.
- The same with a 7-word record: 2090 -> 1250.
- A third, never compiled before: 1920. An argument that seemed missing from its `_call_via_r3` call was a value the
  target had loaded into r1 earlier and stored to the record: naming it in a local and passing it took 2545 -> 1920.

Failed experiments that would otherwise be repeated:

- Writing the record copy as a call to the game's own memcpy with a second record local: 2170 and 2860, worse than the
  record literal's 1355 and 1250.
- `n * w * 2`, `w * n * 2`, `(n * w) << 1` and versions through locals for a `muls r0, r2; lsls r0, #1` product: the
  first function never got both rows.

What is controlled evidence and what is one function:

The patterns were read in the compiler's source and seen in three compiles. That the sequence was inline assembly
in the original source is inferred from that; nobody has compiled such a statement here.
