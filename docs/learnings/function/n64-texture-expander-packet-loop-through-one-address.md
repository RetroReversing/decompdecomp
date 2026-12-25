---
title: A display-list patch loop unrolled by two is a plain for that spells the packet's address twice (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-25
---

## Function and compiler

`func_80226790` in `aero-fighters-assaul`, 302 instructions, recorded as `ido-7.1` until this match. It reads a texture record
from a stream, looks its id up in a remap table and patches the image address into the `0xFD` packets of its
display list. The exact source scores 0 under `ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`
and 4485 under `ido-7.1` with the same flags.

The last loop is unrolled by two: an odd pass (`andi $v0, $a2, 1`), then pairs whose addresses are worked out
each time (`sll $t8, $a3, 3; addu $v1, $t8, $t3; lbu $v0, 0($v1); bnel $t2, $v0`), with no stepped cursor.

## Source changes and measured results

The isolated judge (`fast_judge.py`, ido-5.3), from a typed source written by hand:

| change | score |
| --- | --- |
| first typed source | 13027 |
| the remap scan's `i = 0` in its `for` header | 5839 |
| (some smaller corrections) | 4717 |
| both packet accesses as casts of one address: `*(u8 *) &dl[i]` and `((u32 *) &dl[i])[1]` | 1289 |
| the command byte in a `u8` local before its test | 860 |
| the id member read twice, `raw = tex->id; id = tex->id & 0xFFF;`, `raw` a `u16`, `id` an `s32` | 64 |
| the allocation's size in its own `s32` local (the read call spells the product again), the `u8` declared last | 0 |

m2c's untouched draft goes 13549 -> 0 with JSON rules (RetroReversing/decomp-repair#5898), three `prove_chain.py`
stages with two score-neutral rules applied by hand between them.

## What failed

- A pointer local for the packet (`g = &dl[i];`): IDO unrolled the loop by four, about 9000.
- Struct or union members (`dl[i].w1`): a stepped cursor, 4717 to 4724.
- An `s32` table and image: `0x80000000` is built again at each use (`lui $at, 0x8000`). With `extern u32 *` and a
  `u32` image it stays in one register (`lui $a1, 0x8000`); in the draft's spelling 860 against 35.
- The display list as a `u8 *` cast to `s64 *` at each use: `addu $v1, $t3, $t8`, operands swapped, 10. As an
  `s64 *` local, 0.
- m2c's fourth argument to the debug printer, `f(msg, id, raw, 0)`, is the loop counter live in `$a3` and saved
  round the call (`sw $zero, 0x60($sp)`), not an argument.

## What is controlled and what is one function

One function. Each row is one or more edits judged in that order, so the scores depend on what was already right.
