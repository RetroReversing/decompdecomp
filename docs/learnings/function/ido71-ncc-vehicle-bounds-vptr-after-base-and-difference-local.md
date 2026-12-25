---
title: IDO 7.1 NCC, a vehicle bounds update with virtual calls: the vtable pointer after a base class's data, and 1.0 loaded at each clamp only when the difference has a local
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

`func_802E455C` (later `updateVehicleBounds`) in `aero-fighters-assaul`, 562 instructions, IDO C++, `ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`. It tests
an object's position against limits, plays warnings, and steers it back when it is out. The best C stood at 10979. Its
C++ source is 0 under both `ido-7.1-ncc` and `ido-5.3-ncc`; the app has the first.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py --toolchain ido-7.1-ncc`, on typed C++ classes with virtual methods, one step after another:

1. 6770 -> 3895: the data in a base class of exactly 0x1A0 bytes, the first virtual methods in it. NCC puts the vtable
   pointer after the data members of the class that first declares a virtual, so its offset gives that class's size. The
   out-of-bounds byte is tested as itself in the same step: `flag != 0` kept in a word at the bottom of the frame
   (`sltu $t7, $zero, $t9; sw $t7, 0x24($sp)`) is uopt's shared expression, not a local.
2. 3895 -> 3476: `diff = a - b; p->m = diff * 0.001f;`, the difference in a local.
3. 3476 -> 2909: the last clamp through an inline `limit(v, lo, hi)` in the call's argument.
4. 2909 -> 57: `gap = a - b; climb = gap * 1.0f;` instead of `climb = (a - b) * 1.0f;`. IDO keeps the product, so 1.0f
   is one more constant for the clamps to share. The local takes the float register that held 1.0, which is then loaded
   again at every compare and store, as in the target. The largest step on the draft too (10042 -> 6416).
5. 57 -> 0: frame homes. Function-level locals come first, then the calls' temporaries, then inner scopes in order: the
   500.0f margin and the distance are function-level, the shift and the four words of the warning are in their blocks.

m2c's draft, made C++ by `ido_unit_as_ncc_unfolded_double`, goes 12958 -> 6 with library families alone
(RetroReversing/decomp-repair #5822), then 0 by hand with five words declared in their blocks. Also measured there:
- A byte flag as `!flag` and `if (flag)` against `flag == 0` and `flag != 0`: 1401 -> 912. The C++ front end converts
  the bare form to bool and emits the `sltu`; the comparison leaves it out.
- `v = o->f() > 0 ? o->f() : -o->f()` against the if/else: 82 -> 44, the table pointers of the arms in $v0.
- A byte global copied to a word and tested through the copy: 684 -> 240.

Failed experiments that would otherwise be repeated:

- The order of the four limits' declarations changes nothing (24 orders, all 592).
- On the draft, `limit` and `diff` don't help once `gap` is there (6416, 6416, 6432).

What is controlled evidence and what is one function:

One function. Each step was judged alone or in the order given; the register explanation in step 4 is read from the
listings, not from a uopt trace.
