---
title: IDO frame orchestration: native records and SDK FullSync scope
kind: function
compiler: ido-7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A 142-instruction N64 frame orchestrator reached exact bytes after native interface
reconstruction, a global pointer readback, and restoration of an authentic SDK
FullSync macro. It selects normal, result and split-screen rendering, adjusts task
microcode between views, submits a fade pass and invokes an optional menu draw
callback. Desktop Quake's `SCR_UpdateScreen` is a conceptual analogue, not an
identified authored counterpart for this console-specific body.

The full profile was `ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm
-Wab,-r4300_mul -woff 649,838,712`. The normal local judge, an ordinary recorded
compiler trial and an independent check of the saved source all gave score 0;
all 142 instruction rows agreed. No game C, ROM bytes or native data are included
here.

## Native contracts before source shape

An inherited padded client structure was replaced with an opaque byte view.
Independent producers establish two 168-byte client records: one initialization
loop visits exactly two records, and another initializer clears one full record.
Both establish a real pointer field at byte offset 8. The frame routine advances
the view cursor by one record and reads that field. Its declaration leaves the
external region unsized; neither an invented tail nor an unrelated game entity
layout is needed. Other configuration regions remain unnamed byte regions whose
addresses are passed onward. A stale symbol-size annotation was not treated as
an array bound against the producer evidence.

The pinned SDK's complete `OSTask_t`/`OSTask` definitions establish a 64-byte task,
with the real `ucode` and `ucode_data` fields at offsets 16 and 24. The graphics
command uses the genuine eight-byte, 64-bit-aligned `Gfx` representation and its
word members. These contracts came from `PR/sptask.h` and `PR/gbi.h`, rather than
padding stubs or arbitrary casts.

The optional menu interface is `void (void)`: registration sites and 28 actual
draw targets agree, and the menu run loop independently distinguishes this draw
callback from its status-returning update and status-taking exit interfaces.
Direct helper implementations were also checked. One final declaration was
corrected from a signed word to the actual `u32 rgba` parameter. The same literal
argument was already supplied; this prototype-only correction retained score 0
and the identical instruction stream. Exact bytes alone had not proved the
signed declaration correct.

## Measured controls

| Source or profile control | Score | Evidence |
| --- | ---: | --- |
| Genuine SDK task/command types, opaque client view and native branch flow | 170 | 34 register-only rows; instruction order and frame agree |
| Same source with IDO 7.1 `-g3` added | 170 | No improvement |
| Same source with IDO 5.3, otherwise the same full profile | 170 | No improvement |
| Advance the global view cursor, then read the pointer through that global; remove the obsolete local copy | 35 | Seven register-only rows remain in the fade command path |
| Authentic SDK `gDPFullSync` on the post-incremented global command pointer; remove the old byte cursor | 0 | All 142 rows equal |
| Correct only the fade helper's `u32 rgba` declaration | 0 | Same instruction stream |

The 170-to-35 control preserved the pointer update and field read order, but read
the updated global instead of forwarding a separate local copy. The 35-to-0
control restored the actual pinned SDK definitions of `gDPFullSync`,
`gDPNoParam` and their supporting shift operation. The macro's genuine
block-local `Gfx *` captures the old command pointer while the global advances
once, then writes the command's two words. The obsolete function-scope byte
cursor and casts were removed; no duplicate role, dummy local, qualifier or
padding was introduced.

The earlier historical draft and combined reconstruction differ in several
ways, so their score difference does not isolate any one type correction.
The global readback and subsequent SDK macro changes were separate controls.
Their register-allocation effects are measured in this one function; they do
not identify a universal IDO pass or recover original declaration spelling.

## Existing repair coverage and remaining evidence

Static review of the installed repair sources finds related coverage:
`global_store_forward` removes a temporary in favor of a global readback;
`gbi_block_cursor` gives command cursors individual block scope; and
`gbi_macro_commands` already decodes FullSync and can restore SDK command
macros. These families were not run during this documentation task, so this
entry does not claim that they generate this exact child. No new repair is
claimed necessary from the manual result alone.

The context obligation remains: establish the actual command identity, SDK
layout, cursor increment, aliasing and pointer lifetime before applying a
rewrite. Producer-proven client extent, task members and callback contracts
require evidence outside the local function. Replacing arbitrary byte stores
with a guessed record or adding storage to change register allocation is not a
safe generic rule.
