---
title: IDO WESS matching needs native dispatch domains and an explicit header bitfield view
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

## Case and measured result

Quake's WESS sequence-position routine at `0x80050264` needed two independent changes: a named bitfield view of
four real header bytes, and separate logical driver/engine callback objects supported by the native dispatch
paths. The exact profile was:

`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

| Measured source representation | `0x80050264` | Sibling `0x80050030` |
| --- | ---: | ---: |
| Reconstructed native record, word-mask predicate, unified callback array | 680 | 692 |
| Named header-bit predicate, byte-view clear retained | 600 | 608 |
| Native-domain-backed driver/engine objects, same predicate | **0** | **8** |

The named predicate removed every register difference. Separating the engine object then removed four table-address
operand differences. The app saved `0x80050264` as matched with best score 0 after a fresh exact compiler trial.
Independent checks confirmed the full saved best/matched source hashes and all 141 instruction rows. The sibling
remains open; its best local control is 8: frame `0x60` versus `0x58`, delta home `0x54` versus `0x4c`, and output-argument home `0x68`
versus `0x60`, with equal register-save offsets. This is one verified match and a sibling limit, not a general repair.

## Public source is a lead; native domains establish the reconstruction

The algorithm was identified in
[Erick194/DOOM64-RE WESS sources at commit 205d765a8e1fa129899cc8be9558358f3a8c6c76](https://github.com/Erick194/DOOM64-RE/tree/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64).
That project is itself a reconstruction. Its `DrvFunctions[36]` declaration and byte-only header do not establish
Quake's original declarations. Adjacent callback regions can form one C array or distinct objects; contiguity and
generated labels cannot decide this alone.

The native audit used actual pointer contents, function roles and every dispatch's reachable command domain:

- The ten-entry driver-selector array at `0x8006f600` points to the generic table at `0x8006f720` in nine slots,
  and the alternate driver table at `0x8006f7d0` in slot 1.
- Both driver tables have 19 callback roles: initialization, exit, entry hooks, track off/mute, patch and controller
  changes, and note on/off. The alternate table's interchangeable 19-slot interface is independent boundary evidence.
- The common-engine region at `0x8006f76c` has 17 callbacks for commands 19 through 35: status, gates, iterations,
  tempo, sequence and track control. Entry 10 handles the invalid-command fallback.
- Every driver command access is within 0 through 18. No observed path through the generic table indexes 19 through
  35. Engine accesses use `command - 19`, bounded to 0 through 16, or fixed entry 10. None backs into the driver region.

This supports a faithful reconstruction with two logical native objects: a 19-entry generic driver table and a
17-entry common engine table. The exact source references the existing engine address with bounded
`engine[command - 19]` and `engine[10]`. It introduces no storage, address directive, const assumption or ownership
of the following zero word. It does **not** establish original C/linker object identities.

### Complete dispatch-domain audit

All 46 relevant indirect calls in 32 native functions are listed below: 38 sites can select the generic driver
table, two are fixed to the alternate table, and six use the common engine. Function labels identify addresses;
they are not object-boundary evidence.

| Function address | jalr address | Resolved table | Command/element domain |
| --- | --- | --- | --- |
| `func_8004BE34` | `0x8004be6c` | `CmdFuncArr[0]=F720` | 1 |
| `func_8004BE34` | `0x8004be88` | `CmdFuncArr[1]=F7D0` | 1 |
| `func_8004C17C` | `0x8004c714` | `CmdFuncArr[0]=F720` | 0 |
| `func_8004C17C` | `0x8004c734` | `CmdFuncArr[1]=F7D0` | 0 |
| `func_8004D0B8` | `0x8004d218` | `CmdFuncArr[patchtype]` | 5 |
| `func_8004D444` | `0x8004d590` | `CmdFuncArr[patchtype]` | 5 |
| `func_8004D93C` | `0x8004da84` | `CmdFuncArr[patchtype]` | 12 |
| `func_8004DB88` | `0x8004dccc` | `CmdFuncArr[patchtype]` | 12 |
| `func_8004DF38` | `0x8004e084` | `CmdFuncArr[patchtype]` | 6 |
| `func_8004E44C` | `0x8004e590` | `CmdFuncArr[patchtype]` | 6 |
| `func_8004E93C` | `0x8004e9bc` | `CmdFuncArr[patchtype]` | 12 |
| `func_8004E93C` | `0x8004ea24` | `CmdFuncArr[patchtype]` | 13 |
| `func_8004E93C` | `0x8004eab0` | `CmdFuncArr[patchtype]` | 9 |
| `func_8004F064` | `0x8004f1c4` | `CmdFuncArr[patchtype]` | 5 |
| `func_8004F788` | `0x8004f858` | `CmdFuncArr[patchtype]` | 5 |
| `func_8004FC84` | `0x8004fd48` | `CmdFuncArr[patchtype]` | 5 |
| `func_8004FEF0` | `0x8004ffc0` | `CmdFuncArr[patchtype]` | 6 |
| `func_80050030` | `0x80050120` | `CmdFuncArr[patchtype]` | 7..16; 17/18 handled separately |
| `func_80050030` | `0x80050170` | `F76C` | command - 19; commands 19..33 or 35; command 34 exits |
| `func_80050030` | `0x800501cc` | `F76C` | 10 fallback |
| `func_80050264` | `0x80050358` | `CmdFuncArr[patchtype]` | 7..16; 17/18 handled separately |
| `func_80050264` | `0x800503a8` | `F76C` | command - 19; commands 19..33 or 35; command 34 exits |
| `func_80050264` | `0x80050404` | `F76C` | 10 fallback |
| `func_80050498` | `0x8005057c` | `CmdFuncArr[patchtype]` | 6 |
| `func_800505F8` | `0x800506dc` | `CmdFuncArr[patchtype]` | 6 |
| `func_80050820` | `0x8005086c` | `CmdFuncArr[patchtype]` | 7 |
| `func_80050884` | `0x800508d0` | `CmdFuncArr[patchtype]` | 9 |
| `func_800508E8` | `0x80050928` | `CmdFuncArr[patchtype]` | 12 |
| `func_80050940` | `0x80050980` | `CmdFuncArr[patchtype]` | 13 |
| `func_800509DC` | `0x80050b60` | `CmdFuncArr[patchtype]` | 6 |
| `func_80050EA8` | `0x80050f4c` | `CmdFuncArr[patchtype]` | 17 |
| `func_80050F7C` | `0x80050fbc` | `CmdFuncArr[patchtype]` | 18 |
| `func_80051030` | `0x80051070` | `CmdFuncArr[patchtype]` | 10 |
| `func_800510B4` | `0x800510f4` | `CmdFuncArr[patchtype]` | 11 |
| `func_80051190` | `0x800511d0` | `CmdFuncArr[patchtype]` | 14 |
| `func_80051214` | `0x80051254` | `CmdFuncArr[patchtype]` | 15 |
| `func_80051298` | `0x800512d8` | `CmdFuncArr[patchtype]` | 16 |
| `func_80053588` | `0x8005367c` | `CmdFuncArr[patchtype]` | 5 |
| `func_80053588` | `0x80053794` | `CmdFuncArr[patchtype]` | 5 |
| `func_800539CC` | `0x80053a50` | `CmdFuncArr[patchtype]` | 5 |
| `func_800539CC` | `0x80053abc` | `CmdFuncArr[patchtype]` | 5 |
| `func_80053AEC` | `0x80053bf8` | `CmdFuncArr[patchtype]` | 5 timeout/stop |
| `func_80053AEC` | `0x80053c90` | `CmdFuncArr[patchtype]` | 7..18; unsigned byte guarded 7 <= command < 19 |
| `func_80053AEC` | `0x80053d14` | `F76C` | command - 19; guarded 19 <= command < 36 |
| `func_80053AEC` | `0x80053d98` | `F76C` | 10 fallback |
| `func_80053AEC` | `0x80053e60` | `CmdFuncArr[patchtype]` | 2 end-of-tick |

Only `80050030`, `80050264` and `80053aec` materialize the engine base, with address additions at `80050088`,
`800502cc`, `80053b58`. Their indexed loads subtract 76 bytes from `base + command * 4`. Guards bound the command
before each access; the seeks additionally handle command 34 as an exit before engine dispatch.

A scan of the entire mapped executable range and a separate function-target scan found the same 42 relevant
low-immediate reference sites. Each scanned function's bytes were checked against its ROM slice. No relevant store
or table-base escape was found in those dispatch sequences. An every-byte literal-pointer search of the complete
ROM found exactly nine generic-table pointers and one alternate-table pointer, all in the selector array, and no
literal engine-base pointer elsewhere. Generated data labels and symbol sizes were excluded as boundary proof.

Unresolved paths remain explicit. The driver-selector byte at record offset `0x10` is unchecked at many call sites
and can syntactically be 0..255, although observed creation/editor paths store 1. The native stores are at
`8004c7b8`, `800516ac`, `80051704`, `80051750`; the editor sets its value to 1 at `8005164c`. Invalid selectors
can read beyond the selector array; this audit assigns them no semantics. They do not bypass second-level command
guards. Arbitrary computed aliases and general writes elsewhere were not excluded by a whole-program memory-safety
proof. The zero after the 17 engine callbacks could be alignment, a terminator or another object; it was not assigned
to either array.

## Header evidence and type limits

The record's leading four bytes really contain flags, a reference index, a sequence owner and a sound class. The
existing reconstructed record already had byte and unsigned-word views of those real bytes, with no added padding.
The successful additional view names all eight flag bits and gives the three following bytes unsigned eight-bit
fields, totaling 32 bits. The skip predicate reads the named bit; the clear still updates the flags byte. On the
pinned big-endian compiler, skip is word bit 25, exactly first-byte bit 1. Record size remains 80 bytes, the next
halfword remains at offset 4, and the other fields retain their native offsets.

The word-mask and named-bit predicates have equal boolean semantics but different compiler input expressions. The
pre-assembler listing shows the named read as `lw; sll; srl` before the assembler reduces its branch to `bltz`; its
temporary register sequence then agrees with the target. Listing/allocation runs were accepted only after function
fingerprints and allocated output agreed with the normal compiler. This is a measured source-form effect; an
explanation involving ugen's internal temporary-register counter remains a hypothesis. The public source declares
byte members, so original header-type provenance is unknown. Shared record declarations still need consistent
whole-program review. A blind word-mask-to-fabricated-bitfield substitution is unsafe.

A narrower alternative failed: making the four whole bytes contiguous `unsigned int : 8` bitfields left a genuine
60-byte `trackstart` function byte-identical to its original byte-field version. The flags predicate/update remained
`lbu`/`sb`, with no desired word-field extraction. Compile-time checks passed for size 80, alignment 4 and all 28
ordinary member offsets. No member address-of, `sizeof` or `offsetof` dependency was found in the reviewed WESS
sources. The other three byte-field positions were not separately exercised after this first control proved
ineffective; no full ABI proof or wider scan was claimed for it.

## Strict byte and data receipts

The exact candidate was independently recompiled and linked, resolving externs from read-only project metadata and
reading actual owned-ROM data. All 564 linked instruction bytes equal the target; `exact` and `instructions_exact`
are true. There are no linker problems, data mismatches or missing data reads. There are no candidate-owned
allocated data sections; the 24-byte MIPS `.reginfo` section is ABI metadata. No relocated-field mask, weak identity
hit or numerical score alone was accepted as proof.

| Receipt | SHA-256 |
| --- | --- |
| Frozen source; saved best and matched source independently confirmed | `4b1d2a51688fbd890624f2363807ef03e8b457a435d3980c442a9e586170f490` |
| Shared context | `0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43` |
| Independently compiled object | `9da728c81d98ce35b4b2437e87e36d0cd1c51837ec8a71d6b6f1ba30ed445436` |
| Target and fully linked 564 bytes, equal | `f6e219653ea8c4554cfc01a97826dbb917c893c5eb3ebcba3ca29f9ecdf76488` |

The generic driver, selector, command-length and engine data regions were read and hashed separately. External
arrays remain mutable; no replacement data were supplied. Private candidate C, objects, ROM bytes, complete diff
rows and receipts remain outside the repository. This entry publishes no game C or binary data.

## Whole-source scan and failed controls

Before narrowing the match, 16 complete genuine WESS C units plus the unchanged remainder of `wessarc.c` compiled
under the same profile. Every downloaded C/H file was verified against the pinned public commit's git blob hash,
with SHA-256 receipts. Only source C and required headers were fetched. The already installed pinned libultra
headers were used; no libultra C, media, assets or audio files were compiled or downloaded.

| Public source unit | Bounded functions | Same-size eligible-target pairs |
| --- | ---: | ---: |
| `funqueue.c` | 5 | 2 |
| `n64cmd.c` | 35 | 7 |
| `seqload.c` | 12 | 6 |
| `seqloadl.c` | 3 | 2 |
| `seqloadr.c` | 3 | 1 |
| `wessapi.c` | 33 | 20 |
| `wessapic.c` | 2 | 1 |
| `wessapim.c` | 10 | 1 |
| `wessapip.c` | 14 | 8 |
| `wessapit.c` | 17 | 8 |
| `wessarc.c` remainder | 31 | 4 |
| `wessedit.c` | 5 | 2 |
| `wessfade.c` | 3 | 0 |
| `wessseq.c` | 40 | 23 |
| `wessshell.c` | 2 | 1 |
| `wesstrak.c` | 22 | 13 |
| `wesstwek.c` | 2 | 0 |
| Total | **239** | **99** |

The final read-only comparison used 149 eligible open targets and found **zero raw, strict relocation-structure or
weak identity hits**. It required bounded MIPS32 big-endian ELF functions, equal sizes, every nonrelocation word and
all unmasked instruction bits equal, only known relocation kinds, and at least half the words nonrelocated. Any weak
masked hit would only have been an identity lead requiring full linking and data verification. Original
`wessarc.c` fails IDO parsing on GCC extended inline assembly in `CalcPartsPerInt`; only that whole definition was
omitted from the remainder, with no replacement stub. A previous 27-function `wesshand.c` scan also found no open
hit and was not recompiled. Its existing object recognized known matched functions as a comparison sanity control.
Zero whole-source hits did not disprove WESS identity or remove the need to reconstruct native types.

Other failed controls, retained to avoid repetition:

- IDO 5.3 and 7.1 tied on the earlier word-view candidates. Adding `-g3` to the full 7.1 profile worsened scores to
  1640 for this function and 1451 for its sibling. This is not a general scheduling-flag cure.
- Bounded interior-pointer expressions, a whole-array/split-member union and a plain 19+17 member structure all
  folded back to the unified table base. IDO's `Uixa` input handling folds constant subscript displacement into the
  base offset, explaining why an interior-slice spelling did not establish a logical object.
- A named local engine pointer, initialized either before or after the initial VLQ call, scored 1230 in both cases.
  It lost the hoisted complete base and shifted saved-register roles; moving that lifetime across the call did not help.
- The sibling already retains the public `status` role as `ended`, including both exit assignments and the final
  state branch. Restoring a supposedly missing status or adding the unrelated public set-position `val` has no basis.
- Two single sibling controls materialized genuine used base pairs: driver-selector plus engine, then the corrected
  pair of actually retained command-length plus engine bases. Contents stayed mutable and every corresponding access
  used its pointer, with unchanged bounds. Both reproduced frame `0x60`, delta `0x54` and output home `0x68` but
  scored 1246: engine-base hoisting was lost, two instructions were added and registers shifted. Their full rendered
  instruction diffs agree. Native code retains engine and command-length bases; it rebuilds the driver-selector base
  in the driver arm. Neither failed cohort proves the target's source-home allocation. The score-8 candidate was
  preserved; no padding or declaration-count grid was tried.

## Reuse and evidence level

The score changes are controlled local comparisons on one function and its sibling. Exact byte/data verification
and independent saved-state verification establish this one match. The original C/linker declarations and the
internal cause of the temporary sequence remain unknown; neither is promoted into a compiler-wide rule.

Audit callback roles and every reachable index domain before deciding that neighboring regions must share an array.
For a native word load and bit test, a genuine full-header view can change IDO's temporary sequence while preserving
semantics; prove storage bounds, byte-update behavior, endian layout and shared uses first. Neither change is safe as
an unconditional text substitution. Project-aware boundary evidence belongs in shared app analysis; a pure record
rewrite still needs the repair library's context-safety checks.
