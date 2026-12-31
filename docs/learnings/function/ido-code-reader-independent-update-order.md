---
title: IDO code reader matches when the mask update precedes the independent index step
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A private 27-instruction multi-bit reader is saved and independently verified
exact. The decisive **120 -> 0** change exchanged two independent, used loop
updates: shift the mask first, then increment the index. No extra temporary,
padding, alias, volatile access or declaration permutation was introduced.
No game C, assembly, ROM bytes or assets are included here.

The public counterpart is `ReadCodeBinary` in
[DOOM64-RE decodes.c](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/decodes.c).
Its complete three-integer local group was retained: mask, index and accumulated
result. The native callee's verified ABI is an integer 0/1 bit reader with no
arguments. Nonpositive bit counts return zero without calling it. Positive
counts consume one bit per iteration, placing successive bits from low to high.
This is algorithm identity, not a claim of original source text or local names.

The sole native caller uses the proved codec table values **4, 6, 8, 10, 12, 14**.
After at most 14 shifts the signed mask is at most 16384; the accumulated result
is at most 16383 and the index at most 14. Signed shifts and increments are
therefore defined in the actual calling domain. This proof does not extend the
signed implementation to arbitrary large positive counts. The caller handles
the codec's EOF symbol; this helper only requests a bounded number of bits.

All five local linked judgments used IDO 5.3 and the full replacement flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

| Score | Source SHA-256 | Measured source/profile control |
| --- | --- | --- |
| 985 | `b35d2809521c0f3df7b7fb9bdb08ef0d641502de02b4355ecfa03c56470a6b02` | Complete public/native typed baseline with early return |
| 820 | `55a3bfcba14105b294d8fa0dbabe520b35266d612b0cae93392309d2824111d5` | Positive-count loop guard and shared return, as in the native control flow |
| 120 | `e2a12d43c2c40e9412ed65de54effd3032b45b0100f46f955eed01cd30e48f8d` | Initialize mask, result, index in the observed native order |
| 495 | `e2a12d43c2c40e9412ed65de54effd3032b45b0100f46f955eed01cd30e48f8d` | Unchanged 120 source with `-g3` added; rejected profile control |
| 0 | `53b09a2c41e398b885b1b7d2c6a74bde116e9e7fd48f1d04f4a3d9d927a9ccef` | Exchange only the existing mask and index updates |

At 120, registers, frame, opcodes and branch destinations agreed. The remaining
schedule put the index increment in the bit-test delay slot and the conditional
OR before the mask shift; the target shifted first, then performed the OR and
index increment. Exchanging the two source updates produced the exact schedule.
This is one measured source-order effect; no compiler-pass diagnosis established
a universal scheduler mechanism.

The swap is valid because the old mask has already been consumed by the
conditional OR, and the index is next read only by the loop test after both
updates. The two plain automatic integers do not depend on each other's values.
There is no intervening call, memory reference, macro, escape or volatile access.
No new `nextMask` local was needed. Earlier retained history had a 10-point
source with an explicit next-mask value in the wrong temporary register; it was
read before this work but was not the complete public/native baseline above.

The coordinator independently recompiled the exact source. Fresh owned trial
`b7db924cc2254f424ce2` then confirmed the pair, and ordinary `suggest` saved the
source, header and IDO 5.3 flags together for this function only. Read-back and
the coordinator's independent check confirmed matched score 0, all 27 rows
equal, and the same full best/matched source hash. Supported cleanup revoked the
publication session and removed its private worktree.

A proposal-only audit found that existing `independent_statement_swap` emits
three children from the 120 source, including the **byte-for-byte identical**
exact source hash above. Thus it already offers this decisive child; no new
repair is claimed or needed. The narrower legacy `loop_tail_update_order`
family emitted none because its step reader accepts add/subtract/increment
forms rather than this shift assignment. No whole-baseline recovery chain or
lane/budget coverage was measured. This safe local case does not justify a
generic reorder across macros, volatile accesses, calls or possible aliases.
