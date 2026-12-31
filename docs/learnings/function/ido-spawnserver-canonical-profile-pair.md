---
title: IDO SpawnServer matches under 5.3 with unchanged canonical C
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A private 197-instruction server-spawn routine is saved and independently
verified exact. The controlled **190 -> 0** improvement changes only the
compiler from IDO 7.1 to IDO 5.3 on identical canonical C and full MIPS1 flags.
The 7.1 result differed in 38 register rows. This establishes one profile pair,
not a general allocator explanation. No game C, assembly, ROM bytes or assets
are included here.

The public counterpart is `SV_SpawnServer` in
[official Quake sv_main.c](https://github.com/id-Software/Quake/blob/master/WinQuake/sv_main.c),
verified by the complete native call sequence: select the map and skill, reset
entity globals, allocate entities, initialize clients, load the world model,
build the spatial tree, precache inline models, initialize the world entity,
parse its entity text, process resources and run two physics frames. It is not
`ED_LoadFromFile`; that is a called helper. The native adaptation retains its
actual two-client setup, model/entity records and port-specific resource work
rather than importing PC networking or VM layouts.

Before comparing compilers, the typed source's entity-variable view was
corrected. It described a short byte array followed by named fields, while the
clear covered that array and those fields together. A genuine **660-byte**
variable subrecord now describes the complete cleared object, starting at byte
60 of the **720-byte** entity. All named field offsets and the entity stride
remain unchanged. Existing opaque spans describe unexamined native fields;
no new storage, allocation padding, qualifier or alias was introduced.

This object-extent correction **ties 190 under IDO 7.1**. It is a correctness
and modeling improvement, not a measured byte improvement or proof of the
original declarations. The older incomplete view was not recompiled under
5.3, so its necessity for exactness was not isolated. The complete adapted
source still uses the actual native call contracts: pointer/count memory
clears, entity-index lookup with pointer result, model-name lookup with pointer
result, explicit high-hunk mark zero, no-argument reset/tree/physics calls, and
the native signed sound field. No additional or stale arguments were added.
The observed allocation of 384 entities occupies 276480 bytes, within the
signed allocation formal's range. These checks cover the native normal domain,
not arbitrary invalid indexes, overflowing counts or malformed game state.

All four fresh local judgments used these full replacement flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

| Control | Score |
| --- | ---: |
| Corrected complete variable record, IDO 7.1 | 190 |
| Same source with the explicit signed `sizeof` cast removed, IDO 7.1 | 190 |
| Unchanged canonical source, IDO 7.1 with `-g3` added | 360 |
| Unchanged canonical source, normal IDO 5.3 | 0 |

The exact canonical source SHA-256 is
`a2e67eba8d05bed636ccae01fdaaa229ebc9fa5f7c24f94fbee358253134e413`.
The coordinator independently reproduced exactness. Fresh owned trial
`c5147f625b0cdc9dd498` confirmed the IDO 5.3 pair; one ordinary suggestion saved
it. Read-back and the coordinator's independent saved check confirmed matched
0, all 197 rows equal, both full source hashes, the saved header and profile.
Supported cleanup revoked the owned connection and removed its private session.

The existing alternate-IDO workflow already covers the decisive compiler
comparison: `app/opt_levels.py` defines sibling IDO versions and exposes them
through `twin_profiles`. No new C mutation, JSON rule or general reconstruction
repair is established by this match. Keep the source-model correction and the
controlled compiler-version result separate when reusing this evidence.
