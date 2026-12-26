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
farther than the fit alone, so the autopilot keeps its result only when it is closer (numbers in the pull request).

Second case, a matched look-alike (89 %) whose macros set other modes: 731 instructions, same compiler and flags. What it took, app judge:
- The start had the cursor's global renamed to the flags' global, because pairs of uses with the same address were not counted: 53503 (fitted
  43842). With the name most uses agree on: 19391.
- The stretch of commands that differs, one `if` against the target's four, written whole from the last command both have to the next, guards
  included: 3305, fitted 1695. Left to the fit's single steps the same stretch came out in pieces: 14310.
- The macros' arguments: `x << 2` as `(x + 1) << 2`, the offsets read from the numbers that are new in the target's word: 150.
- A number in the scissored rectangle macro that also belongs in the plain one: the compiler merged the two arms' last command, so its word is
  seen through one of the two macros only: 0.
