---
title: Ten faithful native layout frontiers remain nonexact
kind: experiment
compiler: IDO 5.3 and IDO 7.1 -O2 -mips1 (complete per-function profiles below)
evidence: observation
date: 2026-12-31
---

These ten ordinary IDO 5.3 diagnostics remain **nonexact**. They are faithful
source/type/API frontiers, not saved matches or a completed decompilation. The
community reference is [jnmartin84/quake-64 commit
6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a),
whose owned-target correspondence was independently checked. That community
reconstruction does not establish the original author's native C declarations.
All scores below concern complete specified source/context/profile cohorts;
they do not isolate a compiler mechanism or any single declaration's effect.
No game C, instruction listing, ROM bytes, save payload or conversion algorithm
is included here.

## Frozen diagnostic inputs

| Function / counterpart | Nonzero score | Profile | Source SHA-256 |
| --- | --- | --- | --- |
| `func_800239CC` / ZombieFireGrenade | 10 | 1 | `f537f45f924a5ec1b969ac8da1818b935182e88a02c57cee99d4ece28f21eff3` |
| `bspFindLump` / W_GetLumpinfo | 11 | 1 | `a27c90f952837d0b6ec0d40d680461cdc9e6408bbe457910eaebc75fdba21eec` |
| `func_8003D4C0` / CL_RelinkEntities | 20 | 2 | `e0696c68bb978224fbc47b939b9df8706110ae5f950410da7f0a944601bed4a5` |
| `func_80028D9C` / SCR_CheckDrawCenterString | 2 | 2 | `14e9cc6d48180c2a33748ef38e7faa79da68975e9c21fd0b6c7f7d846bc7e19e` |
| `func_80044260` / SV_PushMove | 37 | 3 | `063ad2f9ce384f336992d9a6a78fa9437f6396851b8c5870486f26f1a8b88033` |
| `func_8004713C` / SV_WriteClientdataToMessage | 5 | 3 | `6989c38bc0ca88f83f0902ea9d7066c9fe737f9ea8eb1a6fbd6b03aafa842827` |
| `gameMainLoop` / Host_Main | 100 | 2 | `ba6e1d5f3e7b5d5ec8df79b7bc6a802272311553ce9f49cc691285d0fcc41328` |
| `func_8003B420` / Host_Frame | 2405 | 2 | `ba6e1d5f3e7b5d5ec8df79b7bc6a802272311553ce9f49cc691285d0fcc41328` |
| `func_8003A60C` / M_PasswordTicker | 2 | 2 | `66b3808ce9f9f9e213f08b1f114a682f751e45253df4b5d7968c93565f0bd29c` |
| `func_80039A10` / M_EncodePassword | 19 | 2 | `9105594648377d0e1d0eee94b257fc899a4272fea6313f6f14b7d21c1318ef35` |

Profile 1 (IDO 5.3):

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

Profile 2 (IDO 5.3):

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

Profile 3 (IDO 5.3):

`-O2 -g0 -mips1 -32 -Wab,-r4300_mul -non_shared -G 0 -Xcpluscomm -fullwarn -nostdinc -woff 624,649,838,712,516,513,596,564,594,709,807,835 -D_LANGUAGE_C -D_FINALROM -DNDEBUG -DF3DEX_GBI`

Host_Main and Host_Frame share one genuine two-function translation unit and
therefore one source hash; they are separate selected-function diagnostics.
The historical private filename's preparation label does not mean these
measurements were skipped. The recorded objects and selected diffs identify
what was actually compiled.

## Strict unused-declaration boundary

For these native-community cohorts, unused reconstruction declarations were
omitted and were **never compiled**. In particular, no unused vectors, arrays,
scalars or invented alignment objects were restored to force a frame. There
is no measured with-versus-without-unused-storage comparison for these inputs.
A frame-size gap that resembles omitted storage is an observation, not a causal
experiment, proof of original author spelling, or permission to add it.

Earlier separately authorized public-QuakeC declaration work on ZombieFireGrenade
is historical evidence on a different hash and profile. It is not one of these
ten strict native-community inputs and does not authorize importing unused
community reconstruction locals. No general padding, volatile, declaration-grid,
fake-argument or unused-storage repair follows from the current scores.

## Stack-only frontiers and consumed contracts

