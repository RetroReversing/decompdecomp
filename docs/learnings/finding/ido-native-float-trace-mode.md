---
title: Recover native float trace flags before comparing IDO source and profiles
kind: finding
compiler: IDO 7.1 / IDO 5.3 -O2 -mips1
evidence: controlled
date: 2026-12-31
---

A trace flag that looks Boolean at a call site may still use a float ABI. In one native Quake
`LightningDamage` routine, the trace callee moved its third integer argument register into the FPU with
`mtc1`, then used `cvt.w.s` before passing the converted mode onward. This established that the incoming
bits represented a single-precision float, rather than an integer flag. The caller prototype and zero
literal needed to preserve that interface.

A generic synthetic illustration, not the extracted caller, is:

```c
void query_line(float *start, float *end, float mode, void *ignore);
query_line(start, end, 0.0f, object);
```

Although integer zero and float zero have the same argument bits here, their source types led to different
zero-materialization instructions in the measured caller. Correcting the prototype and literal removed
three opcode differences. This is observed instruction selection for these inputs, not a universal rule
for all Boolean arguments.

The typed reconstruction had already recovered real three-float buffers for normalized direction, shifted
trace endpoints and particle direction. It preserved all three traces, hit deduplication, trace-global
rereads after damage callbacks, and the published routine's unusual assignment that makes two direction
components equal. It also retained the native particle interface's float color/count arguments and color
224, rather than replacing that value with the published QuakeC routine's 225. Those broader native/type
recoveries were combined prerequisites, not isolated controls.

The later edits and complete profiles were measured against the same 210-instruction target:

| Source form | IDO 7.1 score | IDO 5.3 score |
| --- | ---: | ---: |
| Initial typed source: integer trace mode, offset-vector-first sums | 1155 | 1020 |
| Float trace mode; sums unchanged | 555 | 420 |
| Float trace mode; published point-first sums | 135 | **0** |

Profiles:

- IDO 7.1: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`
- IDO 5.3: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`

Each row used identical source under both complete profiles. The first controlled edit changed the trace
mode's prototype and literal together. The next exchanged the two operands of each of six endpoint sums
to match the [published LightningDamage expression order](https://github.com/id-Software/Quake-Tools/blob/master/qcc/v101qc/weapons.qc#L437).
Thus this is a staged matrix, not a complete factorial test of every ABI/order combination.

An additional initializer control replaced the three-float particle-direction array with a three-float
record in the float-mode, offset-vector-first source. Under IDO 7.1 it still scored 555; that representation
change did not improve the result and was discarded. No other initializer/profile combinations were tested.

For the final identical source, IDO 7.1 retained 27 rendered register differences, including temporaries
used by the initializer copy, while IDO 5.3 was byte-identical. The comparison does not establish an internal
allocator or scheduler cause, nor isolate compiler generation from the listed warning-option difference.

The earlier saved score 16148 was historical, not a new untyped baseline. The app independently verified
the exact final pair in trial `61d44b953896bf0ca97d`, then saved it. The persisted source equalled that
candidate, the per-function IDO 5.3 profile agreed, and rereading the saved diff confirmed all 210 instructions
matched with score 0. Private C, target assembly and pool bytes are excluded from this entry.

For the broader workflow, see
[retesting canonical source after a compiler profile change](ido-retest-canonical-source-after-profile-change.md).
This is one controlled function case; it establishes neither a new generic repair family nor a compiler-wide rule.
