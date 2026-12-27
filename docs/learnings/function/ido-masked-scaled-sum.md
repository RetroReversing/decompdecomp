---
title: Place the scaled integer in the first double-add source register
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

An 80-instruction N64 racing-object update copies a three-word record to the
stack, then adds one indexed entry to a scaled, masked integer. The target
converts the table word to double as unsigned, using `cvt.d.w` and a
conditional 2^32 correction. It passes the result of `mul.d` as the first
source of the final `add.d` and converts the sum to a signed word.

Restoring the complete aggregate copy, the unsigned-to-double cast, and the
pointer contract between the two trailing calls brought the saved 2637-point
candidate to 5 in the isolated judge. The sole remaining difference was the
order of the `add.d` source registers. Writing the converted table entry
first in the C expression made this compiler emit the scaled operand first
in assembly. The app verified linked-byte equality.

Staging the masked integer in a signed temporary scored 110. The whole
typed candidate at `-g3` scored 395. Naming the scale as a global,
initializing the table from verified literals or using a typed array stride
each tied 5 with the sum unchanged.

The `ido_masked_scaled_addend_first` rule generated the same exact source
from the 5-point candidate and its child independently scored 0. It asks
for an unsigned word array member and a target unsigned conversion between
the product and the final add. The original draft's missing third table
word and callee declarations needed separate corrections.
