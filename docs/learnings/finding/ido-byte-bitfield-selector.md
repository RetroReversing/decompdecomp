---
title: IDO 5.3 reads a by-value byte with unsigned bitfields
kind: finding
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

Two callers wrote a single byte to the start of the second argument home with
`sb`, then loaded its word into `$a1`. The callee spilled the argument with
`sw`, extracted the nibble from `lbu` at the start of that home, and tested
three adjacent flags with `sll` and `bgez`. This is the big-endian o32
left-justified layout of a one-byte aggregate passed by value.

An `unsigned char` bitfield struct declared in high-to-low order, with
widths 1, 1, 1, 1 and 4, expresses the consumed fields. Check that
`sizeof` the struct is 1 with the target compiler. Testing each one-bit
member for nonzero preserved the shift and sign branch while reading the
four-bit member preserved the byte load and mask. These accesses remained
separate through three conditional float outputs. The same C used a typed
table of three-float rows with a fresh table access before each output.

The app judged the saved word-and-mask candidate at 1075 and accepted
the typed bitfield candidate at 0 over all 61 instructions. Holding the
typed table constant, a signed bitfield struct scored 315, as did a union
using the unsigned byte for the index and signed bitfields for the flags.
A byte struct with explicit masks scored 4065, and the typed table with a
word argument and explicit shift tests scored 1060.

The measured instruction selection comes from one IDO 5.3 function.
Use independent caller evidence to establish the aggregate ABI, and check
the callee's actual byte position and bit numbering. The compiler controls
bitfield packing, and the same one-byte layout should be verified on any
other target or compiler profile.
