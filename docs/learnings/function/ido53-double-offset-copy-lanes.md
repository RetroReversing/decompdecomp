---
title: IDO 5.3 register pairs in a copied double and a stored offset sum
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 37-instruction object update copies two adjacent word pairs and stores
the sum of a double offset and a converted float. The target loads and
stores the first copied pair through opposite lanes of one floating-point
register pair. It uses `cvt.d.s`, `add.d`, and two `swc1` operations for
the intervening sum, then copies the final pair through another register
pair.

The existing profile scored 650 with the saved draft. Giving the
address-returning helper its verified one-argument prototype and
recovering the four copied words brought the typed candidate to 75.
Expressing the first word pair as a direct double copy brought this
typed candidate to 35. The corresponding byte-offset variant improved
from 75 to 55. Retyping the final pair on its own scored 75. The judge
confirmed that both double copies transfer the same four words in the
same order as the target.

At 35, all seven differences were registers for the addition result and
the trailing copy. Writing the sum directly into the destination member gave a linked
byte match. A local used
in an assignment expression, a register-qualified local, and a
block-local initializer each remained 35. Staging just the float
operand scored 45. Staging its conversion or the double offset scored 55.

The comparisons use one function and one fixed compiler profile. They
preserve the double addition's operand order and the floating-point
operation count.
