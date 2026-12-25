---
title: a GBA sound library's DMA restart holds an inline-asm delay (mov r3, r3 and three nops) that no C gives
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
fix: `adds r3, r3, #0` (0x1C1B) and three `mov r8, r8` between two writes to a DMA control register are an asm statement; write the rest as plain C, show the four rows with needs_inline_asm (no_effect) and stop.
---

What the function (or case) looked like and the exact compiler and flags:
Three functions of a sound library linked into a GBA game (its start, stop and per-frame DMA restart), built with the
game's own `old_agbcc -mthumb-interwork -O2`. Each writes 0x8640 and then 0x0640 to DMA1CNT_H (0x040000C6), with
`adds r3, r3, #0; mov r8, r8; mov r8, r8; mov r8, r8` between the writes, whatever r3 holds. Those are `mov r3, r3`
and three `nop`s: a wait for the DMA to stop. In a scan of the program's functions the 0x1C1B word is in these three only.

The source change, and the measured result before and after (scores, the judge used):
Two plain `volatile u16` stores with nothing between them, and ordinary C for the rest, give every other instruction
of all three (the judge's diff: only the four delay rows, plus pool loads that move by the missing 8 bytes). The setup
function went 1000 -> 700 in the app. The other two score worse than older, wrong drafts (1400 against 1215, 1700
against 1545), because the 8-byte shift misplaces the pool's relocations. Judge such a function by its rows, not its
score.

The edits that got the rest right:
- the eight writes that clear the FIFO: `for (i = 0; i < 8; i++) *(volatile u16 *)0x040000A0 = 0;`. Counting down in
  the C puts the counter's start before the two hoisted values (910 -> 700;
  agbcc-countdown-loop-counter-init-after-hoisted-invariants);
- a state word tested twice and loaded twice is a `volatile u32` member.

Failed experiments that would otherwise be repeated:
Library family sweeps by earlier sessions found no child for the setup function's delay. No C without asm was found for it.
The compiler's source says why there is none: agbcc-hi-register-nops-and-mid-body-push-need-asm.

What is controlled evidence and what is one function:
The rows are the app's judge on three functions of one game. With inline assembly allowed for them and the delay in
one asm statement, all three score 0 (agbcc-hi-register-nops-and-mid-body-push-need-asm).
