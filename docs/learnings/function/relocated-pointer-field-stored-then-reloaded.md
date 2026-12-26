---
title: A relocated pointer field is stored first and the walking pointer read back from it
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 27-instruction N64 leaf that turns two offsets of a file header into addresses, then adds the base to every record's
first word. The target has `addu $v0, $a0, $v0; move $a1, $v0; sw $a1, 0xC($a0)` and keeps the parameter in `$a0`; the
saved best copied the parameter to `$a1` and walked in `$a0` (475, every row a register row).

- `h->ents = (Ent *)((u32) h + (s32) h->ents); p = h->ents;`, with `p->off = (u32) h + p->off; p++;` in a plain `for`
  over a `u16` counter: 0 (the app's judge).
- From the saved best the same step alone (store the sum, read the pointer back) gave 5, and `*p = b + *p` for
  `*p += b` then gave 0. decomp-repair rule `pointer_relocated_store_then_reload` (#6502) and the existing
  `compound_value_first`.

Worse: the sum in the pointer first (`p = ..; h->ents = p;`) 475; `p = h->ents = ..` 940; indexing `h->ents[i]` 1270;
the base in an integer local of its own 580 to 1375. An explicit mask local or `do`/`while` made no difference to the 0.

One function. The extra `move` before the store is the sign to look for: the pointer is a second pseudo that holds a
value read back, not the sum itself.
