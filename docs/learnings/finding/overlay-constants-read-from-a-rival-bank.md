---
title: A score of 1 where "your data differs from the ROM" and the ROM bytes are code: the judge read a rival overlay
kind: finding
compiler: gcc-2.7.2-kmc -O2
evidence: verified
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags:

A 328-instruction display-list builder in an N64 rally game's overlay, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`,
with an initialized `Lights1`, one string and four doubles (0.5 and the 2147483648.0 the compiler emits for a cast to
`u32`). Every instruction was right and it scored 1: "your data for ... differs from the ROM", the ROM bytes being
MIPS code (`24 03 00 01 3c 05 80 0d`).

The import had cut the overlay into three code segments back to back in the ROM. Its .rodata is in the raw bytes
after the third, and another slot's code has the same addresses, so the reader took that code's bytes.

The source change, and the measured result before and after (scores, the judge used):

No source change. `split.run_data` maps the raw bytes from the end of the run to the last switch table that
`bank_tables` proves for a bank of the run, for that run's functions only. Standalone judge (`fast_judge.py`): 1
before, 0 byte-identical after.

Failed experiments that would otherwise be repeated:

- No spelling of the C changes that score: the cast's 2147483648.0 comes from the compiler, so it can't be made extern.
  Read the ROM bytes in the message first. When they disassemble as code, the address was read from another overlay.

What is controlled evidence and what is one function:

The mapping and its refusals (no proven table, always-loaded memory at the address, a second segment at another
offset) are tested on synthetic ROMs in `tests/test_judge_data.py`. The score is one function.
