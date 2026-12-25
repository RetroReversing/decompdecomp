---
title: a clipped texture rectangle is the SDK's gSPScisTextureRectangle, its size held as floats set first (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 279-instruction drawer of one screen rectangle (0x8021F6F8, aero-fighters-assaul), filed under IDO 7.1 with a best of 9365.
Every neighbour in its file was matched, none with the same shape. The target's second half names the source: an `0xE4` word whose
corners go through `sll 18; sra 16; blez` (a value times 4, narrowed to `s16`, or 0), then an `0xB4` word with two `mult; sra 7`
corrections taken only for negative corners, then an `0xB3` word. That is the SDK's `gSPScisTextureRectangle`, here with tile 1 and
`-dtdy`. Written as the published macro on `gDisplayListPtr++`, that half needed no further work.

The typed source, each score from the isolated judge under 5.3:

| source | score |
|---|---|
| typed rewrite with the macro, both corner steps as statements (`x1 += 1; y0 -= 1;`), one table read into `tex` | 1301 (3880 under 7.1) |
| `x1 + 1` inside the macro's argument instead | 1716 (`x1` lives in the frame, not in `$a1`) |
| the table entry written in full at each read before the call, `tex` only after it; zeros as one chain | 1566 |
| that, with `x1 += 1;` as a statement again | 55 |
| `f32 fw, fh` set first in the block in place of `s32 width, height` | 0 |

The last 55 were three float registers rotated (`$f2/$f12/$f0` for the texture's width, height and the rectangle's height, ours
`$f0/$f2/$f12`). uopt seems to colour equal float values in the order the block sets them: the rectangle's height had to be a float
local set before the two others. Without effect on those rows: a cast `(f32) height`, a float local added beside the integer one
(81, the frame grows), the local set after the texture's sizes (55), the quotient or `1.0f + height` as locals (81), other declaration
orders, `u32` or `u16` locals for the texture's sizes (4000).

Two signs worth keeping: `lw $v0, 0($t8)` followed by `or $a2, $v0, $zero`, with `$v0` read up to a call and `$a2` after it, is a
table entry written out at each use plus a local; and `addiu $v1, $a1, 1` with the parameter in its register through the whole function
is `x += 1;` even though nothing is stored back.

From m2c's untouched draft, `prove_chain.py` in one run with decomp-repair's new rules (steps joined by `>` only pay off together):

| step | score |
|---|---|
| draft | 10511 |
| `m2c_scissored_texture_rectangle` | 4477 |
| `zero_local_run_chain_last_first` | 4282 |
| `m2c_unsigned_to_float_ladder_fold` > `m2c_temps_written_in_place` | 2506 |
| `global_packet_split_stores_postincrement` | 2097 |
| `m2c_record_pointer_frame_copy_one_name` | 2096 |
| `m2c_saved_halfword_takes_slot_name` > `m2c_narrow_result_save_slot_dropped` | 1434 |
| `m2c_tested_extents_float_locals_first` | 1399 |
| `m2c_pointer_table_sum_subscript` > `m2c_pointer_table_entry_read_until_call` | 26 |

The rest was the frame: `m2c_float_temps_written_out_at_every_use`, `m2c_unread_scalars_drop_all` (both leave 26) and
`ido_sp_declaration_order` (0), run one by one with the `decomprepair` binary and judged, because the library the session pinned is
older than that last module and `prove_chain.py` could not offer it.
