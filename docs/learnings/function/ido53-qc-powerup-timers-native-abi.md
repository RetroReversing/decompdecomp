---
title: IDO 5.3 matches a complete QC power-up timer reconstruction
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 391-instruction N64 power-up timer function matched on the first local measurement of a complete typed reconstruction. The public counterpart is [Quake-Tools `CheckPowerups`, lines 991–1140](https://github.com/id-Software/Quake-Tools/blob/c0d1b91c74eb654365ac7755bc837e497caaca73/qcc/v101qc/client.qc#L991). Its complete declaration set contains no automatic locals. The reconstruction preserved the native branch structure and call contracts while adapting the public function to the port's actual representation. Original N64 source identity is unknown.

The local judge returned **0**, byte-identical, under exactly:

```text
ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The app compiler diagnostic also returned exact, and its stored source/profile pair was applied and saved. Read-only inspection confirmed both persisted best and matched sources have the tested hash. A separate coordinator judge then reread the saved source and reported all **391** instruction rows equal under the persisted profile.

The tested source SHA-256 is `14a9124a70e98cd791b26cebfb9242934ca049314d251866131b2c8b8114086d`.

The earlier saved best was **47,909**, freshly rechecked by the app before the new diagnostic. Its source and the only other recorded attempt were raw machine drafts. An earlier compiler survey tested 20 profiles with no exact match and ranked IDO 5.3 first; its best similarity was 56.3785%. That survey supplied the first profile choice here, rather than an unmeasured compiler preference. No alternate profile was measured on this whole canonical.

The source audit established the following together:

- Four separate timer groups retain their warning, periodic flash, expiry and lighting branches. Strict floating comparisons and the order of timer clears are preserved. In particular, an early `health <= 0` return is retained rather than an outer `health > 0` test that changes unordered floating behavior.
- Native `lwc1`, `mul.s` and `add.s` establish single-precision arithmetic. The random rearm preserves `(random * interval + minimum) + time` association. Time and actor globals are reread across callbacks.
- The port uses integer inventory masks and sound IDs, rather than the public VM's floating inventory subtraction and string-based sound signature. The port omits the public eyes-model/frame assignments and has its own halfword visibility reset on expiry. These adaptations follow native instructions, not assumptions that every PC statement must exist.
- A sound wrapper forwards incoming argument registers untouched; its callee consumes the actor pointer and all three remaining register-width arguments. A flash wrapper forwards its actor argument to an entity-index helper. Existing matched wrapper C had fewer declared arguments, so the caller reconstruction followed the native forwarding chain. Neither matched wrapper was edited.

This is whole-source/profile evidence. No ablation isolates the ABI fixes, typed fields, timer expression form or compiler change, so the historical score reduction does not establish an individual cause. The established forwarding-argument analysis is already described in [the dropped-call-argument finding](../finding/dropped-call-argument-delays-the-next-load-of-its-register.md); this match adds no new isolated repair rule. The gap arrays describe only accessed object prefixes, not original type names or complete allocation sizes. No game C or ROM data is included here.
