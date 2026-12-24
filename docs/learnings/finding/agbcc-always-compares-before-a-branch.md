---
title: agbcc always writes a cmp before a conditional branch, so a branch on the flags of subs, adds or lsrs is hand-written
kind: finding
compiler: agbcc, old_agbcc
evidence: verified
date: 2026-12-24
fix: A Thumb target that branches on the flags of `subs`/`adds`/`lsls`/`lsrs` with no `cmp` or `cmn` between, or a leaf that saves only `{lr}`, is hand-written; list it and stop, no spelling or profile gives it.
---

What the function (or case) looked like and the exact compiler and flags:
A GBA game built with `old_agbcc -mthumb-interwork -O2`. About 165 of its functions sit in one run of hand-written
code, and some of them set every register they read, so the usual test (reads r4-r7 it never set) says nothing.
Loops there close with `subs r7, #1; bne` or `subs r3, #1; bpl`, and tests are written `lsrs r1, r0, #0x1a; bne`.

The source change, and the measured result before and after (scores, the judge used):
No source change. A read-only scan of the whole program (pool words skipped) counted each sign:

| Sign | 870 matched functions | 212 open functions |
|---|---|---|
| conditional branch right after a flag-setting instruction, no `cmp` | 0 | 83 |
| leaf that pushes only `{lr}` | 0 | 6 |
| returns `mov pc, lr` | 0 | 66 |
| `ldrb`/`ldrh`/`strb`/`strh` with register + register | 1 | 42 |
| returns `pop {.., pc}` | 5 | 99 |

The rule (agbcc's `gcc/thumb.md` and `thumb.h`): only `cmpsi`, `tstsi` (written `cmp rN, #0`) and `cmnsi` set the
condition codes, and `NOTICE_UPDATE_CC` only ever clears what is known about them, so final.c has nothing to drop a
compare with, whatever the instruction before it did.

A matched countdown ends `subs r0, #1; cmp r0, #0; bge`. All 83 open ones are in the hand-written code or are libgcc's
assembly divide routines. The last two rows are weak signs: compiled C can give both
(gba-reload-combine-constant-base-reg-reg, agbcc-pop-pc-means-no-interwork).

Failed experiments that would otherwise be repeated:
A tile lookup in that code kept two register + register byte loads through about 16 attempts and every
agbcc/old_agbcc level; its best was 255 under agbcc -O2 without interwork.

What is controlled evidence and what is one function:
The rule is read in agbcc's source (one source, both compilers); the counts are one game. A function matched through a dropped
argument can still sit in such code (one five-call wrapper did), so a match beside it proves nothing about the rest.
