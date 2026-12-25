---
title: An N64 audio initialiser from m2c's draft to 0, a folded byte test, leftover config arguments and a header record (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 228-instruction audio initialiser (`func_8020455C`, aero-fighters-assaul): pool allocations, the SDK's heap, synthesiser,
sound player and sequence player set-up, then a sequence file header read into the frame and the largest sequence
found. It was filed under IDO 7.1 with a best of 3756 after 81 attempts. The parameter table copied through `$at`
(`lw $at; sw $at`) says IDO 5.3.

Written typed from the SDK's records (`ALSynConfig`, `ALSeqpConfig`, `ALSndpConfig`, `ALSeqFile`) it was 25 at the first
compile, 10 with one unread word between two frame locals, 0 with the last constant signed.

m2c's untouched draft goes to 0 by library steps alone, every step improving alone (the app's judge; the bold rules are
decomp-repair #5689):

| step | score |
|---|---|
| draft | 6229 |
| `m2c_temps_written_in_place` | 4104 |
| `m2c_aligned_memcpy_record_copy` | 2284 |
| **`m2c_folded_byte_store_test_read_back`**: `if ((6 & 0xFF) == 6)` tests the byte field just stored | 1655 |
| **`ido_byte_store_constant_own_register`**: `sb` of 0x10 through `u8 *`, beside words of 0x10 | 1210 |
| **`m2c_config_call_leftover_address_arguments`**: `init(G, &A, &B, &H)` is `init(G, &A)` | 865 |
| `m2c_temps_written_in_place` again | 610 |
| **`m2c_frame_copy_and_header_slots_sized`**: the copy's 66 words, the 8-byte header a record | 410 |
| `unused_result_callee_void_one` | 235 |
| **`m2c_ido_record_scan_offset_counter_for`**: byte offset and cursor back to `for (i = 0; i < f->n; i++)` | 85 |
| `unused_result_callee_void_one` | 25 |
| `ido_sp_frame_gaps` | 10 |
| **`ido_sum_constant_reused_argument_signed`** | 0 |

- **`lui $a3; ori $a3, $a3, 0x400; addu $a2, $v0, $a3` where ours builds the upper half in `$at`:** `f(.., g() + 0x80000400,
  (s32) 0x80000400)`. The sum's constant and the argument have different types (10 -> 0).
- **A frame header read with `lh` right after the call that fills it is a record member, not an element of an `s16`
  array:** the array exchanges the next two stores of the computed size (`sw 0x168($sp)`, `sw 0x10($sp)`), 2 against 0.
- **A frame gap between a word and a copied table is where the register locals' homes are:** two words, the running
  maximum and the counter. Pads there leave the frame 8 bytes too large.

Failed experiments:

- The exact source under IDO 7.1 with the same flags: 930.
- `frame_scalar_load_width` instead of the sized slots, which puts the table and every slot above it into one record, stops at
  4: the size stored through the record swaps the two stores.
- `prove_chain.py --families all` with its default cap of 400 variants stops after two steps (3000 children a step); a family
  list picked by testing each rule's pattern on the draft takes about 110 a step.
