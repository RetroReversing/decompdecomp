---
title: the SDK's audio manager set-up: a unit factor kept as (f32) 1, globals rounded in place, three index loops
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared (ido-5.3 the same)
evidence: verified
date: 2026-12-25
---

A 233-instruction N64 function (`func_802048EC`, aero-fighters-assaul), stuck at 3315 after 77 attempts, is the SDK demo's
`amCreateAudioMgr`: DMA callback and output rate in the synthesiser's config, a frame size from the TV type, `alInit`, a
linked list of DMA buffers, two command lists, three task records, four message queues and the audio thread. Written typed
from the SDK's shape (records for the config, the DMA buffer, the task record and the manager; one counter for three `for`
loops) it was 1570 at the first compile and 0 at the second. `ido-7.1` and `ido-5.3` give the same bytes and the same
score at every step below, so nothing in this function tells the two apart.

- **`lui $at, 0x3F80; mtc1; mul.s` before a `div.s` by 50.0 or 60.0 (a multiply by one):** the SDK's
  `(f32) NUM_FIELDS * c->outputRate / (f32) 60` with `NUM_FIELDS` 1. `x * 1.0f` is folded away by both compilers' front end; a cast of a literal
  is not: `(f32) 1` on either side of the product, or `x * (f32) 1.0`, gives the `mul.s` (1570 -> 0, that edit alone).
- **`%lo(G)` kept in one register for a global stored three times (`sw 0x0($v1)`) and read by the statements after:** the source
  works on the global itself (`G = (s32) f; if (G < f) { G++; } if (G & 0xF) { G = (G & ~0xF) + 0x10; }`), not on a copy.
- **A loop left at `sltu` against one symbol, the next at `bne` against another:** two `for (i = 0; i < N; i++)` over neighbouring
  arrays of one record; the end symbols are the ends of the arrays, not data.
- **`sll 2; addu; sll 2` of the counter right after a loop that steps a byte offset beside it:** the table indexed by the counter after
  the loop (`buf[i].ptr`), the offset is strength reduction's.

m2c's untouched draft goes to 0 by library steps alone, every step improving alone (bold: decomp-repair #5809):

| step | score |
|---|---|
| draft | 7111 |
| **`m2c_global_rounded_in_place`** | 5506 |
| `ido_float_unit_zero_mul_stage` | 3966 |
| **`m2c_ido_guarded_row_offset_counter_for`** | 3021 |
| **`m2c_two_cursor_loops_one_global_index_for`** | 2360 |
| **`m2c_shared_store_goto_arms`** (widened: no statement before the jump) | 1302 |
| `m2c_temps_written_in_place` | 642 |
| `disjoint_local_merge`: one counter for all the loops | 280 |
| **`m2c_stored_call_result_member_reread`** | 5 |
| `local_declaration_order` | 0 |

A guarded byte offset is not always the compiler's: without the read after the loop, writing it as `i * K` made two matched
pool initialisers of the same game worse (0 -> 300, 1410 -> 2480), so the rule asks for that read.
