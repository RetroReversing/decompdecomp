---
title: IDO 7.1 NCC, an effect's two colours set by nested inline methods, whose homes show in the frame
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

`0x80316528` in `aero-fighters-assaul` (N64, 254 instructions): the per-frame update of an engine exhaust. By throttle it
sets a particle emitter's intensity through a virtual call and its start and end colours, then builds the emitter's matrix.
Byte-identical under `ido-7.1-ncc` with the flags above, and under the 5.3 NCC with the same flags (`ido-5.3-ncc`).

Signs that it is C++: `1.0f * 255.0f` and `0.0f * 255.0f` are multiplied at run time (both C front ends fold them), and the
calls load a halfword `this` adjustment beside the method (`lh 0x50; lw 0x54`).

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, one change after another:

| source | score |
|---|---|
| first typed C++ version | 1219 |
| the call, `tilt = 0`, then the global's copy, in that order | 51 |
| the emitter's `mode = 1` last in the else arm too | 41 |
| the virtual `getMtx` returns a word: IDO keeps `$v0` for it and the next load goes to `$v1` | 26, stack rows only |
| `setStart` (writes the four halfwords and the mode itself) and `setEnd` (calls the colour's own inline `set`) as methods | 24, 7, 2 with the scopes below |
| `ramp`, the argument of the first virtual call, and `mach` as locals of the block that uses them | 0 |

NCC gives homes to the function's locals first, in declaration order from the top, then to block locals and the parameters
of inline methods. A method that calls another inline method takes the words of both, so which setter nests is visible in
the frame's size. When only stack rows are left, move locals into blocks and vary the nesting of the inline methods.

From m2c's draft the library reaches the same code (rodata floats first written as literals by hand): 8489 -> 1686 -> 1186 ->
826 -> 737 -> 266 -> 256 -> 61 -> 57 -> 26 -> 22 -> 0, with eight new rules and two widened ones (decomp-repair #5845).
`unset_float_result_read_past_statements` is the general one: `f(a); x = 0.0f; if (unset_f0 > K)` with `f` declared `void`
is a lost float result. Alone it improves the drafts of 12 of 13 already matched functions of this game (the other one
compiles neither before nor after).

Failed experiments that would otherwise be repeated:

- An inline `isPlane()` for the test of the vehicle's kind: 1006. An inline `getKind()`: 266.
- The roll difference written inside the call without a local: 1155 and 729.
- Other orders of end colour, start colour and mode in the else arm: 81 and 2676.
- Setters on the two colours alone, without the emitter's own methods, with the final scopes: 24, stack rows.
- Moving only some of the block locals (one or two of three): 2.
- `prove_chain.py` with every family at once stops at 59: `declaration_scope_sink_all` is taken too early. Run it last.

What is controlled evidence and what is one function:

One function, for the frame and the setters. The lost float result was measured on 13 drafts.
