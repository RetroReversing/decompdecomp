---
title: Original Sixpack frequency helper matches with its natural rescale loop
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A private 66-instruction adaptive-Huffman frequency helper is saved and
independently verified exact. Its **first local compile of the original
upstream body scored 0**, with only native identifiers, declarations and ABI
adaptation. No manual unroll, pointer staging or declaration search was needed.
No game C, assembly, ROM bytes or assets are included here.

The counterpart is Philip G. Gage's April 1991 `SIXPACK.C` function
`update_freq`, retained in
[pinned QuickBMS sixpack.c](https://github.com/LittleBigBug/QuickBMS/blob/7ab2869dd810d23701fa073ffcdda3f6afe9f8e8/src/compression/sixpack.c).
The complete reference file SHA-256 was verified before extraction:
`c0184a068aa417c5d7466b1a3713685c6f89d7940edfb7856cd1d1c56f75d5a0`.
Only generic source code was consulted. The cluster's root, alphabet and copy
range constants, model-update caller and independent array accesses establish
library identity. This is earlier source evidence than the previously used
Doom reconstruction of the algorithm.

The helper has **two integer arguments** identifying sibling nodes. It updates
their parent's frequency from their sum, ascends through the parent array,
selects the other sibling for the next level, and stops at root node 1. The
original independent signed-short arrays were preserved: left and right each
have 629 elements; parent and frequency each have 1258. Their actual largest
node index is **1257**. No aggregate view, fake formal, qualifier, alias or new
storage was introduced. The original old-style integer parameter declaration
was expressed as an ANSI two-integer prototype without changing the ABI.

The rescale condition is exactly **root frequency equals `MAXFREQ` (2000)**.
When that condition holds, the original loop halves every frequency at indices
**1 through 1257 inclusive**, using signed right shift. Index 0 is untouched.
The compiler naturally produces the native root operation followed by the
1256-descendant loop with four-element batches. That emitted shape does not
mean the source manually peeled the root or loaded four explicit samples.

Initialization, the valid-tree caller and the stored node range support the
index proof. Halving nonnegative valid model frequencies is ordinary integer
halving, with signed-short values promoted to integer for the operation. The
threshold is the actual equality test, not a greater-than guard or a promise
that arbitrary external inputs cannot exceed it. This match does not establish
universal bounds for malformed trees, invalid caller indices or every possible
frequency evolution outside the native calling domain.

The single local judgment used IDO 5.3 and full replacement flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The exact adapted source SHA-256 is
`2f1a3cddf9a91dc25db0baebfe6841dd0b2ab5ca79bbb0b0c2c92795378efaf8`.
Compiler work stopped immediately at 0. The coordinator independently
recompiled it, then a separately owned serialized batch publication saved it
with exact trial `03473081c58eec532fb0`, attempt `1228360653277`. Independent
saved verification confirmed matched 0, all 66 rows equal and both full source
hashes. The batch owner's supported cleanup was terminal.

Earlier work retained a semantically valid 2160-point reconstruction; an older
saved 3625-point draft was invalid and was excluded as an optimization base.
Neither is an isolated control for this complete original source. The new
result does not identify a single causal type, local, order or unroll change
against those reconstructions. Existing upstream/donor-source identification
and whole-library investigation are the reusable workflow here. No safe generic
C mutation, new repair family or universal compiler mechanism is established.
