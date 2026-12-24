---
title: record base assigned in a member test, element address in its own local
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A score table drawer of 138 instructions in an N64 game. In a counted loop, one arm of the body tests a member of a
global record and passes a drawing call the address of the loop counter's element of an array inside that record.
The target keeps only the record's `%hi` in a saved register, builds the full address in an argument register in the
test's delay slot and adds a strength-reduced byte offset to it.

The source change, and the measured result before and after (scores, the judge used):

The app's judge. `if (G.active != 0)` with `&G.names[i]` written in the call: 974 (GCC walks a pointer and keeps one more
saved register, so the frame is 8 bytes larger).

- `if ((rec = &G)->active != 0)` with `rec->frame` and `rec->names + i` in the call: 480.
- `elem = G.names + i;` in its own local, plain test: 999.
- Both (`if ((rec = &G)->active != 0) { ... elem = &rec->names[i]; draw(.., elem, ..); }`): 0.

The loop was `i = 0; while (1) { if (i >= n) break; ...; i++; }` with `i` reused afterwards as a flag; `for` and
`while (i < n)` scored 1940. Repair: decomp-repair rule `condition_record_base_element_address_local`.

Failed experiments that would otherwise be repeated:

`(u8 *)&G + (i * 0x18 + 0x34)` and `&((u8 *)&G)[...]` score the same as the subscript (974). An explicit offset
variable stepped in the loop: 1209. `rec = &G;` as a statement inside the arm instead of in the test: 694.

What is controlled evidence and what is one function:

One function; the scores above are measured. The pass that decides it was not traced.
