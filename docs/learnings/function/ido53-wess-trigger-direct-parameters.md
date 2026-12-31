---
title: IDO 5.3 WESS trigger matches after removing the complete redundant parameter-copy group
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 185-instruction WESS sequence trigger allocates a free sequence, initializes its
tracks, updates handle flags and counts, and returns a one-based handle. Its public
counterpart is [wess_seq_structrig in wessapi.c](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/wessapi.c#L793).
That counterpart establishes provenance, not the original game's source identity.

The complete native-adapted routine used genuine Sequence24, Track80, TrackData12,
Header20 and TriggerPlayAttr20 roles. An explicit caller stores the attribute pointer
as the fifth argument at outgoing stack offset `0x10`; the other four arguments are
the sequence-data pointer, number, type and handle mode. The initializer consumes
three arguments, whereas the following entry-assignment helper consumes two: that
callee overwrites its incoming third-argument register before reading it. Copying a
neighboring prototype would have retained an unsupported extra formal.

Both limits are actual word counters converted to unsigned bytes. The object has
`R_MIPS_LO16` addend 3 for each counter, selecting the low byte on this big-endian
machine. Byte indices/counts, the signed-short remaining count, individual flag stores,
all success/failure branches and helper order follow native evidence. No data object,
padding or extra argument was introduced.

Two local judges used the exact compiler/flags above, with captured ELF artifacts:

| Source | Score | Frame | Retained sequence-index home |
| --- | ---: | ---: | ---: |
| Complete public automatic roles, including five forwarding parameter copies | 15 | `0x78` | `sp+0x44` |
| Entire five-copy group removed; unchanged parameters used directly | 0 | `0x60` | `sp+0x40` |

The first result differed only in 15 stack operands; all other instructions, registers
and ordering matched. The second source removed all five redundant local declarations
and their assignments, then replaced their uses with the original unchanged parameters.
Field operations, branches, calls, constants and types otherwise stayed fixed. The
captured object defines the 740-byte routine, with compiler text alignment and no
data/BSS definitions. The judge compares linked bytes, not raw unresolved relocations.

Parent source SHA-256:
`ab1cd56e9ff634669f70783a5f28233f97e88f7600c64f549d682a99de1016e8`.
Exact child SHA-256:
`bff511a8730df9861582be144038607239604e419d111ac91cf10a696c712a33`.
Exact ELF SHA-256:
`5700e8a40367054b8026faa92c0c7f4002d4a6320126af608d5101bf4fcc2302`.

The app diagnostic was exact, ordinary submission saved matched0, and both persisted
source payloads retained the child hash and full profile. An independent saved-source
judge then reproduced all 185 instruction rows equal. Publication cleanup completed.
An initial diagnostic request was rejected before compilation because its old-text
match included an extra fence blank line; correcting that request did not change C.
No further source or profile variants were needed.

This is controlled evidence for removing the complete redundant forwarding group in
this function, plus verified evidence for the resulting whole source/profile pair.
It does not establish that each copy independently changes a frame slot, explain
individual slot packing, or prove original local names. The related
[stop-sweep entry](ido53-wess-stop-sweep-native-budget-low-byte.md) covers the word-limit
conversion in a different routine; this case adds the five-copy removal measurement
and the distinct three-versus-two-argument helper contracts. No generic rewrite is
claimed without checking parameter writes, address escapes and macro context.
