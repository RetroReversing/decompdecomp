---
title: a movement state machine: words stored to the frame and never needed, a chain of value copies, a dead halfword load
kind: function
compiler: SN GCC 2.7.2 build 0006 (sn-n64-272-0006), -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the code looked like: a three-way `switch` of an N64 puzzle game, 164 instructions, that moves a sprite by a 16.16 fraction and
grows it. The best kept C was m2c's draft at 5266. Written again from the target with the inline setters of the game's matched
sprite code, then these steps (each score is the finished C without that one step; the app's judge; recorded as matched):

| what the target shows | the C | without it |
| --- | --- | --- |
| `sw $v1, 0x10($sp); sw $a1, 0x14($sp)` right after two `lh`, the registers used on | the locals are set through pointers, `s32 *x = &px; *x = o->pos.x;` (an inline getter) | 1518 |
| `sh $a1, 0x5a($s0); move $v1, $a1; move $v0, $v1`, each copy stored | every later store reads the first member back: `o->k = s; o->sx = o->k; o->sy = o->k; o->spr->sx = o->k;` | 1000 |
| `lhu $a3, 0x28($s0)` read by nobody, before a call of one argument | `o->pos.x += 0;` beside `o->pos.y += ..` (a move macro with dx 0) | 480 |
| `lh $a1, 0x56($s0)` before `sh $a2, 0x58($a0)`, not after | the call argument's local is one that the other cases also set | 275 |

A record pair for the words (`setv(&p, x, y)`) is 1825: the second word is read back from the frame at once, and the read after the
sprite's store cannot move above it. For the last row, a local set once is scheduled next to its use; that it is
`reg_n_sets == 1` in sched.c's `birthing_insn_p` that decides is a reading of the source, not traced. Shared with a `u16`
local 200 (`lhu`), with the `pos.x` reads 240.

Failed for the copies: chained assignments, inline setters taking the value, `set(&o->scale, s, s)` (1150 to 1680 at that stage,
rereads 680). Library: decomp-repair #6248, `word_pair_read_through_out_pointers` (1635 -> 275) and
`stored_halfword_run_reread_from_member` (1000 -> 0). The dead load and the shared local are on the repair list.
