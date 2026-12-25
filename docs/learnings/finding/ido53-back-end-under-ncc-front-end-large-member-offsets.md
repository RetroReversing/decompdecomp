---
title: IDO 5.3 block copies with a separate 0x7FFF base at each use need the NCC front end over the 5.3 back end
kind: finding
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-25
---

What it looked like: C++-like code (virtual calls) with block copies through `$at` (`lw $at; sw $at`, which IDO 5.3
writes and 7.1 does not) and members past 0x7FFF, whose base is added again at every use
(`addiu $a0, $s1, 0x7FFF; lw $t6, 0x14CD($a0)`). Neither `ido-5.3` nor `ido-7.1-ncc` gives both; `ido-5.3-ncc` does.

- IDO 5.3's `cfe` lowers a member past 0x7FFF as an address increment and a load at 0, so `uopt` shares one
  `p + 0x8000` between the uses. About 45 spellings of the C all share it (best 1755).
- `ido-7.1-ncc` (the C++ front end `edgcpfe`) writes the load with its full offset, and the base is added at each use,
  but the 7.1 back end copies blocks through a `$t` register: 30, only those copy registers left.

The experiment: the same C through 7.1-ncc's `edgcpfe`, then IDO 5.3's `uopt`, `ugen` and `as1`, run by hand. Every
instruction equals the target's, for `aero-fighters-assaul/func_802C9108` and its sibling `func_802C8FA0`.

Two more functions of the game, by the same hand run, with other signs:

- `func_802F1444` (269 instructions): `switch`es as `beq` chains in source order, which 5.3's `cfe` writes as jump tables
  (19120), beside `$at` block copies, which 7.1-ncc does not write (130, only copy registers). Mixed: every instruction equal.
- `func_802B7B80` (738 instructions): a parameter reloaded in a block of its own at a guarded arm's end. Mixed: every
  instruction equal. Plain 5.3 needs an empty statement there and is then exact, so this one is matched
  (`ido53-status-display-draft-to-zero`).

Since then the app has the profile `ido-5.3-ncc`, and `func_802C9108`, `func_802C8FA0` and `func_802F1444` are recorded as
matched under it, linked and byte-identical. It says which front and back end fit, not that the game shipped this exact mix.

Failed experiments: casts, record views, arrays, pointer locals and split offsets under 5.3's `cfe`; none stops the
shared base. Do not repeat them on a function with both signs.

Another sign of the same mix: `aero-fighters-assaul/func_802F1444` has a 6-case `switch` written as a chain of `beq` in
source order (the C++ front end's form) beside block copies through `$at`. Run by hand the same way, every instruction
equals the target's; 130 under `ido-7.1-ncc`, 19120 under `ido-5.3`, and 0 under the `ido-5.3-ncc` profile.
