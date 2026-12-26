---
title: Four typed rewrites and what decided each: scaled call arguments, a repeated case body, a u16 group size, one matrix pointer (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

Four functions of one N64 game, SN GCC 2.8.1, flags above, all matched in the app. Three came from a plain typed
rewrite of the target; for the fourth (the hit effect) one edit to the saved best was enough.

The source change, and the measured result before and after (isolated byte judge; the app's match confirms each 0):

| Function | Saved best | What decided it | Score |
|---|---|---|---|
| glyph draw, 105 instructions | 595 | `px = E1; py = E2; px *= SX; py *= SY; f((s16) px, (s16) py, ..)` instead of both products in the call | 3572 -> 0 |
| the same | | the top bit of a loaded word tested as `u32 b : 1` with `b != 0`: `slti $v0, $v0, 0`; `*(s32 *) p < 0` gives `srl $v0, $v0, 31` | 200 -> 0 |
| hit effect, 254 | 650 | `if (x == 1) { A return; } B return;` as `switch (x) { case 1: A return; case 3: B return; default: B return; }` | 650 -> 0 |
| polygon display list, 505 | 18690 | a u16 local: `per = 32 / n; per *= n;` instead of `per = (u16) (32 / n) * n;` | 985 -> 0 |
| muzzle position and shot, 408 | 14525 | one `f32 (*rot)[3]` set in both arms and handed to the inlined transform, instead of the two arrays | 7375 -> 0 |

How each shows in the target:

- Scaled arguments: every instruction is right and only the order is not. The address chains of the call (`lui`, `sll; sra`,
  `sw` to the outgoing stack) stand in another order round the float work.
- Repeated case body: `li $a3, 1` where ours has `move $a3, $v0`, `$v0` holding the 1 that was just compared.
- Matrix pointer: both arms read the matrix through one saved register, set from `%hi/%lo` in one and from
  `addiu $s0, $sp, N` in the other, and each result row is stored before the next row's loads.

Failed experiments that would otherwise be repeated:

- Glyph draw: float locals set in one statement each (`px = E1 * SX`), only one of the two values in a local, the width
  and height in locals too, inline helpers for the call, C++: 730 at best. Forming the table's address in a local first gave
  895 and is not needed.
- Hit effect: a 64-bit parameter or a 64-bit constant in the compare: 5306, or no change.
- Muzzle position: the pointer set before the call that fills the frame matrix leaves 320 (two address moves
  exchanged); setting it after that call gives 0.

What is controlled evidence and what is one function:

Each score is one function, measured by changing only that edit in otherwise exact C (the hit effect: from the saved best).

The reasons are read from the compiler's source and pass dumps, not proved apart. A pseudo set twice is not a "birth" to
the first scheduler (`sched.c`), so it gets no top priority. `reload_cse_regs` (`reload1.c`) forgets what registers hold at
a label, and the label of a repeated case body is there until cross-jumping merges the copies after it. A pointer set
in two arms has no single known base, so loads through it cannot pass stores to the frame.

The value of the hit effect's second case label leaves no trace in the target: 3 and 5 both give 0, so 3 is a guess.

The repairs are JSON rules in decomp-repair (#6794 and `word_sign_test_as_bit_field`); the matrix pointer is on the repair list.
