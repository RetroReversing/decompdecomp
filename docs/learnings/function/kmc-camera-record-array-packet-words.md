---
title: Packet words as record members let a float parameter's stack load sink below them; a camera record per element (KMC GCC 2.7.2, draft to 0)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 267-instruction N64 function under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` that sends ten display-list packets, a
perspective matrix and a look-at matrix for one of several cameras. Signs in the target:

- seven `addu $aN, $s3, $zero; addiu $s3, $s3, 8` pairs first, then the packets' stores mixed together, some second
  words before the first word;
- every global read as `lui %hi(D + k); addu; lw %lo(D + k)` with one index `n * 0x168`: members of one record an element
  (eye, target, normalisation halfword, two float matrices' worth of space, two buffered matrices each, a buffer index);
- a float parameter's load from the stack (`lwc1 $fs0, 0x64($sp)`) far below the function's start, after those stores.

The source change, and the measured result before and after (scores, the judge used):

m2c's draft (the saved best) scored 11686. Written once from the target, with the camera as one record, the viewport table
as `s16` records and one-line packets on `Packet *gfx` (`{ Packet *_g = gfx++; _g->w0 = A; _g->w1 = B; }`), it was 0 at the
first compile (byte-identical in the app).

From m2c's draft the library does it too, each step judged with fast_judge:

| step | score |
|---|---|
| m2c's draft | 11686 |
| `m2c_loaded_cursor_packet_arms` with a site for a packet whose second word is stored first | 5566 |
| `lwc1_cvt_int_table_load` | 3726 |
| `shared_assignment_inline` | 2366 |
| `m2c_refinement` | 1120 |
| `mask_parameter_narrow` | 430 |
| `unknown_symbol_address_byte_add` with a site for `off + ((M2C_UNK *)((s8 *)&D + 0xC4))` | 60 |
| `packet_block_words_record_members` | 0 |

The two sites and the last rule are decomp-repair #7045.

The last step is only the packets' type: `s32 *p; p[0] = A; p[1] = B;` leaves the parameter's load above the first store (60),
`p->w0 = A; p->w1 = B;` puts it where the target has it (0). sched.c's `anti_dependence` finds no conflict between a scalar
at a fixed address (the parameter's stack home) and a store to a record member at a varying address, so the load may
sink; a store through a word pointer holds it above.

Failed experiments that would otherwise be repeated:

- With `s32 *` packets, none of these moves the load (60 each): the unread fifth parameter as `f32`, the viewport table as
  a typed record array, the cursor as `s32 *` stepped by 2.
- Without the draft's lost `s16` conversions of the viewport's two halfwords (it reads them as floats) the finished form
  scores 1590; without the added unread parameter 201.
- Greedy from 430 without the word-cast site stops at 195, through loop-weight and copy families that aren't the source.

What is controlled evidence and what is one function:

One function; compiler and flags unchanged, so each row compares source only. The scheduling reason was read in sched.c.
