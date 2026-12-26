---
title: A global member the target loads twice by lui/lhu %lo, with no addiu, belongs to a record that starts below it
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 62-instruction N64 display-list leaf (func_8006C494) that clears the depth buffer from the screen's size. The target
loads the width halfword at two places, each with its own `lui`/`lhu %lo`. Declared as `extern u16 D_x2[3]`, the same
two reads shared one address register (`lui; addiu %lo; lhu 0(r)`), which moved most registers. Another global of the
same function, a word array, does share its register in the target.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge`, on the source written with the gbi macros:

- halfword array at its own symbol, flag byte 0xE above it as a separate extern: 1215
- one record at the array's own symbol, flag byte included: 1020
- one record two bytes lower (the word boundary), array and flag byte as members: 0 (the app's judge: byte-identical)

The member is then a symbol plus a constant instead of a bare symbol. The likely reason is that GCC's cse shares the
register of the bare symbol only; this was not traced in the compiler.

decomp-repair rule `halfword_array_record_from_word_below` (#6620). From the saved best: 1455 -> 1010, then
`gbi_command_byte_first` -> 0.

Failed experiments that would otherwise be repeated:

- the record below the array but the flag byte left as its own extern: 1215, no change
- two scalar externs: 2300 or more (the load is not repeated, a store through the packet pointer does not alias it)
- `adjacent_globals_record` starts its record at the lowest declared symbol, which is the 1020 form

What is controlled evidence and what is one function:

One function. A matched neighbour reads the same halfwords from a plain array and also loads them by symbol; it reads
a later element first, so the plain array is not always wrong.
