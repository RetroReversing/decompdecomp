---
title: IDO O2 button movement scale uses an existing float local
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: controlled
date: 2026-12-31
---

A native button initializer in Quake matched with IDO 7.1 and these exact flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The complete public counterpart is `Quake-Tools/qcc/v101qc/buttons.qc`,
`func_button`, lines 104–158. Its automatic declaration block is
`local float gtemp, ftemp;`; neither name is used in that public body. The
native reconstruction retained that complete block as `float gtemp, ftemp;`,
all four sound branches, both health/touch arms, defaults and the final movement
calculation. Entity offsets, compact native values and the three call ABIs came
from the target and matched callees. The original N64 C and its declaration
identity are unknown.

The whole reconstruction scored **10** under both IDO 5.3 and IDO 7.1 with the
flags above. Only the last float subtraction and its argument transfer differed:
the target used `$f0`, while the candidate used `$f4`. No other rendered
instruction differed.

Binding the final float scale to the already declared `ftemp` immediately before
the vector operation gave **10 → 0**, byte-identical, under IDO 7.1:

```c
/* Before: the float scale is an expression in the call. */
vector_add_scaled(base, magnitude - lip, direction, out);

/* After: an existing, previously unused float local carries that value. */
ftemp = magnitude - lip;
vector_add_scaled(base, ftemp, direction, out);
```

This sketch abbreviates the unchanged magnitude expression. The measured pair
kept its float dot product, comparison against double zero, conditional float
negation and subtraction intact. No local, type, floating operation or branch
was added. No calls or writes intervene between the assignment and the call;
the other arguments are member-array pointers with no evaluation side effects.
The target computes the scalar before setting up those pointers. Both the local
judge and a durable app diagnostic accepted the complete after-source, and the
app saved it as matched with score 0 and the same full source hash.

Adding only `-g3` to the before-source under IDO 7.1 was a negative control:
**10 → 380**, with prologue ordering and an extra instruction as well as the same
two float-register rows. It did not solve this case.

The earlier saved machine drafts scored 6031 and 5100 under the project's MIPS2
profile. Those are separate, substantially different sources; they do not
isolate this binding change. The 10 → 0 pair does isolate it. A register-allocation
explanation remains a hypothesis, not a compiler-source result. Neither the
public declarations nor the target frame size proves individual N64 local homes.

The full installed registry, including Rust-only families and shipped/home JSON
rules, was checked before proposing a repair. The closest existing family,
`f32_call_arg_local_reuse`, produced no child for this source: it handles
self-products or explicit float dereferences rather than the complete
macro-derived float difference and its unused comma-declared carrier.
`call_argument_scratch_local`, `argument_sum_dead_local`,
`call_argument_result_local`, `float_value_stage`, `leaf_block_staging`,
`float_sum_fresh_local`, `float_cfg_local_reuse` and `local_split_reuse` also
produced none. An extension is on the repair list, with the private measured
pair and the requirement to prove scope, float type and macro purity before
moving a call argument into an existing local. This entry does not claim that
the current permuter can recover the match automatically.
