---
title: IDO 5.3 homes and reuses an overwritten signed halfword formal
kind: function
compiler: IDO 5.3
evidence: observation
date: 2026-12-26
---

A 22-instruction N64 leaf uses a signed halfword table to remap an
index. It writes the indexed record address to an out pointer and
returns an independent word table entry. The target sign-extends the
first argument and stores its original register value in the incoming
argument home. Its signed table load then overwrites the first
argument register.

The draft declares a word formal, casts it to a signed halfword in the
subscript, and stores the result to a separate local. Declaring the
formal as `s16` and overwriting it directly with the signed table value
restored the argument store and the register used for both result
lookups.

The unchanged profile was
`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

| Source variant | Judge score |
| --- | ---: |
| Saved word formal and separate local | 195 |
| Word formal with explicit narrow cast and reassignment | 160 |
| Signed halfword formal and separate local | 155 |
| Signed halfword formal overwritten by the lookup | 0 |

A typed record array and the original byte-stride address expression
both reached zero with the last form. Addressing the word parameter
home via a big-endian halfword pointer scored 375. The prebuilt
`signed_halfword_lookup_reuses_parameter` rule emitted one child from
the draft. Its C was byte-identical to the submitted match, and the
isolated judge scored it zero.
