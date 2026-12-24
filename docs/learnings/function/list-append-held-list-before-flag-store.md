---
title: A list append with unread slot copies, no inline helper: the list held in a local before a flag store (2477 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

A 61-instruction N64 routine (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`) that stores
its arguments into a record, formats four strings, sets a flag and appends the record to a list. The recorded profile
was KMC gcc 2.7.2 with scheduling off; the source that matches is SN's. The target's frame has five two-word slots
around the append, as in `list-append-then-iterator-search-held-address.md`.

The source change, measured with the app's judge. From the saved best (2477 under SN):

- field casts written as members (library family `expanded_field_record_view`): 632;
- the flag store moved below the last format call: 120 (alone);
- with it, the list pointer read into a local before that store, and the head local assigned after the slot copies: 0.
  Either of those two without the other stays at 120 or 265.

No inline `push_back` is needed here; the same inline form is also exact. decomp-repair rule
`append_head_after_slot_copies` offers the last three moves as one child from the field-view source.

Failed experiments that would otherwise be repeated: the slot copies and head in a bare block, 265; the head assigned
after the copies with the flag store left between the calls, 537.

What is controlled evidence and what is one function: one function.
