---
title: a display list's commands written from the words the target stores
kind: finding
compiler: KMC GCC 2.7.2
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. A function builds an N64 display
list of 21 commands. The saved C kept each command's pointer in a local (`p0 = gp++; p1 = gp++; ...`), had some words on the wrong command and
one command missing. Fitting it to the target and the library's families could not reach the SDK macros from there, because a macro is only
recognised by its exact words.

The source change, and the measured result before and after (scores, the judge used): `app/twin_packets.py` reads the runs of commands from the
stores the target makes through one pointer (two words a command, eight bytes apart, in one straight piece of code), and replaces the lines that
wrote them with a block a command, `{ Gfx *g = cur++; g->w0 = A; g->w1 = B; }`. A word that was right keeps its text. Then
`block_packets_as_gbi_macros` folds the blocks, and then the usual fit runs. App judge: 4940 before, 2680 with the fit alone, 2620 with the
blocks unfitted, 0 with blocks, macros and fit in that order.

Failed experiments that would otherwise be repeated:
- Fit first, fold after: 1895. The fit changes a word for a register's sake (0xE6000000 became 0xF0000000), and then it is no command's word.
- Runs are cut at branches because a list built on several ways writes the same offsets on each. The cut is not free: one function scored 7635
  with a run read across a branch and 9305 with it cut. The two were not compared on more functions.
- Taking every word whose top byte is a command: the second word of a combine command (0xFFFCF279) looks like one, and cost the run its last
  command (1275 instead of 0). Commands of one run share their offset modulo 8.
- `x + -1 + 1` from a constant written as unsigned kept a texture load from being recognised; `x - 1` folds.

What is controlled evidence and what is one function: the match is one function. On other open functions the step made some closer and some
farther than the fit alone, so the autopilot keeps its result only when it is closer (numbers in the pull request). Not read: lines that are
already macros (`gDPPipeSync(cur++);`), and a cursor written as a cast of another global.
