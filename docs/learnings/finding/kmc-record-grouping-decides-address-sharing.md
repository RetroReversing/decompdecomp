---
title: which globals share a record decides load order and whether an address is held in a register
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Functions of an N64 racing game under their own profile, `-G0 -mips3 -mgp32 -mfp32 -O2`. Each was written from the
target with typed records and still differed in how it read globals that are neighbours in memory: a `lw` of a list
head above a `j` instead of in its delay slot, `lui`/`addiu` of a message queue held in a saved register across a
loop, loads that would not stay between stores through a struct pointer, or one base register for a block of settings
where the target writes `lui`/`lw %lo` for every read.

The source change, and the measured result before and after (scores, the judge used):

fast_judge, then the app's linked judge for each 0.

- Two list heads and the message queue behind them as one record, `struct { Node *head[4]; OSMesgQueue lock; }`, used
  as `&R.lock`: 2595 -> 0 in a 200-instruction thread entry and 120 -> 0 in its sibling.
- A lone `extern u32 count` as the member of a record: 735 -> 0.
- Seventeen settings read by a viewport setup: all scalars 5735, one record from the lowest symbol 5255, three
  records by address cluster 2755. With one record GCC forms one member's address and reads the others relative to it
  (`lw $a2, -0xa10($t5)`); with scalars the loads move across the stores through the struct pointer. Separate records
  give the target's form: in order, each with its own `lui`. One-member records give the same 2755.
- The other way round, a target that has `addiu $a3, $a1, -0x29e4` between two globals' addresses says that both are
  members of one record (a save-file loader matched that way).

The rest of the viewport function (2755 -> 0) was two more things: `(c + n / 4 + 1) * 4` with `n / 4 + 1` in a local
first (GCC folds the 1 onto `c` otherwise), and constant floats stored through a `do { p->f = (v); } while (0)` setter
macro, whose loop notes keep the constant's load below the earlier stores and raise the pointer's register priority.

Failed experiments that would otherwise be repeated:

- The queue as a scalar, array or `u8` extern of its own beside scalar list heads: 2595 each time.
- `c - (-(n / 4) - 1)`, `c + (1 + n / 4)`, unsigned or `s16` casts of the quotient: none keeps the order of the adds.
- One function-wide pair of locals for the quotients of both axes scored 9885; one local for both, or block locals,
  reach 0.
- The macro on every float store, or around every group of stores, gives the wrong register order (340 and 455).

What is controlled evidence and what is one function:

The groupings were measured alone on one base in each function. That separate records behave like one-member records
rests on the one viewport function.