- ZombieFireGrenade retains real entity/globals layouts, used origin/missile/
  velocity roles and audited helper contracts. All nonstack rows agree; ten
  stack operands remain. Native and candidate frames are 0x48 and 0x40. The
  normalizer is void with two real vector pointers, not the distinct one-pointer
  length-returning routine. Unused community declarations were not tested.
- W_GetLumpinfo uses the genuine 32-byte directory record and the 16-byte name
  union with two 64-bit comparisons. Actual on-disk format members are distinct
  from invented padding. Every nonstack row agrees; eleven stack rows remain,
  with frame 0x38 versus 0x28. The unused community buffer was not compiled.
- CL_RelinkEntities retains full native context and audited server/global base,
  real fields and helper arguments. All 456 operation/register/order rows agree;
  twenty stack positions differ, including frame 0xE8 versus 0xD0. No unreferenced
  five-word array was imported or measured.
- SCR_CheckDrawCenterString retains genuine consumed text/timer/notification
  roles and actual helper returns. Only two frame-adjustment words differ,
  0xA0 versus 0x48; the other 267 rows agree. The difference equals the size of
  an omitted unreferenced community buffer, which is not a causal test of it.
- SV_PushMove retains actual rollback pointer/vector arrays sized for the native
  384-entity capacity. Valid traversal visits each entity once and bounds rollback
  count below that capacity. The trace-returning helper really returns a 52-byte
  record by value: the compiler supplies its hidden return object, rather than
  a fabricated extra explicit argument or local. All 321 operations/registers/
  order/branches agree; 37 stack positions remain, frame 0x18D8 versus 0x18D0.
- SV_WriteClientdataToMessage is the damage handoff in src/sv_user.c, not a toss-
  physics routine. Its genuine vector/index/entity roles, mixed-precision center
  expression and already-established three-argument damage helper retain native
  behavior. All 70 operations/registers/order/branches agree; five stack rows
  remain, frame 0x40 versus 0x38. Its omitted unused float was never tested.
- M_PasswordTicker retains menu navigation and unchanged validation/success/
  failure behavior, with actual 16-byte entry and ten-byte result buffers and
  audited two-argument decoder contract. All operations and local homes agree;
  only frame adjustments 0x40 versus 0x38 differ. This is functional correctness/
  interoperability evidence, not a format or security change.
- M_EncodePassword preserves the existing body/format and real consumed buffers,
  scalar roles and helpers. All 329 operations/registers/order agree except
  nineteen stack rows, frame 0x70 versus 0x58. Unused community scratch storage
  was omitted. No payload, encoding recipe, validation change or security claim
  is part of this layout observation.

These contracts assume genuine initialized records, valid native resource/menu
bounds and sufficient caller storage, not arbitrary malformed inputs. Pointer
width alone does not prove callback arity or object extent. Complete-cohort
agreement does not independently validate all runtime behavior or portability.

## Genuine translation-unit alignment frontier

Host_Main standalone previously scored 400 with four missing internal no-op
instructions. An authorized genuine two-routine translation unit includes the
actual preceding Host_Frame, with only real consumed roles and safe clock
access. Host_Main then scores 100: it naturally has three internal no-ops where
the target has four, and every other selected operation/operand/register/order
agrees. No filler operation or synthetic predecessor was authored.

The captured ELF text section has alignment 32. The candidate predecessor is
660 bytes versus the native 656; selected starts are correspondingly offset
0x294 versus 0x290. This four-byte difference and three-versus-four no-ops are
consistent with translation-unit layout affecting internal alignment. They do
not prove an observed assembler alignment directive: no intermediate assembly
was retained. The predecessor is genuine source context, not permission to tune
its size, add/delete operations or pad the selected routine.

The community reference's final clock expression indexes beyond one independent scalar
to an adjacent scalar. Adjacency does not make them an array; dereferencing that
index is undefined under ISO C. The strict source instead reads the real named
vsync object. Its safe read changes alias/CSE/register behavior, leaving a
660-byte predecessor. Judging the unchanged safe translation unit with Host_Frame
selected scores 2405, not zero; this is not another stack-only result.

One separately authorized target-implementation integer-address view was also
measured locally. It denotes the actual aligned adjacent unsigned-word object
through verified fixed N64 linker addresses and 32-bit numeric-pointer behavior,
without out-of-object array indexing or new storage. Host_Main still scores 100;
the predecessor remains 660 bytes and three natural no-ops remain. This view is
implementation-dependent, not a portable ISO guarantee or original-source claim.
The separately measured source SHA-256 is
`e9ee41bc03dd0c2857f7f46b9eadb6334dde544352c388eb2228fef03c06940d`,
under profile 2 above. It is outside the ten sidecar inputs. The tied result
does not authorize more address/arithmetic variants or size forcing.

