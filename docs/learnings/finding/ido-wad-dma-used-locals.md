---
title: IDO WAD DMA reconstruction needs real local layout and wide stack evidence
kind: finding
compiler: IDO 5.3 / IDO 7.1 -O2 -mips1
evidence: observation
date: 2026-12-31
---

A near-match whose only difference is the frame size can still need a fuller source reconstruction. In one
Quake WAD initializer, a typed SDK message and a natural name-cleanup loop recovered every instruction except
the frame adjustment. A genuinely used record cursor and the declaration order of used locals then recovered
the complete frame. This is one measured case, not a rule about IDO's frame allocator.

The public starting point was id Software's
[W_LoadWadFile](https://github.com/id-Software/Quake/blob/master/WinQuake/wad.c#L61). The console adaptation
loads the header and lump directory through DMA, converts the directory's words, and lowercases fixed-length
names. The reconstruction used a 12-byte WAD header, 32-byte lump records and the genuine 24-byte SDK I/O
message layout. The DMA calls and their blocking receives followed the target; the receives passed a null
message-output pointer. The name cleanup remained a natural 16-iteration loop, rather than a transcription
of the target's unrolled body.

Complete profiles:

- IDO 7.1: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`
- IDO 5.3: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`

The saved machine draft scored 6073. The first typed reconstruction omitted an unexplained pad-field store
and scored 2439 under IDO 7.1 and 1783 under IDO 5.3. Those two candidates were incomplete reconstructions,
not established semantic equivalents.

The unexplained store needed separate investigation: the target loaded a full 32-bit stack word and stored
its low byte in a lump field. No preceding target instruction initialized that word. The word immediately
followed the SDK message, and inspection of the DMA callee's direct message stores found writes only through
the message's last field. The exact reconstruction therefore retained an explicitly uninitialized **32-bit**
local, rather than the draft's guessed byte or an invented zero. This preserves observed output under the
original compiler; it does not establish portable, defined C semantics or prove the original source's intent.
The indeterminate candidate was compiled for byte comparison only and was not executed on the host.

With that observed word retained, the typed candidate scored 772 under IDO 7.1 and **2** under IDO 5.3.
The latter matched all 150 target instructions except the two frame adjustments: the candidate reserved
128 bytes and the target reserved 136. Its SDK-message and unknown-word positions already agreed.

The remaining measured source controls, all under the IDO 5.3 profile, were:

| Change | Score | Observed effect |
| --- | ---: | --- |
| Explicit used directory-offset local alone | 5 | Message home moved; frame still too small |
| Name-byte local moved to function scope alone | 5 | Message home moved; frame still too small |
| Both used locals | 2 | Original frame-only difference remained |
| Original public filename parameter retained | 112 | Added a parameter-home store; discarded |
| Used cursor pointing directly at the name array | 1403 | Address displacement form differed |
| Used byte cursor pointing at the record, with the name's member offset | 3 | Correct frame size; message and word homes too high |
| That cursor declared before the SDK message | 3 | Home displacement reduced |
| Used directory-offset local also declared before the SDK message | **0** | Complete linked-byte match |

The record cursor was used by every name access. The directory-offset local held the converted offset used
in the second DMA request. No unused padding, volatile access, invented SDK field or extra stack array was
introduced. The app independently verified the exact source/profile pair, saved it for that function only,
and subsequently reported matched with score 0; rereading the saved diff confirmed all 150 instructions.

The practical lesson is to recover actual record and SDK layouts before tuning a flattened draft, and to
track the homes of genuinely used locals when a faithful source reaches a frame-only difference. A wide
unwritten stack read is evidence to describe explicitly, not permission to invent an initialization or
narrow its type. The internal reason IDO assigned these homes was not isolated, and the two complete
compiler profiles differ in both compiler generation and the listed warning option.

Private before/after C, target assembly and measured diffs remain in the local repair report; none are
included here. This is a verified single-function match with observed source controls, not a synthetic
regression test or a universal source rewrite.
