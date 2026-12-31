---
title: Native variable-length helpers preserve state and real buffers
kind: function
compiler: IDO 5.3 -O2 -mips1 (complete per-function flags below)
evidence: verified
date: 2026-12-31
---

The complete community native-reference cohorts below come from
[jnmartin84/quake-64, pinned commit 6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a).
Target-image correspondence was independently verified. Community source is not
proof of the original author's C. No game C, instruction listing, ROM words or
audio content is included here. The reference cache remained read only.

Each final source/profile was independently normal-judged, recorded by exact
compiler-experiment trial and saved by trial ID. Read-only checks verified both
source hashes, shared header and compiler snapshot; independent saved-diff
rereads verified every instruction row. Claims and the owned batch holder were
released and removed. Whole-context matches do not isolate a single flag,
declaration or compiler-pass cause.

Both WESS helpers use IDO 5.3 with exactly:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

| Function | Exact trial |
| --- | --- |
| `readVarLen` | `00e1b4fc6329b9778483` |
| `func_80052784` | `67f229ec6b955cdafa37` |

## Read_Vlq: genuine local static state

`readVarLen` matches `Read_Vlq` in `src/wess/wessseq.c`: two pointer parameters,
an advanced byte-pointer result, a signed 32-bit local static accumulator and a
local static unsigned byte. The complete leaf body invokes no helper or driver
record. Its first direct-reference control matched all 21 instructions. Earlier
external-global/temporary-copy reconstructions were different cohorts, not a
same-source compiler-version ablation. Static storage is real reference state;
this does not establish reentrancy or thread safety.

## Len_Vlq: real buffer extents and bounds

`func_80052784` matches `Len_Vlq` in the same unit, with unsigned 32-bit input and
unsigned-byte length result. The actual declaration group retains a 12-byte data
array, its pointer, a 12-byte output array and its pointer. The first complete
body/declaration control matched all 32 instructions. Those are genuine reference
objects, not invented unused stack padding.

An unsigned 32-bit input requires at most five base-128 bytes. The descending
pointer stops before stepping below the first data element; the output pointer
advances at most five bytes inside the second real array. The length therefore
fits the result type. No fake argument or out-of-bounds pointer is needed.
The profile above was already exact; extra reference-build `-g0`/`-32` flags
were not needed or tested after zero. No sequence or musical data was accessed.
Storage classes, extents and body form are measured together, without claiming
that one declaration alone caused the matches.

Existing type, source-order, SDK and storage-role families can cover individual
earlier steps; no generated-child success is claimed for these complete cohorts.
The contextual gap is authenticating the native counterpart and actual object
ownership, bounds and API before judging. No rule should add unused storage,
guess a callback signature from width, or infer BSS contents from ROM data.
