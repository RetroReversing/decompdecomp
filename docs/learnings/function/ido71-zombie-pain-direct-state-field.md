---
title: IDO 7.1 zombie pain callback with direct state reads
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A native 91-instruction pain callback corresponds to `zombie_pain` in the public Quake-Tools
`qcc/v101qc/zombie.qc`. The public routine resets health, ignores small damage, preserves a downed state,
selects a longer reaction after a large or repeated hit and otherwise dispatches among four random reactions.
Its callback takes an attacker entity and floating-point damage. The attacker is unused in this routine but is
a genuine argument, not storage introduced for matching. No game-derived C, ROM bytes or media are included here.

The saved source scored 1405 under its saved profile. Historical diagnostics under the full IDO 7.1 MIPS I profile
above scored 5: every instruction matched except the operand order of one `beq` comparing a cached signed-halfword
state with the downed-state constant. Swapping comparison operands while retaining the local still scored 5.
A constant-local variant and IDO 5.3 also scored 5; adding `-g3` to the earlier IDO 7.1 candidate worsened it to 825.
These are retained historical measurements, not experiments rerun for this result.

The public routine reads `self.inpain` directly. A new source control removed the cached state local, used the
actual native signed-halfword field reads in both conditions and wrote the downed-state comparison with the
constant first. It also restored the callback's attacker-pointer declaration. This combined source change reached
score 0 under the full profile above on the first local compile. The earlier constant-side swap alone had not
recovered that branch. The experiment does not isolate the contribution of each edit or establish which compiler
pass determines the branch operand order.

A subsequent declaration cleanup preserved score 0 in independent normal judging: the actor and actor-globals
objects remain opaque, the globals object is no longer falsely declared as a scalar, and the actor pointer and
attacker parameter use the genuine pointer type. Only observed native fields are accessed; no aggregate prefix,
suffix or fabricated extent is declared to place them. This final version was submitted through an exact compiler
trial and ordinary approval. Saved source/header/profile readback and an independent saved diff confirmed matched
status and all 91 instructions equal.

The public QuakeC routine establishes behavior and callback roles, not the original native C declarations.
Native evidence supplies the signed-halfword pain state, single-precision health and time fields, single-precision
random return, conversion to double for the three probability comparisons and the actual zero-argument dispatch
calls. The native code's precision and call targets were retained rather than inferred from desktop C or assumed
particle layouts. No complete actor layout or double-precision time field was inferred.

Existing repair coverage was checked: `comparison_sides` already offers operand-order changes, and the historical
constant-local analogue had been tried without improvement. `field_read_condition_local` provides the opposite
kind of transformation, introducing a reusable local for certain repeated field reads; it is not evidence for
safely removing this cache. The successful source combines direct reads and comparison spelling with validated
native object access. No generic literal-placement or root-field rule follows from one result. A reusable cache
removal would need to prove read equivalence across intervening stores, calls and aliases; that broader analysis
was not established here. No new safe generic rewrite is claimed.

No padding, unused locals, volatile accesses, forced registers or invented arguments were needed. The evidence is
one verified match with a public behavioral counterpart, not proof of the original source spelling or a universal
compiler policy.