## Finite unchanged-source IDO 7.1 continuation

A later exact-hash history audit found these ten IDO 7.1 pairs had not been
measured: earlier IDO 7.1 tests on different hashes were not substitutes for
these inputs. One authorized local control per selected function changed only
IDO 5.3 to IDO 7.1. The full source SHA-256 values in the first table and every
flag in each associated profile above were retained, including debug flags,
ABI level, warning suppressions and donor defines where present. Source hashes
were checked unchanged, and full local result/diff/profile evidence was kept.

| Function | IDO 5.3 score | IDO 7.1 local score |
| --- | --- | --- |
| `func_800239CC` | 10 | 10 |
| `bspFindLump` | 11 | 11 |
| `func_8003D4C0` | 20 | 20 |
| `func_80028D9C` | 2 | 1012 |
| `func_80044260` | 37 | 850 |
| `func_8004713C` | 5 | 5 |
| `gameMainLoop` | 100 | 100 |
| `func_8003B420` | 2405 | 2405 |
| `func_8003A60C` | 2 | 2 |
| `func_80039A10` | 19 | 9027 |

Seven scores tie and three regress; none is zero. Host_Main and safe Host_Frame
also have identical selected code and identical full diffs between these two
compiler versions, not merely equal scores. Their shared genuine translation
unit, safe named clock read and existing alignment/source-domain limits are
unchanged. A tied score on another function alone is not proof of byte-identical
output. The larger center-string, push-move and encoder results are nonzero
regressions, not evidence for an isolated compiler-pass cause.

These are ten finite local profile controls, with no C edits, new storage,
claims, app requests, waiver or additional durable trial IDs. The IDO 5.3
sidecar trial table below remains the durable record; it must not be relabeled
as IDO 7.1 evidence. No suggest/apply, main-state update or saved match follows
from this continuation. The two pending user decisions remain pending. This
matrix does not exhaust compiler versions, flags or possible legitimate source
contexts, and does not authorize an expanded grid, unused declarations or
padding tests. The existing source-quality, provenance and repair limits still
apply.

## Durable status and repair limits

| Function | Durable diagnostic trial | Nonzero score |
| --- | --- | --- |
| `func_800239CC` | `6ca80778e6c74dfb563e` | 10 |
| `bspFindLump` | `018fc5d59801f3fe7212` | 11 |
| `func_8003D4C0` | `b3f114aa5fd89ee2f36f` | 20 |
| `func_80028D9C` | `296cd8d715ceaae5ac80` | 2 |
| `func_80044260` | `cff2db4b5aff3ba3d62d` | 37 |
| `func_8004713C` | `83a7f80a7958498a66d9` | 5 |
| `gameMainLoop` | `e0617b842e220b4dc0b2` | 100 |
| `func_8003B420` | `a3078b6282df2d635996` | 2405 |
| `func_8003A60C` | `75fd78e6e7b142cc44c6` | 2 |
| `func_80039A10` | `66509b468d1bde4bf3aa` | 19 |

All ten compiler_experiments records were persisted as diagnostic sidecar
trials only. An independent read-only database audit reread each actual source
payload and checked its bytes/SHA-256, shared header
`0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43`,
complete compiler/flags and nonzero score against the frozen inputs above.
Before/after main snapshots are identical: status remains open, saved best scores
and best/matched source digests are unchanged, as are project/function profiles
and compiler ranges. No suggest/apply operation ran and no matched state was
created. Claims were released; one supported stop revoked the owned credentials
and removed the owned holder. Independent read-only checks confirmed no own
claims and an absent holder. This bounded durable-record audit does not convert
any partial into a zero, an applied profile or a saved match.
The two user decisions about source quality and ownership remain pending. No
quality waiver or ownership exception is assumed. Protected shadow results are
separate and are not included as inputs, scores or recorded matches.

Existing authentic type/API/context recovery can reach these frontiers, but no
generated repair-child success is claimed. The remaining gap is independent
evidence for genuinely consumed source/ABI/context that closes the residual;
it is not a license for synthetic frame storage or weakening equality rules.
This record prevents repeating the same complete cohorts or misreporting their
nonzero scores as causal padding experiments or completed matches.
