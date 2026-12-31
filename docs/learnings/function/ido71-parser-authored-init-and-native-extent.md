---
title: 'IDO 7.1 parser: authored init position and complete native field extent'
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

**Saved and independently verified.** The N64 Quake counterpart of `ED_ParseEdict` matches all 125 instruction rows with IDO 7.1 and:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

One ordinary exact compiler trial and suggestion saved the final source, shared header and function-specific profile. Independent saved-state verification confirmed score 0, all rows and both source hashes. The owned publication session was revoked and removed.

- Best and matched source SHA-256: `9916b2b05a293b7d2d258792db9d9de9a3ca5bd187cb41605562cd2a8346b3db`.
- Shared header SHA-256: `0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43`.
- Exact app trial: `18a4ae90317f0edf7163`.

## Restore the authored position of a used scalar

The authentic counterpart is id Software's `WinQuake/pr_edict.c`, `ED_ParseEdict`, at Quake revision `bf4ac424ce754894ac8f1dae6a3981954bc9852d`. Its dictionary loop parses a key and value, handles the scalar-angle compatibility case, renames the legacy light key, trims key whitespace and ignores underscore-prefixed utility keys. Native omissions of desktop error paths and the native extra class-index dispatch remain part of the port's behavior.

A retained typed source scored 60. Its only two differing instruction positions exchanged the immediate assignment of one with a string-address setup. The source set its used `init` scalar before the key rewrites. The public authored body sets it after parsing the value and before the utility-key `continue`. Moving only that assignment to the authored position produced 60 → 0 under unchanged normal IDO 7.1/full MIPS1 flags.

This local is declared, never address-taken, and read after the loop. No crossed statement reads, writes or exposes it, and the crossed region has no path that bypasses the later assignment. Utility keys still count as a nonempty dictionary. These facts justify this particular move; they do not justify arbitrary flag or memory-store motion across calls. The compiler still schedules the assignment earlier than its source position. The responsible compiler pass was not isolated.

| Controlled input | Profile | Score |
| --- | --- | ---: |
| Retained typed source, unchanged | Normal IDO 7.1/full MIPS1 | 60 |
| Same exact source | IDO 7.1 `-g3`, otherwise identical | 1,250 |
| Same exact source | Normal IDO 5.3, otherwise identical | 60 |
| Only restore authored `init` position | Normal IDO 7.1/full MIPS1 | 0 |
| Complete native entity schema and correct index ABI | Same normal IDO 7.1 | 0 |
| Correct known callback prototype and mark unproven contracts | Same normal IDO 7.1 | 0 |

The retained 60 source has SHA-256 `81803aa96e2b8150ea23e427782fb104478de34355655977c03eedbe06887a6b`; the isolated assignment-position result has SHA-256 `4fb1f114eb3e6bd64e5a8ed6207f988c74ba967acae2e7950300c53e42fb3256`. These are private diagnostic artifacts with the earlier incomplete entity view, not the final saved source. The full-schema correction has SHA-256 `9ac02c408a8b9bc3f16c94f7b9f41b2709bc5f1b3f3569359b4c96f2f2f69193`; the final callback correction gives the saved hash above. No isolated compiler benefit is attributed to either 0 → 0 correction.

## Derive the whole destination extent from its initializer

The first local zero was withheld from publication because its declared vars subobject contained only 628 bytes, followed by a separately declared class-index member. The generic field writer can write beyond that prefix. Equality of the pointer value does not make the short subobject a truthful description of the writer's destination.

The native table contains 139 real field definitions, each a 12-byte record holding a type, name pointer and byte offset. Its offsets are zero in the original image: they are initial values. A native initializer walks the complete table and assigns offsets by type width. Halfword fields consume 2 bytes, vectors consume three 4-byte floats, and the other observed word or reference types consume 4 bytes. The field writer independently corroborates these widths with its stores.

Walking the entire authentic table yields `EntVars` of exactly 660 bytes. Its last field ends at that boundary. The vars record begins at entity offset `0x3c`, producing `Entity` of 720 bytes. Previously matched allocation/indexing and vars-clearing code independently corroborate those extents. The complete private typed schema and name/type/offset/width map were checked field by field; they are deliberately absent from this repository.

The table calls the class-index slot `entitytype`, at vars offset `0x274` / entity offset `0x2b0`. The parser special-cases the textual key `classname` and stores its lookup result there. Fifteen actual halfwords follow that member. The final parser uses the full vars record, its actual member, and the address of that record when calling the generic writer. This corrects the subobject boundary without invented storage or frame padding.

## Keep width evidence separate from callable contracts

The native class lookup returns a full signed word index; the parser's `sh` narrows it into the halfword member. Declaring the lookup itself as returning a signed halfword was not the actual helper ABI. The field writer takes three real arguments: vars base, definition record and token text. The token parser takes one input pointer and returns the advanced pointer. String compare and copy use two pointers, length uses one, and formatting has the actual buffer, format and variadic string argument. Callee bodies and native call sites were inspected rather than inheriting stale draft declarations.

Field metadata proves callback storage width and position, not a callback's parameter list. The known pain callback takes an actor pointer and a float damage value, corroborated by a native pain routine and the public callback declaration. Other unused callback argument lists remain explicitly unspecified in this private parser schema and require validation before use. This parser invokes none of them. The callback declaration correction retained exactness and did not cause the earlier score improvement.

## Repair coverage and limits

Existing `statement_slide`, `independent_statement_swap`, `statement_across_call` and `paired_statement_moves` were inspected and their Python source-only generators run on the retained 60 source. They produced 0, 1, 1 and 0 children respectively; none directly restored the isolated exact source. Their straight-line, adjacent-call or control-flow barriers explain the local coverage limit. `assignment_guard_sink` covers a different terminal guard/continue shape. This is not a claim that every registry family or multistep path was exhausted.

Private repair request `1798751050-d711` records the specific extension: bounded movement of an unescaped used scalar across a proven independent structured region. It needs scope, effects and path checks, including exits and intervening uses; a broad textual JSON rewrite would not establish those conditions. It was queued with `--anyway` to avoid the queue's compiler preflight. No Rust build, new rule, app request or judge run was needed for this documentation task. The evidence establishes one authored-source scheduling correction and a separately necessary native schema correction.
