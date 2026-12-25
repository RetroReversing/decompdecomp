---
title: IDO 5.3 -O1: libultra's device manager thread from its published shape, and a draft whose member sum is scaled by four (1016 -> 0)
kind: function
compiler: ido-5.3 -O1 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

libultra's `__osDevMgrMain`, 236 instructions, in a game (`aero-fighters-assaul`) whose project compiler is ido-7.1 `-O2`: a message
loop, a branch for 64DD block transfers and a seven-entry jump table on the message's type. The saved best was 19293.

The source change, and the measured result before and after (scores, `fast_judge`):

The level is the whole difference: the values go back to the stack after every statement (`sw $zero, 0x28($sp)`, `lw $t7, 0x2C($sp)`).
Written in the library's own structure (records for the message, the handle and the block transfer, locals in the library's order), the first compile:

| Profile | score |
|---|---|
| ido-5.3 `-O1 -mips2` | 0 |
| ido-5.3 `-O1 -mips2 -g3` | 810 |
| ido-7.1 `-O1 -mips2` | 1411 |
| ido-5.3 `-O1 -mips1` | 5505 |
| ido-5.3 `-O2 -mips2` | 19573 |

m2c's untouched draft scores 1016 at `-O1 -mips2`. Its `temp_t4 = M2C_FIELD(p, M2C_UNK **, 0x14) + 0x14;` counts bytes, but the compiler
scales by the word `M2C_UNK` is and adds 0x50: a wrong address, not a register row. The rest is temporaries, each with a frame word of its own.

Failed experiments that would otherwise be repeated:

- None at the right level. At `-O2` nothing written for this function can come near.

What is controlled evidence and what is one function:

One function. decomp-repair #6117 has the two missing steps as rules, `m2c_embedded_record_slot_byte_offset` and
`m2c_comma_loaded_member_tested_twice`; with `field_pointer_local_read_again` and `byte_row_product_subscript_base_first` they take the draft to 0.
