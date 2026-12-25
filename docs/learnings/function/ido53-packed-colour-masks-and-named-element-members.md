---
title: "IDO 5.3 -O2, masks on byte members of a packed colour word cost temporaries but no instruction, and an element read as named members keeps the counter spilled"
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 204-instruction N64 environment drawer: it reads an environment record, walks its table of four-byte model references
(`lhu` the model's id at 0, `lbu` flags at 2), sends a fog colour packet, a scaled matrix and each part's 16-byte render
states, one of whose words it clears for the call and puts back. Recorded under `ido-7.1`; exact under `ido-5.3` with the
usual flags. The same exact source scores 200 under `ido-7.1`.

## What decided it (isolated judge, `ido-5.3`)

| source | score |
|---|---|
| typed source written from the target: records, two `for` loops, `f32 mtx[16]` | 234 |
| `parts = model->parts; part = parts[0];` (a named pointer: `lw $a1, 0x8($s0)`, and its word of the frame) | 150 |
| `((env->r & 0xFF) << 24) \| ((env->g & 0xFF) << 16) \| ((env->b & 0xFF) << 8) \| 0xFF` | 0 |

- **A run of temporaries (`$t0`..`$t9`) that is off from a packed colour word on** is the SDK macro's masks. The members
  are `u8`, so no `andi` is generated, but with the masks every temporary from the first `lbu` of the word on had the
  target's number, and without them all 30 rows left were registers.
- **The bytes read off an untyped pointer** (`*(u8 *) (p + 4)`, with the masks) load in another order than as members of a
  record: 60 on the otherwise exact m2c-shaped source, 0 with `p->r`, `p->g`, `p->b`.
- **The element's two reads as named members** (`struct { u16 h; u8 b; }`) against bytes of a `u8 b[4]` element: 17 against
  3422. With the byte form the loop counter takes `$fp` and the channel's pointer is spilled; the target spills the counter
  (`sw $zero, 0xBC($sp)`) and keeps the pointer in `$fp`.
- The word cleared for the call is written `state->flags &= 0xFFDFFFFF` with the saved copy beside it, not
  `state->flags = saved & 0xFFDFFFFF` (601 -> 296 on the way).

Why the masks count and why the names matter is not known: IDO is proprietary and neither pass was traced.

## From m2c's draft

5101 -> 0 by library steps alone (`prove_chain.py --toolchain ido-5.3 --combine 10 --lookahead 40`, 18 picked families),
with the rules of decomp-repair #5824: `m2c_ido_offset_beside_unsigned_counter_for`, `m2c_zero_result_flag_two_returns`,
`m2c_packet_colour_bytes_macro_masked_members`, `m2c_double_dereference_pointer_local`,
`m2c_goto_loop_exit_label_offset_for` followed by `m2c_element_halfword_byte_named_members` (the first is worse alone; the
pair 73 -> 13), and `m2c_ido_spilled_counter_below_register_locals` with
`m2c_ido_matrix_below_counter_register_locals_between` for the last `$sp` offsets (11 -> 7 -> 0).

`m2c_zero_result_flag_two_returns` (`v = 0; if (C) { v = 1; } return v;` as two returns) also took the drafts of two matched
range tests of the same game from 1200 to 0 and from 1219 to 5.

## What did not help

- The first library run over the draft with the rules of before (4219) never touched a loop: no family read the goto form
  that leaves by a jump over the backward one.
- Taking m2c's `temp & 2` flag local out is needed for the frame, but alone it is worse (13 -> 17 while the unread
  function-pointer local was still declared).
