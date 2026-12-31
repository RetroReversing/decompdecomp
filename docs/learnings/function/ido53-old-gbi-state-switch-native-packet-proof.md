---
title: IDO 5.3 matches an old GBI state switch reconstructed from native packets
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-31
---

A 673-instruction N64 display-list state setter matched on the first measurement of a complete
native reconstruction using the installed SDK's old GBI1 definitions. It accepts an integer mode,
checks a state cache and selects among ten supported modes. Two logical modes share one native arm.

The complete source matched with exactly:

```text
ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
```

The local judge reported score **0**, with no rendered differences. An app compiler experiment then
returned exact, and its stored source/profile pair was verified and saved. A separate judge of the
persisted source independently confirmed all 673 instructions equal under that persisted profile.
The saved best and matched source both have SHA-256
`1814f43e0ccd918c817eb8d37b9e852b3a4b1a3224515416c866dbdf46c59b78`.
No alternate compiler or flag sweep was needed for this reconstruction. The project retained a
historical best score of 74,965; an earlier diagnostic on a distinct draft/profile recorded 9,730.
Those historical scores were not replayed for this comparison and do not isolate a macro's contribution.

The source followed a complete native packet proof rather than replacing stores by opcode alone:

- The actual jump table, including the shared arm and physical code order, supplied the switch.
  A small interpreter executed the original integer instructions and branch delay slots over 21
  representative runs. Their union covered all 673 instruction addresses; this was native trace
  coverage, not a candidate compile or an exhaustive graphics/hardware test.
- Every supported mode's complete command sequence was compared with the selected SDK macro
  equations. The old `gSPSetOtherMode` form was selected explicitly; a similarly named GBI2
  definition in the same header would encode different words.
- Cache hits emit no display-list command and leave the cache unchanged. On a changed mode, the
  initial pipe sync and full mode cache update occur **before** dispatch. Changed unsupported
  values therefore still emit that sync and update the cache. Rejecting unknown modes first
  would change native behavior. Invalid boundary inputs were included in the trace checks.
- The SDK `Gfx` representation uses two unsigned word members through `words`, in a union with
  its genuine 64-bit alignment member. It agrees with the native eight-byte command stride and
  word offsets. Macro packet pointers are real used locals; no invented temporaries, frame
  padding or command tables were introduced.
- Palette-load tails reference the existing 16-bit palette object. Each complete six-command
  tail agrees with `gDPLoadTLUT_pal256`; no palette values or replacement asset were invented.
  Combiner and render-mode parameters remained literal fields where a complete symbolic SDK
  name had not been independently proved.

The private canonical source was separately parsed to check all ten cases against that packet proof,
as well as the cache/sync/switch ordering. Its full 673-instruction exact result verifies this **whole
source and compiler-profile combination**. There was no ablation of the union representation, block
scopes, macro choice, case order or individual argument expression. Their individual causal effects
are unmeasured, and matching the SDK's encodings does not prove original SDK source identity.

Read this alongside the [IDO bare-block cursor result](ido-gbi-bare-block-cursor.md) and the earlier
[GBI command-run observations](gbi-macro-commands-display-list-runs.md). Those entries cover related
macro and cursor shapes, including cases where mechanical replacement worsened a score. This case
adds a complete state-machine and packet proof under IDO 5.3; it is not a general rule that all raw
command stores should become SDK macros. The game function remains ordinary reconstructed C, not
an SDK classification or exclusion.

The exact app trial was `ae2c7daaed01a1c29722`. Private source, assembly, packet-word traces and palette
data are not reproduced here. These are private game-compiler measurements; documentation metadata
tests do not recompile the game or reproduce the match.
