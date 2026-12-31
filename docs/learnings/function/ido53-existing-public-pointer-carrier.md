---
title: IDO 5.3 reuses an existing public pointer carrier with declarations fixed
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-31
---

A 386-instruction N64 player-death message function reached **11** with every instruction equal except
its format pointer's eleven stack operands. The frame was already `0x78`, and the used message buffer
already started at `sp+0x2C`. The selected format pointer used `sp+0x70`, where the target used `sp+0x6C`.

The complete public counterpart declares one float and two string locals: see
[Quake-Tools `ClientObituary`, lines 1233–1456](https://github.com/id-Software/Quake-Tools/blob/c0d1b91c74eb654365ac7755bc837e497caaca73/qcc/v101qc/client.qc#L1233).
The native port combines the two public string fragments into one format string. The reconstruction
retained both pointer declarations, the float, its initial RNG assignment, a used table iterator and
a used 64-byte message buffer. This establishes the public declarations' provenance, not original
N64 source or variable-name identity. The buffer extent is a reconstruction of a usable native
interval; the caller's accesses alone do not prove the original declared `sizeof`.

The isolated successful edit changed **only executable-body uses of the first pointer to the existing
second pointer**. Both pointer declarations, their order and types, the float, iterator, buffer extent,
branches, literals and all calls remained byte-identical. The second pointer had previously occurred
only in its declaration. Neither pointer object's address escaped; the selected pointer value was
passed to formatting, and the buffer kept its existing format-then-display use. Thus a genuine
existing carrier took over the same values without inventing or deleting unused storage.

Exactly this source/profile comparison measured **11 → 0** in the local judge:

```text
ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The app then returned exact for the frozen child and saved its source, header and profile together.
Read-only inspection confirmed matched score 0 and identical full hashes for the persisted best and
matched source. A separate coordinator judge then reread the saved source under the persisted
IDO 5.3 profile and completed with exit 0: matched best 0, all **386 instruction rows equal**. The exact source SHA-256 is
`3acd15d8965001c3be294a3661abefd86e1020e13481abbe84e53590a9982c6f`;
the controlled parent is `1c22274421ebe45c81235598ab80a5849ca7d19511df015f4a80d739281ec020`.
The result identifies the carrier choice in this fixed declaration block and profile. It does not
identify an original variable name or establish a universal stack-allocation formula.

The complete reconstruction before that isolated control followed native behavior rather than
forcing every public statement into the port. It used integer class codes, signed-short score and
weapon fields, f32 weapon/water conversions, true-double RNG thresholds, a 14-entry native message
table and the port's actual message/call order. The recorded sequence under the profile above was:

| Controlled source step | Score |
| --- | ---: |
| Complete typed native adaptation | 1659 |
| Initialize the used table pointer before the flags branch; use the native post-test traversal | 1429 |
| Three existing nested format selections expressed as conditional expressions | 41 |
| Restore published score increment before the weapon-to-float assignment | 16 |
| Commute only the table body's pure class equality operands | 11 |
| Reuse the existing second public pointer carrier, declarations fixed | 0 |

The three conditional expressions were measured together, not individually. The historical saved
raw draft scored 15,742 under different inputs/profile; it is context, not an isolated comparison.
The final carrier control above holds all preceding changes fixed.

Failed controls worth retaining, each starting from the source scored at 11:

| One bounded alternative | Score and observation |
| --- | --- |
| Same C under IDO 7.1, same flags | 11; identical full diff |
| Same C under IDO 5.3 with only `-g3` added | 251; stack mismatch remained and scheduling changed |
| Preserve RNG call but split the two used numeric roles into branch-local floats | 21; buffer moved to `sp+0x30`, format to `sp+0x74` |
| Remove the obsolete unused string and move the used iterator before the buffer as one native-role block | 26; frame became `0x70`, buffer `sp+0x24`, format `sp+0x68` |
| Group only the used buffer and format pointer in a natural record | 1150; offsets matched, register/instruction differences appeared |

These negative alternatives are combined controls where stated. No grids over unused-local subsets, array sizes,
types or declaration orders were run. They do not assign identities to unobserved native gaps.

[decomp-repair #8717](https://github.com/RetroReversing/decomp-repair/pull/8717) adds the narrow JSON
family `existing_unused_char_pointer_carrier`. A full applicable registry generation audit produced
165 proposals without this exact child; those proposals were not separately game-compiled. The new
rule produced the exact measured zero source hash and passed five fictional positive and 26 refusal
fixtures using the prebuilt engine, without a Rust build. Game C and ROM data remain private.

Read this beside the existing [message-pointer declaration-order finding](../finding/ido-message-pointer-stack-home.md):
that changes declarations, while this control keeps them fixed. The
[published unused scalar-group ablation](ido-published-unused-scalar-group-frame.md) establishes a
different group/frame effect; it does not prove the pointer-carrier result recorded here.
