---
title: Sixpack initialize: original loops and native distance-bit width
kind: function
compiler: ido-5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

An adaptive Huffman initializer builds parent/frequency and left/right tables,
then accumulates six copy-distance ranges. Earlier reconstruction attempts
struggled to keep its first two loops rolled while retaining immediate `slti`
bounds. Recognizing Philip Gage's April 1991 `SIXPACK.C` supplied the original
`initialize` structure, retained in this
[pinned QuickBMS source](https://github.com/LittleBigBug/QuickBMS/blob/7ab2869dd810d23701fa073ffcdda3f6afe9f8e8/src/compression/sixpack.c).
The reference file's SHA-256 was
`c0184a068aa417c5d7466b1a3713685c6f89d7940edfb7856cd1d1c56f75d5a0`.

The successful reconstruction preserves the original two integer locals and
counted loops. The parent/frequency loop visits indices 2 through 1257; the
left/right loop visits 1 through 628. The original header's constants describe
signed short left/right arrays with 629 elements and parent/frequency arrays
with 1258 elements. These are direct independent arrays, not fields placed
inside a fabricated aggregate. The native index ranges support these accesses;
neighboring symbol gaps do not establish original C object sizes or ownership
of alignment bytes.

Two adaptations follow the target rather than the public implementation.
The native initializer first clears two genuine input-bit-state words. Its
six-entry distance-bit table is read with word loads and a four-byte stride,
so the native declaration is `int[6]`, whereas the reference uses `short[6]`.
The existing values are 4, 6, 8, 10, 12 and 14. Summing their power-of-two
ranges gives 21840, hence maximum distance 21839 and, with maximum copy length
64, window size **21903**. The earlier Doom-derived reconstruction's 21902
window was incorrect. No replacement table contents or helper implementations
were introduced; the initializer calls no helpers and reads no arguments.

The first actual compile of the original-source reconstruction matched all
**99 instructions** byte for byte using `ido-5.3` and the complete flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The app's saved historical score was 8925. An earlier independent-array
reconstruction had reached 1815 locally without matching. An independent normal
judge reproduced the new exact result, and the app's ordinary trial/save path
and saved-source check confirmed the exact source, header and function-specific
profile. No compiler experiments followed the first exact compile.

Prior controls worth avoiding without new evidence: local plain, const or
register loop bounds kept loops rolled but retained register comparisons;
inclusive constant bounds still unrolled; a distance-to-end condition retained
extra arithmetic and a signed branch. Those were different reconstructed
sources, not isolated controls on the now-exact original structure.

This is one verified original-source reconstruction. Original loop roles,
operation order, native state resets and table-width corrections were restored
together; their individual score effects and the compiler pass responsible
were not isolated. The result supports identifying the original source before
more declaration/bounds grids. It does not establish a new generic repair or
a padding-based explanation. Private game source, addresses and bytes are
omitted.
