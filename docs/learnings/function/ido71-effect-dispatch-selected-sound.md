---
title: 'IDO 7.1 effect dispatch: select the sound ID before the common call'
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

**Saved and independently verified.** Quake's native `spawnEffectAt` matches all 261 instruction rows with IDO 7.1 and:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

One ordinary exact compiler trial and suggestion saved the source, shared header and function-specific profile. Independent saved-state verification confirmed score 0, all rows and both full source hashes. The owned session was revoked and removed.

- Best and matched source SHA-256: `eaef2e39280a4682d9cb2844074c36a85e3681dc4783d98f60d6e87765d45f32`.
- Shared header SHA-256: `0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43`.
- Exact app trial: `e61b5a16d7878f0434d9`.

## Authenticate the dispatch body before choosing its records

The authored counterpart is the effect-dispatch portion of `CL_ParseTEnt` in [id Software's WinQuake/cl_tent.c](https://github.com/id-Software/Quake/blob/bf4ac424ce754894ac8f1dae6a3981954bc9852d/WinQuake/cl_tent.c), pinned to that revision. This is a native adaptation accepting an already parsed event type and position. It is not a particle allocator from `r_part.c`, and it does not contain the desktop routine's message-reading, beam-parsing or bad-message paths.

The native cases retain spike and superspike impacts, gunshot particles, wizard and knight impacts, explosion variants, lava splash and teleport effects. The native switch has inactive/default cases, a four-way ricochet selection and port-specific sound slots and particle colors. Desktop constants and missing desktop actions were not substituted for the native behavior. Some cases call particle routines, but this dispatcher does not manipulate the 48-byte particle record itself.

Its returned allocation is a distinct 32-byte dynamic-light record: a three-float origin, radius, radius rate, float expiration, an integer word initialized to one, and a key. Allocation clears and strides 32 bytes, tests the key and compares expiration with the clock; the update consumer uses the rate to change the radius. The integer word's complete meaning was not inferred from this one writer. A previously saved allocator's field names were checked against those accesses rather than accepted as layout semantics.

The actual random helper takes no arguments. Surviving argument registers in the draft's second random call were not four extra parameters. Positional audio uses its proven five-argument native contract, including the fifth stack argument, rather than the desktop six-argument sound API. The light allocator takes one key and returns a light pointer; particle helpers receive their actual origin/direction/color/count arguments as applicable. No actor schema, artificial padding, unused local or invented argument was introduced.

## Preserve native precision and lifetimes

The clock is a double. The native lifetime additions use double `0.8` for two explosion variants and double `0.7` for the third, then narrow the result into the float expiration member. The image's literal bits were checked: `3fe999999999999a` and `3fe6666666666666`, respectively. Immediate float constants give radius 80 and rates 100 or 200. These are port-specific values; the desktop light constants differ.

The reconstruction retains the separate origin assignments and real light fields, with native call and random-draw order. Matching both instructions and linked literal/switch data verified the final result. No isolated experiment attributes the improvement to clock precision, lifetime values or layout alone.

## One used argument selector removes the duplicated calls

The first complete typed native candidate scored **7,060** under the same normal IDO 7.1/full MIPS1 profile. It made a positional-audio call in each leaf of both ricochet ladders. Those calls differ only in their sound-slot argument. The compiler retained the duplicated call/setup blocks; the target instead has one common call after each ladder. Extra blocks also changed the linked switch destinations. The light instruction sequences already agreed apart from downstream register identities.

The only second-control change was to declare one genuinely used sound-ID scalar, assign it the selected constant in each ladder arm, and pass it to one common positional-audio call after that ladder. Conditions, selected values, random calls and all other effects stayed in their original order. Both ricochet ladders were factored in the same candidate. This produced **7,060 → 0** with all 261 rows equal and linked data identical.

The first candidate's SHA-256 is `bede2be51e3e4906b198becd1b5161840b5a4efc45ebf69784550306811c07c9`; the second is the saved hash above. This is controlled source-shape evidence for factoring both ladders together, not first-test exactness or a measured result for either ladder alone. No compiler-pass cause was isolated. The older saved score of 7,910 used different inputs/profile and is not the controlled baseline for this change.

## Existing repair coverage and audit limits

The inspected interpreter and project pin use `decomprepair 0.6.716`; the actual registry, including available native-only metadata, was read without building Rust. Nearby source-only Python generators `tail_call_arm_repairs`, `common_arm_tail_hoist`, `joined_call_arm_split` and `switch_arm_tail_calls` each produced no child on the first typed candidate. Several offer the reverse operation or require identical tails, so their existence alone does not prove this selector is generated.

Related call factoring already exists: [decomp-repair PR #6140](https://github.com/RetroReversing/decomp-repair/pull/6140) joins two arm-tail calls using the arms' existing local pair. Inspected newer rule files also include `arm_calls_merged_after_if` and `if_else_calls_merged_ternary_argument`, for different two-arm forms. These are existing related capabilities, not a newly discovered library-wide gap. This bounded audit does not establish whether another family, newer rule or multistep path already reaches the exact four-way selector. No duplicate repair or blanket absence claim is made, and no additional compiler/app request or Rust build was used for the documentation audit.
