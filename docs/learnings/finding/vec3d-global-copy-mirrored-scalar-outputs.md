---
title: A record's Vec3d copied to a global, then mirrored into three scalar globals
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281), -G0 -mips3 -O2 -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

SN GCC 2.8.1, `-G0 -mips3 -O2 -mfp32`. A function takes a record holding two `f64` triples. Each is copied into a
global triple (`lw`/`sw` three registers at a time through a base register), an offset is added to `x`, and the triple is
written back out mirrored: `x`, `-y`, `z` to three neighbouring doubles, each loaded and stored through `lui $at`.

The source change, and the measured result before and after (scores, the judge used):

- Input triple: `Vec3d` members of a typed parameter, copied by struct assignment (`G = rec->eye;`).
- The add: `G.x += 72.7;` (a literal, not an extern read).
- Outputs: three separate `f64` externs, not a `Vec3d`; `y` and `z` read by their own address names, not as `G.y` and
  `G.z`; statements in the order `x`, `-y`, `z`.

That source is 0 in the app's judge. The machine draft's saved best, which copied six `s32` words through offset casts,
was 1255 on the same profile.

Failed experiments that would otherwise be repeated:

- `Vec3d` outputs (`out.x = G.x; ...`): the compiler puts the output address in a register (4730 to 4830).
- `y` and `z` read as `G.y` and `G.z` with scalar outputs: 1930.
- Statement orders other than `x`, `y`, `z`: 160 (`z, y, x`), 1060 to 1300 for the rest.

What is controlled evidence and what is one function:

One function, verified by the app's judge. The order and spelling results are measurements on that function.
