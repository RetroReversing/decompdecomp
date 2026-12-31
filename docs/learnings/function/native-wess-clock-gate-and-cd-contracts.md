---
title: Native WESS clock and gate use authentic state and contracts
kind: function
compiler: IDO 5.3 -O2 -mips1 (complete per-function profiles below)
evidence: verified
date: 2026-12-31
---

The complete community native-reference cohorts use [jnmartin84/quake-64 commit
6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a).
The owned-target correspondence and ordinary local byte-exact results were
independently verified. Community source is not proof of the original author's
C. These are complete body/declaration/macro/API/profile cohorts; a successful
cohort does not isolate one edit or compiler mechanism. No game C, instruction
listing, ROM bytes or audio content is included here.

## Frozen exact cohorts

| Function | Equal instruction rows | Profile | Final source SHA-256 |
| --- | --- | --- | --- |
| `func_8003AF14` | 52 | 1 | `314031730e36525c10ebe5fbe4206f83ed1cbfe462508496761f6a8e3e389490` |
| `func_80051B98` | 33 | 1 | `c6d5112ba7587cefa0a03e71a1abddef0447fb6a11bb4be2877e8c6e9db097e4` |
| `func_80052BC8` | 56 | 1 | `6e29d8fc0d7559de63b36ee6dd6ad0e4026ce33b9ecc63045e504fa4cc4d0ed0` |

Profile 1 (IDO 5.3):

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## CD playback uses actual table traversal

`func_8003AF14` is `CDAudio_Play` in `src/s_sound.c`. Native guards, real count,
one-time warning state and advancing byte cursor retain their consumed roles,
including nested track-table search and threshold. The actual table getter,
byte volume getter, integer track trigger and no-argument stop-all contracts
replace draft guesses. The old 15-score shared-read/goto draft and its profile
controls are different source. The first complete native cohort matched 52 rows.

## Clock type comes from the scheduled source

`func_80051B98` is `WessInterruptHandler` in `src/wess/wessarc.c`. The real clock
is authored as volatile unsigned 32-bit state; signed timer/enable state and
unsigned accumulation retain their declared roles. This is source evidence,
not a newly inserted volatile qualifier to force code generation. Both invoked
helpers are void, no-argument routines. Two incidental address registers in the
draft were not helper arguments, and its duplicate accumulator store was removed
by adopting the complete source. Historical MIPS2 drafts scored 1085 and 780;
notes describe 440 and 40 under other contexts. The complete native cohort
matched 33 rows, without isolating any one change.

The registration/caller audit proves an audio-synth scheduled callback: a player
handler is installed and registered, calls this routine and returns a scheduling
interval. It does not independently prove a hardware IRQ handler. Native master
state stores this clock's address, and voice code consumes it for deadlines and
timestamps. Some source readers use plain unsigned pointers or externs; the audit
does not claim universal volatile qualification, atomicity or concurrency
correctness. Exact bytes do not expand that bounded counter-identity evidence.

## Gate jumps retain sequence and track state

`func_80052BC8` is `Eng_GateJump` in `src/wess/wessseq.c`. The complete needed
sound record closure has 24-byte sequence and 80-byte track records, actual
bitfields/signed counts, byte gate arrays and signed-word label offsets. Its
three genuine static locals and original SND_REC expression are retained; no
new artificial state was added. The nonzero guard, initialization sentinel,
signed little-endian label bounds, command redirection, delta clear and skip
flag express gate behavior. Unlike the iterator counterpart it does not
decrement the gate. There are no callees whose signatures need guessing.

The native N64 address-cast idiom is retained within valid loaded command and
label domains, not claimed portable across pointer widths. Earlier controls
scored 160, 195, 700 and 395 on other sources/schemas; a previous malformed
native-local control failed parsing. The first faithful complete cohort matched
all 56 rows. None of those historical results was a test of this final hash.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `func_8003AF14` | `db81bdd3c1f80e820176` |
| `func_80051B98` | `1bfa41132a5dd0690f15` |
| `func_80052BC8` | `8f5012c3a4b74879bab5` |

Each compiler_experiments trial was applied by trial ID and the ordinary save
recompiled the candidate. Read-only checks verified both best and matched source
SHA-256 values, shared header
`0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43`
and the actual saved function compiler/complete flag override against the exact
profiles above. Independent saved-diff rereads confirmed every instruction row
equal at score 0 for every listed function. The owned claims and batch holder
were released and removed after the terminal saves.

## Repair applicability and limits

Existing type, macro, callee-contract, live-role and source-order families may
cover individual edits. No generated repair child or controlled regression is
claimed here. The remaining gap is authenticating the counterpart and its full
consumed context before proposing a rewrite. Pointer width alone cannot prove
function arity, a matching extent cannot establish ownership, and exact bytes
cannot establish a portable C contract beyond the native input domain. No new
storage, unused role, artificial padding or fake argument was introduced.
