---
title: agbcp gba cpp exception functions
kind: finding
compiler: agbcp-patched old_agbcp -fexceptions -O2
evidence: observation
date: 2027-01-01
---

What the function (or case) looked like and the exact compiler and flags: GBA game functions that call
__get_eh_context (C++ with exceptions; they cannot be written in C). old_agbcp (from the agbcp-patched pack) with
-fexceptions -fno-rtti -mthumb-interwork -O2 -fhex-asm, without -fvtable-thunks: virtual calls use {delta, index, pfn}
entries.

The source change, and the measured result before and after (scores, the judge used): over 100 functions compiled
byte-identical in a local compare (not the app judge). What mattered:
- try old_agbcp first; plain agbcp differs on some by register or operand order only;
- `goto out;` instead of `break` keeps the flag that guards a `new` cleanup on the stack;
- spill slots follow the order values were created, so declare the index and reused variables at the top;
- `static inline` getters are evaluated before the real calls in an argument list;
- label constructors and methods with __asm__("name"); a label on a destructor is ignored, so name the mangled
  symbol when linking;
- each `new` region costs 0x30 stack bytes.

Failed experiments that would otherwise be repeated: the pack's default -fno-exceptions and -fvtable-thunks do not
match these functions.

What is controlled evidence and what is one function: the compiler and flag choice is seen across many functions; each
source-shape note comes from one or a few.
