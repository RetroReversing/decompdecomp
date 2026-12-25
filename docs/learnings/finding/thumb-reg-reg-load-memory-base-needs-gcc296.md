---
title: ldrb rD,[rB,rI] from a base loaded from memory comes from GCC 2.96 and 3.0, never from agbcc
kind: finding
compiler: camelot-gcc (GCC 2.96) -O1 -mthumb
evidence: verified
date: 2026-12-25
fix: agbcc keeps an `adds` before the load; judge the C under camelot-gcc -O1 -mthumb (no -mthumb-interwork when the target ends `pop {.., pc}`), then keep the loaded index, the mask and the result in one local.
---

What the function (or case) looked like and the exact compiler and flags:
A 21-instruction Thumb leaf in a game built with `old_agbcc -mthumb-interwork -O2`: a two-level byte lookup, with
`ldrb r0, [r5, r3]` and `ldrb r0, [r5, r1]`, where `r5` is a pointer just loaded from a record, and a
`pop {r4, r5, pc}` return. Its best was 565, and 255 under `agbcc -O2` without interwork; both keep `adds` before each load.

The rule, from the compilers' own sources:
- agbcc (`gcc/thumb.h`, `GO_IF_LEGITIMATE_ADDRESS`) accepts REG+REG only under `reload_completed`. After reload only
  `reload_combine` (`reload1.c`) writes that form, and it asks for `GET_CODE (SET_SRC (prev_set)) == CONST_INT`, the
  instruction just before the sum. A base loaded from memory never passes (gba-reload-combine-constant-base-reg-reg has
  the constant case).
- GCC 2.96 (`gcc/config/arm/arm.h`, `THUMB_GO_IF_LEGITIMATE_ADDRESS`) has the same test without `reload_completed`, so
  ordinary C gives the form.

The source change, and the measured result before and after (scores, the judge used):
The app's judge, `-mthumb` with no interwork. The saved C unchanged:

| compiler | -O1 | -O2 |
|---|---|---|
| agbcc, agbcc-fe8j | 255 | 255 |
| old_agbcc, prodg-gba-2.95.2 | 305 | 355 |
| camelot-gcc, gcc-3.0-gba | 30 | 300 |

The 30 was one register: 2.96 gave the loaded index and the mask `r3`, the target `r0`. One `u32` local for the index,
the mask and the result takes `r0`, which the return value prefers:

```c
value = cells[block]; cells = rec->shapes; value <<= 4; cells += value;
...
value = 3; y &= value; y <<= 2; x &= value; x += y; value = cells[x]; return value;
```

- all of it, returning `u32`: 0 under camelot-gcc and gcc-3.0-gba, at -O1, and at -O2 with -fno-schedule-insns
  -fno-schedule-insns2;
- `cells += value << 4` in one statement: 10; the literal 3 in both masks as well: 25; a `u8` return: 30;
- -mthumb-interwork added: 210; -O2 with its schedulers: 270.

Failed experiments that would otherwise be repeated:
The reused local under agbcc -O2: 245. The lookup as one expression with a 2D table: 550 at best under 2.96, 1180 under agbcc.

What is controlled evidence and what is one function:
The address rule is read from the sources and agrees with every compile above. The register step is one function.
The match does not show the game was built with GCC 2.96. The function starts at an address that is 2 modulo 4, while these
compilers align every function to a word (`FUNCTION_BOUNDARY 32`): none of the game's 1,051 other matched functions starts
there, 87 of its assembly functions do. Its neighbours on both sides read registers their caller never passed. The original was very
likely hand-written, and the match is C that gives the same bytes.
