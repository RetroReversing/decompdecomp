---
title: A stack config record takes its store order from the source, and m2c repeats the last stored value as an argument
kind: finding
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

An 86-instruction audio start-up routine that fills a 16-member config record on the stack and passes its address to
one callee. SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The source change, and the measured result before and after (scores, the judge used):

- The machine draft passed the callee a second argument: the value the statement before had just stored in the record
  (it was still in `$a1`). Dropping it (866) and opening the `do { } while (0)` fences (1157) are each worse than the
  draft's 721 and together give 493 (decomp-repair `repeated_store_argument_unfenced`).
- A typed record with the stores in member order: 433. The second scheduler keeps much of the source order of these
  stores, so read it off the `sw K($sp)` sequence: one literal store moved up six statements (22), then two adjacent
  literal stores swapped (0). Judged by the app.

Failed experiments that would otherwise be repeated:

`statement_slide`, `typed_run_slide` and `record_store_run_order` make no child on the typed source: they never move a
store to a member or element of a local record or array.

What is controlled evidence and what is one function:

All of it is one function.
