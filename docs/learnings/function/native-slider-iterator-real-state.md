---
title: Native slider, sequence iterator and center-print state
kind: function
compiler: IDO 5.3 -O2 -mips1 (complete per-function profiles below)
evidence: verified
date: 2026-12-31
---

Complete community native-reference cohorts use [jnmartin84/quake-64 commit
6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a).
The owned-target correspondence and ordinary local zero results were independently
verified. Community source is not proof of the original author's C. These are
complete body/declaration/macro/API/profile cohorts, not isolated compiler causes.
No game C, instruction listing, ROM bytes or audio content is included. No extra
storage, unused role, volatile fence or fake argument was introduced.

## Exact profiles

All use IDO 5.3. `func_80031EF0` and `func_80052CA8`:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

`clientSprint`:

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Slider and center-print contracts

The 66-instruction `func_80031EF0` is M_AdjustSlider in `src/m_main.c`.
Direct global button checks, actual button constants, double increments,
clamp/else sound behavior and boolean return remain. No local record is needed.
The sound helper takes one integer, matching native setup. Older captured-button
and pool forms were different cohorts, not isolated literal/profile controls.

The 49-instruction `clientSprint` is SCR_CenterPrintClient in `src/screen.c`.
Its client record is 168 bytes, but its text buffer is 320 bytes: those are
separate extents. Native connection setup clears/steps the client by 168 and
selects a per-client 320-byte row before assigning the pointer at client+0x44.
The source also defines the relevant 640-byte/two-row text storage context.
A 319-byte copy and terminator at index319 fit the genuine row. The
string-copy helper consumes destination, source and count only; the apparent
fourth register is the caller's client carrier saved across the call, not an
argument the callee reads. The complete body, record and actual buffer/copy
contract are retained without inventing a larger client or a fourth argument.

## Actual iterator state and signed labels

The 59-instruction `func_80052CA8` is Eng_IterJump in `src/wess/wessseq.c`.
It keeps the actual 24-byte sequence, 80-byte track, skip bitfield, signed label
count and original local static index/pointers. The base binds to the real
existing sequence symbol with the native byte-address expression. No fabricated
uninitialized translation-unit state, setter or helper is introduced. Unused
later header records requiring unrelated SDK types were omitted, not stubbed.

The old iteration value controls behavior: zero skips, the special maximum takes
the command byte, and other nonzero values decrement. Old one still jumps after
becoming zero. The signed decoded label is checked against zero and count before
indexing. An unsigned bound or casual post-decrement rewrite loses that
contract. Only control metadata was analyzed, not soundtrack content.

## Saved verification

| Function | Exact trial |
| --- | --- |
| `func_80031EF0` | `10349f2930ab143c5f4b` |
| `func_80052CA8` | `671a1c9f165c947330fb` |
| `clientSprint` | `08433beb3ded8fc9c8de` |

Each exact trial was applied by trial ID and recompiled by the ordinary save.
Read-only checks verified both saved source digests, the expected shared header
and each full compiler snapshot. An independent saved-diff reread confirmed
every row equal for each function above. Claims and the owned batch holder were
released and removed.

Existing type, macro, role-reuse and source-order families may cover individual
steps; no generated-child success is claimed for these complete cohorts. The
gap is authenticating the actual counterpart, declarations, contracts and bounds
before judging, rather than guessing them from names, addresses or pointer width.
