---
title: KMC GCC 2.7.2: a record's word copied to one global between other member copies is a one-word record
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

A set-up routine (191 instructions) copies some fifteen members of a table row to globals. The target keeps every `lw`/`lhu`
next to its own `lui $at; sw %lo(D)($at)`, and stores one of the words to the same global twice, by its symbol both times.

Three declarations of the globals, everything else equal (the app's judge):

- all plain `s32`: 4581. The loads are batched ahead of the stores: a member read through a varying address and a store to a
  plain global at a fixed address are taken not to overlap, so sched moves them freely.
- all one-member records stored as `D.v = row->m;`: 625. The order is right, but the global stored twice gets its address in
  a register (`lui $t1; addiu $t1; sw 0($t1)`).
- the other globals as records, that one plain: 885. Its first store sinks below the later loads.
- that global and the row's member both declared as the record, `D = row->m;` (a whole-record assignment): 0. The store is
  still ordered against the loads, and is written by its symbol.

So a colour or packed word copied this way was a small union or struct in the source. The library's rule
`twice_stored_word_one_member_record` takes the 885 to 0. Doing it with casts at the assignment, `*(OneWord *) &D =
*(OneWord *) &row->m;`, is worse (2000): the declarations have to change.

One function; undoing the one declaration brings the difference back. That the scheduler's struct/scalar aliasing rule
decides it is read from the output, not traced in a dump.
