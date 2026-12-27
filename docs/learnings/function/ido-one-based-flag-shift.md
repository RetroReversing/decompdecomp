---
title: IDO folds a verified one-based shift count to the native bias
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

An N64 motion callback set a bit in a halfword flag word. The target loaded
the owner index with `lhu`, added 31, and used `sllv`. The C checkpoint
expressed the count as `(owner->index + 31U) & 31U`. IDO emitted an extra
`andi` before the shift and assigned different registers afterwards.
That checkpoint scored 165.

The callback was installed through one audited route from six constructors.
Four constructors wrote owner index 1 and two wrote index 2. The direct
call paths to the callback and through the affected update did not overwrite
that field. This establishes a count of 0 or 1 for
`1U << (owner->index - 1)`. MIPS uses the lower five bits of the count,
so these counts select the same bits as the native biased count.

The direct subtraction scored 0 in the local judge and the app recorded
byte equality across all 155 instructions. Explicit unsigned subtraction
also scored 0. Introducing a separate local for the shifted bit scored 80,
and introducing a local for the index scored 95. The other flag condition
and the later owner index read were preserved.

The valid count comes from the publisher audit. The halfword load and
variable shift instructions alone establish no C range bound. Removing
only the mask from the add-31 expression would shift by 32 or 33 on these
very inputs. A rule would need equivalent range evidence before it could
offer an unmasked expression.
