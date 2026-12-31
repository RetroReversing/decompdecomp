---
title: 'IDO 5.3 backpack pickup: recovered evidence and forwarded helper arguments'
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

**Saved and independently verified.** Quake's `backpackTouch` at `8000EFC0` matches all 255 instruction rows under IDO 5.3 with:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

One ordinary app trial and suggestion saved the exact source, header and function-specific profile. Independent saved-state verification confirmed score 0, all 255 rows and both full source hashes. The publication session was revoked and cleaned up.

- Best and matched source SHA-256: `dd3ca6884eb159aacbf2ed1e3ddcb6815d79b550333d8dc6c4d49a4156a92304`.
- Header SHA-256: `0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43`.
- Fresh exact app trial: `34706c13d4d2480a4466`.

## Recover evidence before claiming a new source improvement

The inherited project score was 14166, but an earlier note already documented a typed local frontier at 105 under IDO 7.1 MIPS1. Its shared separator snapshot preserved the native frame and left 21 register differences. The note retained only 3063 bytes of that source, ending after the nail-message clause; neither a complete private source nor a durable compiler trial was found in the bounded audit.

The missing rocket/cell clauses and final pickup/weapon sequence were recovered from the complete native body and the retained prefix. This is a recovered frontier, not new canonical work. The first comparison scored 1605 because the note used the obsolete `hstrlen` name for ten calls. Correcting only that name to the project's actual `stringLength` restored the old 105 result. It did not discover a new source shape or repair the separator logic.

[The official QuakeC BackpackTouch counterpart](https://github.com/id-Software/Quake/blob/bf4ac424ce754894ac8f1dae6a3981954bc9852d/QW/progs/items.qc) supports the pickup's identity and roles. That public QW revision includes modes and networking absent from native. The earlier note named a different QuakeC edition that was not independently retrieved here; the recovery does not claim exact original source provenance.

## Native widths and forwarded argument contracts

The native view uses a name pointer, float health, word inventory flags, and signed halfword class, weapon and ammunition fields. Opaque spans represent unexamined intervening entity fields. This partial view is never indexed or measured with `sizeof`, and does not claim to define the complete entity. Independent entity-stride evidence and the sound/client helpers establish the actual 720-byte entity stride. The stack message buffer and separator/count locals are used storage, with no invented frame padding or unused allocation variables.

The sound call supplies four real arguments: actor, effect, volume and level. Its forwarding thunk leads to a matched helper that reads actor bounds/origin, preserves volume and level, and forwards the positional sound inputs. A stale matched thunk declaration omitted parameters; that declaration does not invalidate the native caller/callee evidence.

Likewise, the pickup-flash helper forwards its actor argument to the matched entity-to-client conversion, which computes an index using the native entity stride. Its old no-argument declaration must not be copied into this caller. The removal thunk also forwards the actual actor. These are native ABI facts, not extra arguments retained to obtain a score. No sound content was fetched or generated.

## Controlled comparison

Each measurement retained full flags, source/header hashes and complete judge rows privately.

| Control | Profile | Score |
| --- | --- | ---: |
| Recovered source with stale `hstrlen` calls | IDO 7.1, full MIPS1 flags above | 1605 |
| Correct only the current symbol name | Same | 105 |
| Add `-g3` to that correct source | Same plus `-g3` | 325 |
| Keep the correct source unchanged; select IDO 5.3 | IDO 5.3, identical full flags | **0** |

At 105, all 255 instruction positions, opcodes, branches, frame operands and linked data agree. The 21 register occurrences begin at three separator `sltu` results: IDO 7.1 reuses the input register, while the target uses temporary destinations, with later allocation differences. Selecting IDO 5.3 closes them on exactly the same source. This isolates a compiler-version effect on this whole function; it does not identify a particular optimization pass. The negative `-g3` control also changes scheduling.

Older searches had already ranked IDO 5.3 near exact on older C, so this is not a first discovery of that compiler profile. The earlier canonical improvements and rejected boolean-hoisting control remain historical evidence, not measurements newly performed in this round.

## Existing automation coverage

The app's existing `opt_levels.twin_profiles` offers IDO 5.3 from IDO 7.1 with unchanged flags. No new source rewrite explains the controlled 105-to-0 result, and no new repair is justified. Correcting an obsolete symbol is existing source-freshness handling; recovering a truncated private note is evidence maintenance. Automatic lane scheduling and budgets were not tested.

No game C, ROM bytes or assets are included here.
