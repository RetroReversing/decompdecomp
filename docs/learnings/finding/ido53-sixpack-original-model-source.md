---
title: Sixpack original source recovers the native adaptive model update
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A native adaptive tree-update routine matched on the first trial of Philip Gage's
original Sixpack `update_model` structure under the exact profile above. The earlier
Doom64 reverse-engineered counterpart identified the algorithm correctly, but its
pointer-heavy source reconstruction remained non-exact. Original authored source
provided a distinct, evidence-backed candidate rather than another declaration or
type permutation of that reconstruction.

Identity rests on the algorithm and call chain: six copy-distance ranges with bit
widths 4, 6, 8, 10, 12 and 14; copy lengths 3 through 64; end symbol 256; first copy
symbol 257; leaf base 629; root 1; and frequency rescaling at 2000. The caller walks
left/right links according to input bits, converts a leaf to a symbol, updates the
model and returns the symbol. The updater propagates child-weight sums and swaps
subtrees when a lower node has the larger weight. Original initialization also
explains the native 21,903-byte window, where the later reconstruction used 21,902.

The original updater has five used integer locals, direct independent signed-short
left, right, parent and frequency arrays, and a two-argument frequency helper.
Native reads confirm both helper arguments; the reconstruction's unused third
parameter and the draft's fourth argument are unsupported. The adapted original
body retained its operation order and scalar roles, changing only names and bindings
to the existing native symbols. No padding, fake arguments, volatile or register
qualifiers, or arbitrary alias objects were introduced.

Algorithmic indices establish the array roles: internal nodes are 1 through 628,
leaves start at 629, and the last node is 1257. The original child arrays therefore
have 629 elements and parent/frequency arrays 1258, including the unused zero index.
These logical extents are distinct from catalog spacing. Native base gaps of 1264
and 2520 bytes are consistent with those short-array extents rounded for alignment;
they do not prove original linker metadata or justify treating gaps as accessible
array elements. No combined aggregate with the reconstruction's incompatible
partition offsets was used.

The original-body trial returned **0, byte-identical across 118 instructions**.
An independent repeat agreed, and the ordinary save's source hashes, header, profile
and all rows were verified. Source owners independently recovered the initializer
(99 instructions) and frequency propagation/rescaling helper (66 instructions) from
the same original algorithm; all three core routines were saved and independently
verified exact. Their detailed initialization and helper findings are separate notes.
The reference pin, source hash and per-function provenance remain in private audit
artifacts; no game source or ROM data is included here.

This verifies complete source/profile pairs, not isolated causality for individual
locals, array declarations or operand order. It does not establish a general rewrite
that turns reconstructed code into the original. The reusable finding is to trace a
recognized library reconstruction back to an earlier authored implementation before
repeating an exhausted compiler-shape search.
