---
title: Two elements of a pointer table read through a static inline accessor leave the unread 8-byte frame slots (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

The 394-instruction N64 pause screen of `kmc-pause-screen-one-window-record-frame-left`: every instruction and register right,
the frame `-0x58` against the target's `-0x70`. It copies the shown frame buffer to the other one twice,
`memcpy(T[i], T[i ^ 1], size)`, with `lui; addu; lw %lo(T)` at each of the four reads.

The source change, and the measured result before and after (scores, `fast_judge.py`, then the app):

| how the pair is read | score | frame (target `-0x70`) |
| --- | --- | --- |
| `extern void *T[]; T[i], T[i ^ 1]` | 2113 (the address held in a register) | `-0x60` |
| `extern struct { void *p; } T[]; T[i].p, T[i ^ 1].p` | 18 | `-0x58` |
| one read plain, the other through the record | 18 | `-0x60` |
| `static inline void *frameBuffer(s32 i) { return T[i]; }` on the record's member | 18 | `-0x58` |
| the same accessor on the plain table | 0 | `-0x70` |

So the accessor gives the reads the record's code and the frame's three missing slots at once, with nothing written for the frame.
decomp-repair rule `table_element_pair_arguments_inline_accessor` does it from either form (18 -> 0, 2113 -> 0).

How to look for such a slot: `passes.py CAND.c` lists pseudos allocated `(temp)` and live with no hard register; the `flow`
dump shows the insn that set each. Here the two already in the best were the entry tests of the two `for` loops (`slt` of a counter
known to be 0, which combine turns into `blez`). The target's frame said three more of the same kind were missing.

Failed experiments that would otherwise be repeated:

All left the frame at `-0x58`: the `% 5` and button tests as `> 0`, `== 0`, `< 1`; the size as `* 16 / 8` or `* sizeof(u16)`; an
unsigned index. An inline function for the whole copy scored 2523 (records) and 4478 (plain table). `T[1 - i]` 953. The cancelled
terms of the earlier entry (`(x + w) - x`) also reach 0 but are not the source.

What is controlled evidence and what is one function:

One function, each row scored on its own. Which pseudos the inlined reads leave was not traced in the dumps.
