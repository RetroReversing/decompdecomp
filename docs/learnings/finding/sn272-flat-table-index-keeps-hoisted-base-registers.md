---
title: a small table read by constant column in a loop is a flat array when the target hoists its base (SN GCC 2.7.2)
kind: finding
compiler: SN64 GCC 2.7.2 (build 0001) -G0 -mips3 -O1 -mgas -meb -mhard-float
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 446-instruction vertex lighting loop of an N64
game (two nested loops over a grid, an inner loop of three lights), `sn-n64-272-0001-as0004`, `-G0 -mips3 -O1 -mgas -meb
-mhard-float`. The inner loop reads three halfwords per light from a 3 x 3 `s16` table `T`. The target keeps the table's
address in saved registers: `la $fp, T` in the outermost preheader, `la $s6, T+4` in the inner loop's preheader, and reads
`lh 0($v1 + $fp)`, `lh 2($fp + $v1)`, `lh 0($v1 + $s6)`. A 2-D array (`T[i][0]`, `T[i][1]`, `T[i][2]`) or a record array
(`T[i].r`, `.g`, `.b`) has no base register at all: each read is the assembler's `lui $at, %hi(T+k); addu $at, $at, $v1;
lh %lo(T+k)($at)`.

The source change, and the measured result before and after (scores, the judge used): declare the table flat and index it
`T[i * 3]`, `T[i * 3 + 1]`, `T[i * 3 + 2]` (`((s16 *) T)[i * 3 + k]` on the 2-D declaration is the same code). App judge,
everything else equal: 8112 -> 0. The RTL dumps (`passes.py --save`) show why: for the 2-D and record forms expansion gives
`(mem (plus (symbol_ref T+k) (reg)))`, which `GO_IF_LEGITIMATE_ADDRESS` accepts under `-mgas` (constant address plus
register), so there is no `la` insn; the flat index is expanded as `la`, `addu`, `(mem (reg))`, and loop.c moves the `la`s.
The hoisting of everything else depends on them: `move_movables` doubles `insn_count` for each movable that an inner loop
already moved (`insn_count *= 2`, never reset), so in the middle loop only the first few already-moved movables pass
`threshold * savings * lifetime >= insn_count`. With the two `la`s among them the target's later ones (a float divisor, the
`T+4` address) stay in the inner preheader; without them a float constant reached the outer preheader and took a third
saved float register, and a flag the target keeps on the stack got `$fp` (register pressure, not a `volatile`).

Other spellings measured on the same function, each alone against the exact source (0):
- the clamp `((v) < 256) ? (u8) (v) : 255` without the cast in the arm: fold makes `MIN_EXPR` and the product is computed
  once (14330); the target computes it in the test and again in the arm. As an `if`/`else` with two stores the element's
  address is computed after the test instead of before it (8195).
- `abs(h)` for `if (h < 0) { h = -h; }` on an `s32` copy of the halfword: the builtin is the `bltzl; negu` insn, the target
  has `bgez` with the next statement's `sll` in its slot (6200).
- `d = r; if (d < 0.0f) { d = 0.0f; }` for `d = (r > 0.0f) ? r : 0.0f;` (6410).
- under the project's plain `sn-n64-272-0001` the exact source scores 7200: its assembler writes `s.d $f20` as two `swc1`
  and the float pool is not placed; the `-as0004` profile is the one that writes `sdc1`. A target that saves `$f20` with
  `sdc1` in such a project wants that profile before any C change.

Failed experiments that would otherwise be repeated: a pointer local to the row (`p = &T[i]; p->r`) and a pointer local set
before the loops (`lp = T; lp[i].r`) both rematerialise the address in a temporary (8757, 9272 under the plain profile
against 7200 for the flat form); one record holding the ambient colour and the table changes nothing.

What is controlled evidence and what is one function: one function; each alternative above is a single edit against the
exact source, judged by the app's judge. The `move_movables` reading is from the SN64 GCC 2.7.2 source and the loop dump
of the candidates; that the original source was a flat array is a hypothesis.
