---
title: A 170-instruction screen set-up stuck at 6409 was judged under the wrong compiler; under SN 2.8.1 its first m2c draft reaches 0 by library rules
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-25
---

An N64 function of 170 instructions: it unlinks a node, appends its parameter to a list (one pointer in three frame slots
8 bytes apart, copied to two more after `jal insert`), stores a member in each arm of an `if`/`else`, saves and sets
flags of single records, runs one loop over three record tables, then makes a run of calls.

Its profile was KMC GCC 2.7.2 `-O2`, and about 60 attempts and permuter runs under it ended at 6409. The signs of SN GCC 2.8.1
were in the target: `beql` with the store in an annulled slot, the list class's slot offsets, a global's address formed as
`addiu $v0, $v0, %lo(G)` then `addiu $v0, $v0, 0x8`. Typed C that scores 11235 under KMC is 60 under SN. Judge a typed
source under the neighbours' compiler before tuning it.

Two exact sources (the app's judge):

- **C++ with the list class** of `sn281-inlined-list-code-is-cplusplus-write-the-class.md`, unchanged: `node->unlink();
  list.push_back(*screen);`. 0 on the first compile, and the third function the class fits. The same source in C, with an array
  of slot records and the position from an inline `x + 8`, was 60: the position's `addiu $a1, $sp, 0x40` came two rows late.
- **C from the m2c draft, by rules alone**, each child judged:

| step | score |
| --- | --- |
| draft | 5600 |
| m2c_field_global_padded_member | 3590 |
| m2c_iterator_slot_copy_head_record | 3158 |
| m2c_halfword_members_signed | 3018 |
| symbol_offset_inline_accessor (`&G + 8`, extended for this) | 2618 |
| else_constant_field_store_as_member (new) | 2158 |
| typed_record_loops, second child | 270 |
| zero_test_constant_store_arms_flipped (new) | 60 |
| loop_start_inits_before_do (single counter, fixed for this) | 0 |

What each new step showed:

- `if (c) p->b = p->a; else p->b = -1;` through m2c's pointer casts shares one `sh` between the arms (the -1 goes to the
  branch's slot). A record member in the else arm keeps both stores (330 -> 0 with the loop typed); in the then arm alone it changes
  nothing. A local or a file-level record type gives the same.
- `beql $v0, $zero, E; sw $s5, ..; sw $zero, ..` is a source whose test was `!= 0`: the slot holds the `else` arm's store.
- The counter's `i = 0` belongs directly before the loop: above two calls, its `move $s4, $zero` comes too early (60 -> 0).

Failed: 30 generated orders of the list statements with one-shot blocks round them in C did not remove the last 60. Writing
every access of the parameter as a member, instead of the else arm's store only, went from 330 to 600.

Controlled: undoing each of the last three steps on the exact source brings its rows back. The rest is one function's evidence.
