---
title: a matched look-alike's C is fitted by marking its tokens and compiling it again
kind: finding
compiler: gcc-2.7.2-kmc -O2, sn-n64-281 -O2, ido-7.1 -O2
evidence: controlled
date: 2026-12-25
---

A function whose instructions are 70-97 % those of a matched function in the same game usually differs from it in numbers:
other member offsets, constants, strings and globals, and a statement more or less. The aligned instructions say which
number is wrong, not which token of the C wrote it (`1` is written ten times, `0x24` is a field of two records). Aligning by
value is ambiguous exactly there, and that is where the renamed look-alike (`twin_drafts`) stops.

**The rule: give every token a value of its own and compile once more; the instruction that changed names its token.**

- A string becomes `extern char mark_k[]`, a global used for two things gets an extern per use: the relocation names the token.
- Each record gets a leading `char push[0x400 << k]`: how far an access moved says which record it goes through, so each member can
  move to where the target reads it. Where the compiler set a loop's pointer past the start of its record, the pointer moves with the
  push and this reads nothing; there the line that names one member decides.
- A literal becomes a number that builds the same way (one instruction or two). Not a power of two beside `*`, `/`, `<<`: it
  builds a shift, and its mark a chain of them; there the shift count on the statement's line decides.
- KMC GCC's `-g` writes other code than without it, so lines read from a `-g` build are lined up with the real one by
  instruction kind. SN's GCC writes no line table the app reads: KMC GCC's `-g` build of the same C names the lines near enough.
- Compare candidates without their register rows. Dropping a statement renumbers every temporary after it in IDO, so a right edit
  can score worse; the closest score seen is still what is kept.
- Build under the look-alike's settings. In one KMC game nearly all neighbours were `-O2 -g` in a project set to `-O2`.

Measured with matched functions treated as open (a sample not used while writing it: 280 functions with a matched look-alike of 70 % or
more, 40 from each of seven N64 games, two of them SN 2.8.1 and one IDO), two look-alikes each:

| | exact | closer than the machine draft |
|---|---|---|
| look-alike renamed, the function's settings (`twin_drafts`) | 55 | 68 |
| the same and the look-alike's settings, literal search, moved fields (the similar-code reuse, approximated) | 85 | 89 |
| fitted (`twin_adapt`) | 96 | 164 |

16 compiles a function on average, 120 at most. On open functions of three of those games (2,999 drawn, 264 with a look-alike) it matched 12 and
improved the saved best of 51 more, 18 compiles each; no best got worse. These have had agents and permuters on them already.

Tried and left out: a third look-alike (one match in 200 for a fifth more compiles), the draft repair families as a step (15 s
and more a call), and pairing calls by callee before renaming (as many worse as better). Not reached: a mirrored sibling, a function made of
two look-alikes, an inlined one, scalar globals that became a record's elements, a look-alike of the other float width.
