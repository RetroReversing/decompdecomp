---
title: Paired FPU loads and stores restore three missing double copies
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
families: m2c_paired_fpu_word_copy_as_double
---

A 59-instruction N64 matrix updater publishes a child record, copies three doubles from it into the parent, builds two rotation matrices, and concatenates the result with a matrix field. Each copy is two adjacent word loads into a paired FPU register followed by stores from the same register pair. The first copy loads and stores the low word first. The other two use the high word first.

The inherited source scored 860 under the active profile and copied only one word of each pair. Using three full double assignments preserved both halves and the observed order of the parent and child pointer reads. The matched neighbor already used double fields and the same rotation and concatenation calls. Adapting its copies and using typed fixed-matrix pointers each scored 0. The app saved the typed version under the active IDO 5.3 profile. The same source also scored 0 under IDO 7.1 with MIPS I and its warning flags.

Taking a separate local for the first child pointer scored 125. Caching both global addresses in pointer locals scored at least 1307. The rotation wrapper's prior source declared the matrix destination as an integer even though it forwarded that address to the SDK matrix conversion. The app verified and saved the corrected pointer parameter and floating-point scratch matrix while keeping the previous source in history.
