---
title: IDO 5.3, a save-record packer reloads each source because its bytes go through a pointer to a buffer the file defines (61480 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

## Case

A 613-instruction N64 function that packs score records, name bytes, button masks and halfword flags into a global byte buffer, high byte
first, sums the buffer into its last byte and writes it to the EEPROM. Its saved best was 61480. m2c's untouched draft does not compile (two loop
ends compare pointers of different types with `!=`).

## The signs

- `lw; sra 24; sb; lw; sra 16; sb; ..`: the same source loaded again after every byte store, though nothing writes it.
- One `lui $at` shared by the stores within eight bytes of each other.
- `andi $t1, $a1, 0xff; move $a1, $t1` for the checksum: narrowing into a temporary, the IDO 5.3 sign
  (ido53-list-updater-u8-counter-and-element-reread).

## Source changes and scores (exact judge, isolated; the app recorded 0)

| Source | Score |
| --- | --- |
| typed records, every byte stored straight to the array | 93103 |
| the same stores through `u8 *p = buf;` | 10950 |
| byte copies held in a `u8` local where the target has `$v1`; the short loops choose array or pointer (below) | 7635 |
| the tables as symbols of their own, the checksum masked in the same variable | 470 |
| the last loop's test as `i != 3`, on one line | 110 |
| the byte-triple loop with a byte local of its own | 20 |
| the word loop as `while` with its step on a line of its own | 0 |

What each part does:

- **The pointer local.** uopt still writes every address in full (`%lo(buf + k)`), so the target does not show the pointer. But a store
  through it may alias any global, so the sources are loaded again; a store to the array does not.
- **The buffer defined in the file.** With `extern u8 buf[];` the score is 58390: as1 shares a `lui $at` only when it knows the alignment.
- **One counter for all the loops.** A counter each: 2355.
- **Which loop writes through the pointer.** The word and triple loops write `p[..]`; the single-byte loop and the checksum use the array.
- **Source tables declared as arrays.** `((u8 *) &first)[i]` over a scalar extern: 3025. For a word table the cast costs nothing.
- **A copied word.** `rec.b = rec.a;` and then all four bytes read from `rec.b`.

## From the draft with rules alone

Eight JSON rules in decomp-repair take m2c's draft to 0 in this order: `m2c_packed_byte_buffer_loops_one_counter` (does not compile -> 81723),
`m2c_call_leftover_field_base_arguments` (80408), `m2c_named_byte_stores_one_buffer` (6090), `m2c_byte_copy_through_caller_register_local` (5425),
`ido_global_word_bytes_from_one_load` (3695), `m2c_copied_field_read_from_destination` (1325), `m2c_empty_then_arm_returns` (715) and
`m2c_buffer_byte_store_after_its_neighbour` (0).

## What is controlled evidence and what is one function

The scores are one function's. The table's rows are the steps as they were taken, and some hold two changes at once (the 7635 and 470 rows, for
two); the scores in the list are each a single change against the source of its own step. That the pointer store forces the reload, and the
definition the shared `lui`, was seen only here.
