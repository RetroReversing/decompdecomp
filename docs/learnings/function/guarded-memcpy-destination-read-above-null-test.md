---
title: A guarded block copy reads its destination base above the null test
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281)
evidence: verified
date: 2026-12-24
---

A 54-instruction N64 frame-buffer copy, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The target
tests `(src | dst) & 3` and runs an `lwl`/`swl` loop or an `lw`/`sw` loop: GCC's `__builtin_memcpy` of unknown
alignment. The exact source:

```c
dst = table[index ^ 1];
src = source;
if (src != 0) {
    __builtin_memcpy(dst + 0x3E800, src, 0xC800);
}
```

The source change, from the m2c draft (judge: `fast_judge.py`, each step on the one before):

- the two four-word loops written back as `__builtin_memcpy` (decomp-repair `m2c_alignment_tested_copy_arms_memcpy`): 1405;
- the destination's read moved above the null test and `+ 0x3E800` into the call's argument
  (`guarded_memcpy_base_above_guard`, decomp-repair #5449): 170;
- `symbol_address_local`: 150; `pointer_byte_offset_cast` (the draft scales `&symbol + i * 4` again): 0.

Failed experiments that would otherwise be repeated: with the byte offset fixed but the read left inside the test the
score is 1255; the read above the test with `+ 0x3E800` left on it is 545.

What is controlled evidence and what is one function: one function. A search's saved best (2380) had written the two
loops out by hand and lost the null test; a plain typed rewrite was exact at the first compile.
