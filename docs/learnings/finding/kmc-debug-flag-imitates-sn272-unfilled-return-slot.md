---
title: "KMC GCC -g imitates SN GCC 2.7.2's unfilled return slot: judge the saved best under sn-n64-272-0006"
kind: finding
compiler: sn-n64-272-0006 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-21
---

An N64 game whose project default was KMC GCC 2.7.2 (`-G0 -mips3 -mgp32 -mfp32 -O2`) had 323 matches recorded with
`-g` added. `-g` leaves the last `jr $ra` slot unfilled (score 220 -> 60 on one of them), as SN's assembler does, so small functions
match under both. The rest of the game stalled at 60 to 120 under `-g`, on rows no C could move:

- `lui $a2,%hi(f); addiu $a1,$zero,1; addiu $a2,$a2,%lo(f)`: another instruction inside the pair of one `la`;
- one load, `move` or prologue `sw` a row or two away from its place, everything else equal;
- `$s1` and `$s2` exchanged between the first argument and a loop counter.

Seventeen of the nineteen open functions tried in that state were exact under `sn-n64-272-0006` with the same flags
and either the saved C unchanged (14) or one small edit (3):

| functions | KMC -g | sn-n64-272-0006 | edit |
|---|---|---|---|
| 14, eight of them one instruction sequence | 60, 65, 120 | 0 | none |
| 2 countdown loops | 65 | 5, then 0 | the counter is `s16` (`i -= 1; ... i > 0`), not `t = i - 1; i = t; (t << 16) > 0` |
| 1 release routine | 70 | 10, then 0 | the loop's counter and pointer are set after the last call before the loop |

The builds are not interchangeable under these flags: of six of the functions, `sn-n64-272-0004` left four at 100, 60,
65 and 120 where `-0006` gave 0, 0, 5 and 0, and `sn-n64-272-0001` was no better than KMC `-g` on any.

The other two are the chunked host read and write of SN's library (commands 0x505 and 0x606), 60 under KMC `-g` and
100 under `-0006` with the search's fences. Exact with an early exit that restores the interrupt mask and returns
(`if (n == 0) { osRestoreInt(mask); return done; }`) and the transfer call in a one-shot scope
(`do { n = f(...); } while (0);`). With `break` in place of the exit: 90; without the scope: 40 (the read). The one-shot
scope is what gives the first argument its register before the hoisted 0x8000: a hypothesis for the source is a macro.

No new repair was needed. From the saved best under this profile `prove_chain.py --families all` reaches 0 on all five
that needed an edit: `loop_weight_scope` (10 -> 0), `goto_loop_weight_fence` (5 -> 0), and `fenced_update_after_call`,
`run_weight_scope`, `local_weight_ladder` (100 -> 40 -> 20 -> 0).

Failed: rewriting the C of the `-g` near-misses. The rows are the compiler's; judge the saved best under each
`sn-n64-272-*` build before editing it, even when hundreds of neighbours are recorded under KMC `-g`.

Evidence: one game, the app's exact judge.
