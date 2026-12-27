---
title: IDO MIPS I double fields and declaration order fix a conversion spill
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-27
families: typed_draft, allocation_lever
---

A 57-instruction N64 renderer wrapper publishes a child record, converts one of its doubles to a signed word, and adds the converted value back as a double to another field. The signed word also feeds two calls that enqueue draw records. The target spills that word across the first call.

The inherited byte-offset source scored 1301 under the active project profile. It scored 27 when freshly judged under IDO 5.3 with the MIPS I flags above. Five rows differed in floating-point register allocation around the conversion and addition. The other two rows used the same spill and reload instructions at different stack offsets.

The existing `typed_draft` family turned the byte-offset double accesses into named fields and scored 2. The existing `allocation_lever` family then moved the signed integer declaration above the interior record pointer declaration. The integer moved from stack offset 0x28 to 0x2c and the source scored 0. The app independently applied the exact compiler trial and recorded a match. Using the narrower confirmed callee prototypes also scored 0.

Caching the root pointer in the raw-offset source scored 1678. Reading the published record through a local copy scored 630. The two successful edits were measured separately in the repair chain on this function.
