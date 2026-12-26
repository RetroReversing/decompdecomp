---
title: A byte global read again at every use, with a dead first load and andi 0xFF after lbu, is volatile (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

An N64 graphics-task builder (134 instructions, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`) picks one of two buffers
by a byte global that a neighbouring thread's code shares. Three signs in its target, together:

1. The first load of the byte is dead: its register is overwritten before anything reads it.
2. Two loads of it follow each other with no store between, and more follow in the same block.
3. `lbu` is followed by `andi 0xFF` where the byte is an index used more than once or an address: the zero extension
   stays apart from the load.

The same typed source scores 0 with `extern volatile u8 cur;` and 5770 with `extern u8 cur;` (`fast_judge.py`); nothing else in it
is volatile. The dead load was an initialiser, `Task *t = &state.tasks[cur];`, set again later: the address is deleted, the
volatile read stays, and the record's base is in a register from there on (the same source with a dead `state.gfx[cur]`
in its place 4196). The size scaled in place (`n *= 8;`) was the last edit (645 -> 0).

The source is **not** recorded as a match: this project allows `volatile` on RAM only in functions the user named, so it waits
in the function's note. The compiler reasons (flow keeps a volatile load, cse and combine leave it alone) are inferred from the
output, not traced. A dead load alone is weaker evidence: identical `if` arms can leave one too
(dead-load-kept-by-nested-identical-arm-guard.md). The comparison is controlled; the function is one.
