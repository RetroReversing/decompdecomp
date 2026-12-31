---
title: IDO 5.3 RocketTrail local exact from a real static, pointer lifetime and VectorAdd order
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-31
---

**SAVED EXACT after the initial local-only record.** A 446-instruction N64 particle-trail function reached
score 0 in the attach-only local judge. A coordinator independently reran the frozen
source with the same complete profile and also obtained byte-identical output.
An ordinary app diagnostic subsequently returned EXACT. The original save request
then completed with MATCH after 1,017 seconds of collecting the same pending call;
no duplicate save was sent. Read-only verification confirmed matched score 0, both
persisted source hashes equal to the exact child below, and its complete IDO 5.3
profile. A separate coordinator reread of the saved source then completed with exit 0:
matched best 0, all 446 instruction rows equal, and the full persisted source hash
verified. This supersedes the earlier LOCAL BYTE-EXACT / NOT SAVED status. No game C,
assembly, ROM bytes or assets are included here.

The public counterpart is `R_RocketTrail` in
[Quake's WinQuake/r_part.c](https://github.com/id-Software/Quake/blob/bf4ac424ce754894ac8f1dae6a3981954bc9852d/WinQuake/r_part.c#L537).
Its complete automatic group and genuine function-local static counter were retained.
The native port's particle fields, opacity, case constants, default behavior and
per-case writes were checked independently; the public source was adapted to those
facts. This establishes provenance, not original N64 source or local-name identity.

Every source step below used exactly:

```text
ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

Each row is a separately frozen private source. The local judge measured the whole
function serially; hashes identify private evidence, not public fixtures.

| Score | Source SHA-256 | Change from the preceding row |
| --- | --- | --- |
| 8327 | `274fbc1c14653f59bb53bae2757997c8dfc93da406713cd97e86d73b0c37d0d0` | Complete typed native adaptation |
| 6775 | `7f3cdc862832541ace78819654ece7092c22ee797e6f62387b5b8b979da1666f` | Use the genuine published double literal `0.3` instead of a mutable extern load |
| 1280 | `75315fee5f9c82e7d62fc2b16ed16fc538b9ebe9e0acff93d04e310921e844de` | Define the real public function-local static counter instead of declaring it extern; used statement text unchanged |
| 525 | `104644d489a21ba7174ba4071fc595adf4fe04cd9cd2ba15335a5cca5527fb81` | In two native-equivalent arms, assign lifetime before the existing opacity/type stores |
| 40 | `445893b859b3639102e440af261c270f87a549324f05e68e242c06a17958220f` | Assign the existing particle pointer before its null test, then test that pointer |
| 0 | `44fcee19375fc1943c28d0011f46b8754f48adea1769df854dc3c5561e8fd800` | Restore the public `VectorAdd(start, vec, start)` operand order in the three existing additions |

The literal's double word was read from the native pool and agreed with published
`0.3`. The native RNG writes only its separate generator state; it does not modify
the lifetime global or literal pool. The source change allowed the invariant literal
load and floating-register/stack homes to match. This is not permission to replace
arbitrary mutable globals with constants or to hoist loads across unknown calls.

The static is a real four-byte zero-initialized state object. Native boot clearing,
all named references, absence of materialized address escapes in those references,
and the public declaration were checked privately. The emitted ELF has one static
at BSS offset zero, within a 16-byte section aligned to 16 bytes. That tail rounding
is compiler-generated, not authored padding or an additional source variable.

The intermediate 1280 source was **not link-clean**: its last counter relocation pair
had shifted, and strict linking could not resolve one reference. No address was forced
and no validation was relaxed. In the exact child, all six HI16/LO16 counter relocation
sites match their native offsets and refer to the same BSS offset zero. The normal
strict linker accepts their consistent native placement and the required data.
The retained exact ELF SHA-256 is
`fb6a157473857f6321d2f0e10e4bfdd41546fe2a8a20d68b085cbb01bdabb6be`.

The 1280 → 525 control crosses no call: lifetime, opacity and type are distinct fields,
and their stores do not alias the time global. It fixes the native double-load/store
schedule and clears the intermediate link/data discrepancies. The 525 → 40 control
changes the existing pointer's live range without adding storage: the native code loads
the current particle directly into a saved register before its null branch. There is
no call or intervening store between the original null test and pointer assignment.

The remaining six rows at 40 were only floating load operands/registers in the final
vector addition. The public [call at line 637](https://github.com/id-Software/Quake/blob/bf4ac424ce754894ac8f1dae6a3981954bc9852d/WinQuake/r_part.c#L637)
uses `VectorAdd(start, vec, start)`; [mathlib.h line 43](https://github.com/id-Software/Quake/blob/bf4ac424ce754894ac8f1dae6a3981954bc9852d/WinQuake/mathlib.h#L43)
expands it to three component additions, with the first macro operand before the
second. Restoring that source order made the generated
native operand order exact. This result relies on actual linked instruction equality,
not an assumption that exchanging floating operands preserves every NaN payload.

Negative controls, all measured from the 1280 static-counter source:

| Control | Score |
| --- | ---: |
| Add `register` to the genuine nonescaping particle pointer | 1280; same code digest |
| Unchanged source, IDO 7.1, identical full flags | 1280; same code digest |
| Unchanged source, IDO 5.3 with only `-g3` added | 2145; worse, binding issue retained |

This complements the existing
[function-static counter example](ido-o2-function-static-counter-and-dead-first-tick-arm.md),
which concerns a halfword counter and a genuine dead first-tick arm under MIPS2.
It does not establish a new general static-allocation rule. Here the evidence includes
the real state object's initialization and all six relocation sites, plus separately
measured pointer-lifetime, assignment-order and published vector-add controls.

An offline applicable-registry generation audit emitted 182, 181, 174, 178 and 178
proposals from the five successive nonexact parents; none was token-equivalent to its
next measured child. This is bounded generation evidence, not proof that all app lanes
lack the repairs: `float_literal_global`, for example, also needs native word metadata
that generic CLI generation did not supply. Existing nearest families include
`extern_scalar_function_static`, `constant_store_load_order`, `condition_assign_reread`
and `ido_sum_operands_exchange`. Request `1798724012-86a2` asks for a safe context/boundary
audit before extending these. It was queued with `--anyway`, without another compiler
preflight. No broad extern-to-static, load-hoisting or floating-commutation rule was
shipped from this one function.
