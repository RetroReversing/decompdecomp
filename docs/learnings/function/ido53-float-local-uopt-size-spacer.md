---
title: IDO 5.3 effect-spawner: struct copies through $at name the compiler, and a float local that uopt colours before two hoisted constants needs three more blocks in its range
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 160-instruction N64 effect spawner (`aero-fighters-assaul` `func_802C1660`): two 16-byte table copies into the frame,
a world-matrix call, one effect spawned and configured, then a 4-iteration loop that spawns four effects and sets
vector and float properties on each (floats `0.0f 2.0f 5.0f 20.0f 600.0f` and one global float read before the loop, all kept
in `$f20..$f30` across the calls). The saved profile was `ido-7.1 -O2` (best 3201; 966 under `ido-7.1-ncc`). The target's
table copies use `$at` (`lw $at,0($t7); lw $t0,4($t7)`), the 5.3 block-copy idiom, where 7.1 and 7.1-ncc write `$t9,$t8`.
A matched neighbour 78% similar in code (`spawnActorBurstEffects`) was already `ido-5.3`: read the profile of the matched
neighbours before trying other compilers.

The source change, and the measured result before and after (judge: `fast_judge.py`, then the app):

| Source | Compiler | Score |
| --- | --- | ---: |
| m2c-style best (`s32 sp9C[3][4]`, goto loop) | ido-7.1 -O2 | 3201 |
| same | ido-7.1-ncc | 966 |
| typed rewrite from the assembly (frame locals in descending order, one `s32 *` reused for the first result) | ido-7.1-ncc | 185 (only temps and float-constant rows left) |
| twin's spelling: `F32x4` table locals copied by struct assignment, `s32 flash; s32 sparks[4]`, `for (i < 4) sparks[i] = ...`, `/ 2` and `* 2` as int literals | ido-5.3 | 1169 |
| `fs5 = D_80341AE0;` as a local after the first `if` (a direct read in the loop only hoists its address into `$s5`) | ido-5.3 | 30 |
| three `goto Lk; Lk:` lines between that assignment and the loop | ido-5.3 | **0** |

- 5.3's cfe folds `x / 2.0f` to `x * 0.5f` and `x * 2.0f` to `add.s`; writing the literals `2` as ints keeps `div.s` and `mul.s` as the target has them.
- The last 6 rows were float registers: the target holds `600.0f` in `$f26`, `20.0f` in `$f28` and the global's value in `$f30`.
  uopt colours a non-leaf function's values by priority = (loads + stores, x10 per loop level) / size, size = (blocks - 2) / 4 + 2
  (docs/learnings/finding/ido-uopt-register-priority-and-order.md). `ido_stages.diagnose` (the allocation listing builds,
  `ido-5.3-listing`) showed the local at 2.75 (1 store + 1 load, size 4) against 2.5 for each hoisted constant, so it took `$f26`.
  Three extra blocks in the local's range alone (size 5, 2.2) put it last. A spacer inside the loop body changes every loop value's
  size (the counter fell behind the element pointers: `$s1..$s3` swapped, 60 and 45); assigning the local before the first `if`
  also reaches size 5 but its `lwc1` then sits before the `beqz` (190).
- Scaffolding: the `goto` chain compiles to nothing; it only adds blocks. No natural spelling of that range was found (`while`,
  `do/while`, `i != 4`, `continue`, empty `if`s, `const`, `register`, declaration order, a `static` copy all left it at size 4 or 5 in
  the wrong place).

Failed experiments that would otherwise be repeated:

- `ido-5.3-cxx` could not be tried (the Linux runner was not ready); `ido-7.1-ncc` never produces the `$at` copy temps.
- Direct read of the global inside the `if` in the loop (1169: address hoisted to `$s5`, an extra saved register).
- `extern const`, a tentative definition, `static` (the app renames the symbol: 1309), the local declared in six positions, `register`.

What is controlled evidence and what is one function: one function; the allocation arithmetic is read from the listing builds
and the rule in the finding above. The profile change (ido-7.1 to ido-5.3 for this function) was applied through the app's
compiler trial.
