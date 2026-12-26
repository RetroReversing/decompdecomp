---
title: GBA cheat device near-misses under camelot-gcc that are exact under gcc-3.0-gba
kind: finding
compiler: gcc-3.0-gba -O2 -mthumb -mthumb-interwork
evidence: observation
date: 2026-12-26
---

codebreaker-usa-unl (GBA cheat device, Thumb), whose profile was `camelot-gcc -O2 -mthumb -mthumb-interwork
-mcpu=arm7tdmi`. Trial profile: the same flags with `gcc-3.0-gba`, through `compiler_experiments`, then `suggest`
(that function only).

- sub_08006D20 (46 instructions): the unchanged m2c draft, 920 under camelot-gcc, 0 under gcc-3.0-gba. A typed
  `switch` rewrite of it scored 1320 to 1510 under camelot-gcc and 0 under gcc-3.0-gba.
- sub_080062BC (88 instructions): 1996 under camelot-gcc for the draft, 862 under gcc-3.0-gba. `prove_chain.py
  --families all --toolchain gcc-3.0-gba` from the draft reached 0; that same C scores 1580 under camelot-gcc.

Failed experiments: the chain under camelot-gcc stopped at 510 on sub_08006D20 (the whole run, no cap). agbcc and
old_agbcc gave no score for either draft.

Evidence: two matches here. So on this program, judge the draft and run the library chain under gcc-3.0-gba
before editing C by hand. It does not show which compiler built the other functions.
