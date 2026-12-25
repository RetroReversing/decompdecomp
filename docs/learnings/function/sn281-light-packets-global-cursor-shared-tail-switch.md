---
title: Light packets in four switch arms through one cursor local, from m2c's packet pointers and shared last packet to 0
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-25
---

A 221-instruction N64 loop over records (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`): a
`switch` whose cases 1 to 3 write a light count and two to four light packets through the global display-list cursor. The
saved best had stopped at 5560 after 54 attempts. The target steps one register between copies of it:

    addu  $v0, $t0, $zero ; addiu $t0, $t0, 8 ; addu $a1, $t0, $zero ; addiu $t0, $t0, 8

and GCC's cross-jumping leaves the last packet's second word and the cursor's store once, behind the third case.

Written from the SDK macros it was 320 at the first compile and 0 at the second:

```c
gfx = cursor;
{ Gfx *_g = gfx++; _g->w0 = 0xBC000002; _g->w1 = 0x80000040; }
{ Gfx *_g = gfx++; _g->w0 = 0x03860010; _g->w1 = (u32) &T[side][e->slot].l[0]; }
{ Gfx *_g = gfx++; _g->w0 = 0x03880010; _g->w1 = (u32) &T[side][e->slot].a; }
cursor = gfx;
```

| step | score |
| --- | --- |
| `Gfx *gfx` declared in each case's block | 320 (register rows only) |
| one `Gfx *gfx` at the head of the function | 0 |

Three locals are three short values that take `$a0`; one local is live in every arm, is allocated last and takes `$t0`
(decomp-repair `block_local_share` does this step).

From m2c's draft the library now gets there alone. The first three steps are new rules, the others were there:

| rule or family | score |
| --- | --- |
| m2c's draft | 15035 |
| `m2c_global_cursor_packet_arms_shared_tail` | 14645 |
| `m2c_scaled_symbol_pointer_local_subscript` | 4290 |
| `m2c_four_case_tree_shared_step_switch` | 655 |
| `loop_stride_from_counter` | 455 |
| `loop_guard_counter_compare` | 220 |
| `u16_local_widen_u32` | 0 |

Two things decide it:

- **The packet must be a record.** Stores through `u32 *__pkt` (`__pkt[0] = A;`) make GCC 2.8.1 read the globals of the
  second word (the table's index and pointer) again after every packet (6750 where the record gives 0); stores to a record's members through a pointer
  are taken not to touch a scalar global, so cse keeps one load.
- **No local for the table's element.** `p = &T[side];` in front of the packet scores 6030 where `T[side]` in every packet
  is 0: cse makes the same single address, but inside the first packet that reads it. m2c's own `p = (side * 4) + &T;` is also
  wrong C, since `T` is declared as a word and the sum scales again.
