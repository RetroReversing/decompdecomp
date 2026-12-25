---
title: Addresses as externs, and three source orders, across an old_agbcc hardware driver
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

Fifteen neighbouring Thumb functions of a GBA hardware driver (30 to 578 instructions), `old_agbcc -mthumb-interwork
-O2`. The project's default was another compiler; scratch values go to `r0` first here.

The source change, and the measured result before and after (scores, the judge used):

All scores are the isolated judge's.

- Work RAM and section addresses written as literal casts get related to each other (`subs r3, #8`), or share a pool
  load. As `extern` symbols each has its own `ldr` from the pool. `prove_chain.py --families all` finds this:
  445 -> 360 (`carried_store_arms`) -> 0 (`ram_address_symbol_inline`) on one function, 1030 -> 0 in four steps on
  another. Hardware registers the target reaches with `adds r0, #0x20` steps are literals, not externs.
- A copy into a stack buffer where the target has `ands r1, r5` before `add r0, sp, #0x20`: the masked source is
  computed into its own local before the call, after the size. 240 -> 0 on the 578-instruction function
  (rule `thumb_masked_source_before_frame_destination`).
- A loop reading word pairs where the pointer copy `adds r4, r0, #0` lands between the hoisted constants: index the list
  (`p[i]`, `i += 2`) instead of stepping `p`. 920 -> 0 (rule `thumb_pair_cursor_as_index`).
- Two halves or-ed with constants loaded through a second register (`ldr r4, =0xFFFFF000; adds r2, r4, #0`): `u16`
  locals or-ed with `0xF000` and `0xF800`. 1390 -> 0 (rule `thumb_packed_halves_halfword_locals`).

Failed experiments that would otherwise be repeated:

- Declaring the source local with its initialiser above the size (`void *src = ...; n = ...;`) computes them in the wrong
  order: 6015, against 0 with the size first. `&buf[0x20]` for `buf + 0x20` changes nothing.
- Keeping the `(u32)` casts on the two halves makes the constant `0xF000` again (`movs r4, #0xf0; lsls`): 1000.
- A byte-for-byte copy of a function with a `switch`, at another address, whose table pointer and entries still name the
  first copy: C makes its own table at its own address, so the copy stays open (90) with the C that is exact on the first.

What is controlled evidence and what is one function:

The three rules each recovered one known solution from the C just before it, one function per rule. The extern step was
seen on several functions of the stretch. Which pass orders the masked source was not isolated.
