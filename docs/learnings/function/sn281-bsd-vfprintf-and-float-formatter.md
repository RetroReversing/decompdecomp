---
title: a printf core is BSD's vfprintf with inline helpers, its %e/%f/%g formatter a function of its own (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-29
---

Two neighbouring N64 functions: a 978-instruction formatter that dispatches through a jump table on `ch - 0x20` (0x59 entries), and
the 588-instruction float formatter it calls. Saved bests: 94732 (a stub) and 16634. Both were written once from the target.

The formatter is 4.4BSD's `vfprintf` (flags `L` 1, `l` 2, `q` 4, `h` 8, `#` 0x10, hex prefix 0x20, `-` 0x40, `0` 0x80; `rflag`/`reswitch`
labels; `__ultoa` as an inline helper used twice). `PRINT` and `PAD` are inline functions over `char **out`. Measured with the isolated judge
under the profile above (the function's own profile was `-mfp64`; `mfc1 $a3,$fv0` / `mfc1 $a2,$fv0f` before a call that passes a double means `-mfp32`):

- First compile: 13831 under `-mfp64`. `-mfp32`, and `va_arg` as `((T *)(ap = ...))[-1]`: 7485. The cast read `*(T *)(ap - 4)` keeps the load below the
  store of `ap`; the subscript lets the scheduler lift it (the target loads, then stores `ap` in the branch's delay slot).
- The size switch in an inline helper (`case 1: case 2: return ..; case 4: return ..; case 8: ..; default:`) with `case 4` on its own arm, and
  `PAD`'s count copied into a local after the guard: 495. One arm for 1, 2 and 4 is folded into the default arm (6435 with only that undone).
- The stepped `fmt` parameter copied to a local declared among the zero-initialised ones: 265.
- `if (flags & LONGDBL) value = va_arg(ap, long double); else value = va_arg(ap, double);`, as BSD has it: 0. The arms are merged after the
  first scheduling pass and the test disappears, but it leaves a block boundary between the double's load and the next `andi`.

The float formatter: 9835 at the first compile, 6850 with the end of the digit buffer in its own local, then 150 with block-scoped pointers and
counters for each loop, a separate local for the remainder in the digit loops, `limit = 1.0 - half` before the scaling loop and `if (carry) { for .. if (carry) .. }`
nested. Last, 150 -> 0: the inline power of ten must copy its parameter after the `n == 6` answer, either in the helper or by making that test at the call.
Its repeated `10.0` and `1.0` each have a pool word of their own: that is this assembler's `li.d`, not separate functions.

Failed: the power-of-ten answer as a `?:` at the call (6970: the arms are laid out the other way round).

Controlled: the subscripted `va_arg`, the split case arm, the pad count's copy and the early answer were each undone alone in the finished source and a rule
recovers 0 (decomp-repair #8373: `va_arg_macro_step_then_subscript`, `helper_switch_last_label_own_return`, `helper_guarded_count_own_local`,
`helper_early_constant_return_into_caller`). The block boundary is found by `result_weight_scope` too.
