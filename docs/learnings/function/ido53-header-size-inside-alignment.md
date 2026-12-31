---
title: IDO 5.3 header size inside the alignment mask
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-31
---

An N64 allocator reserves a fixed 16-byte header and rounds a signed 32-bit
request to a 16-byte boundary. Its complete public-source adaptation has one
real header-pointer automatic, a byte-pointer heap base, temporary-allocation
cleanup, a signed capacity comparison, a failure return, and the native order
of the cache notification and high-water-mark store. No local padding or extra
storage is needed.

The public alignment spelling is:

```c
size = sizeof(Header) + ((size + 15) & ~15);
```

With the same complete source, IDO 7.1 O2 MIPS1 scored 745, and IDO 5.3 with the
flags above scored 515. The latter differs only around the alignment: the target
has `addiu $s0, $s0, 0x1f`, an `and` into a temporary, and a copy back to `$s0` in
the capacity branch's delay slot. The public spelling adds 15 before the mask
and adds the header's 16 bytes afterwards, leaving a different comparison
register and an empty delay slot.

Changing only that assignment to the target-observed placement gives exact
bytes under the same IDO 5.3 profile:

```c
size = (size + sizeof(Header) + 15) & ~15;
```

The app's linked `compiler_experiments` judge measured **515 -> 0**, then the
supported save reverified and stored the exact source/profile pair. An independent
reread compared all 64 target instructions with the saved result and found no
differences. This is controlled evidence for the source placement in one
function, not a claim about a particular IDO optimization pass; the compiler's
implementation was not inspected.

The fold is valid when the fixed header size is a multiple of the power-of-two
alignment. `sizeof` keeps the moved addition in unsigned size arithmetic; the
assigned request variable remains signed, so the later capacity comparison is
still signed. For every input where the original signed `size + 15` is defined,
the result agrees, including after unsigned wrap and conversion back to the
signed request type. Do not infer a fixed header size from a desired frame.

The nearby `align_up_steps`, `round_up_steps`, `round_up_sum_in_steps`,
`offset_then_mask_align`, and `round_up_align_two_steps` families offered no
child on the before source. They split an alignment or recover a shift-based
rounding; they do not move a fixed header through the mask.
`sizeof_header_inside_alignment` implements this case as a JSON rule using an
already-declared pointer to prove the record size, a signed nonvolatile request,
a power-of-two mask, divisibility, and the target's combined add before its
mask. Its generated child is byte-for-byte the independently tested exact C;
no further game compile was needed. Synthetic checks accept a 16-byte header
and refuse a nonmultiple size, an unknown record, a non-power-of-two mask,
unsigned or volatile requests, an incompatible target add, and an already
folded expression. No Rust was compiled.
