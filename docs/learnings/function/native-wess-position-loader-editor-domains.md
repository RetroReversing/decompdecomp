---
title: Native WESS position loader and editor preserve bounded domains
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
| `func_80050030` | 141 | 1 | `a8e4bb27407fae6961d2bde6e57a003834afa0e46d4cab4ee081e6ed64ee8387` |
| `func_80055F4C` | 261 | 1 | `267598fa332b6e5ea6904b178b468782095fdc7d6fe29281caf97ff929ea901f` |
| `func_800514F4` | 310 | 1 | `f7601171efd0c535502dd96f5cee8148263a864d21b95108f736d2adb70982ca` |

Profile 1 (IDO 5.3):

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Position traversal uses its actual command protocol

`func_80050030` is `wess_track_gotoposition` in `src/wess/wesshand.c`, not the
related set-position reset routine. The six genuine consumed locals and complete
sound record closure preserve signed delta time, unsigned accumulators, signed
counts, real pointers and skip state. The third parameter stores command-pointer
bits in a signed word under the native 32-bit N64 ABI; it is not portable pointer
serialization. The actual Read_Vlq contract advances a byte cursor and writes a
signed-word delta through its second argument.

The loader initializes the driver selection used here to the actual supported
table. Accessed command/driver domains fit the authentic tables; explicit source
callback casts are preserved rather than used to infer arbitrary signatures.
Initialization, dispatch, skip commands and stream advancement assume a valid,
initialized track and terminating/advanceable command stream. Malformed loops
can still run indefinitely. A previous 8-score reconstruction differed in
signedness, declarations and statement shapes; other retained-base controls
scored 1246. The first complete native cohort matched all 141 rows, without
isolating one edit as the cause.

## Sequence loading has caller-buffer and module preconditions

`func_80055F4C` is `load_sequence_data` in `src/wess/seqload.c`. Its real two-word
signature, eight consumed locals and simple loop accompany actual 16-byte
sequence-data, 12-byte track-data and 20-byte track-header records, plus complete
module/master/track context. File records remain honestly opaque because only
pointer passage is used. Index/open/error/close, seek/read and five-argument
decompression contracts follow real declarations and native consumption; the
fifth hook argument is the actual uncompressed byte count.

Disabled loading returns initialized zero. Enabled loading validates sequence
index and track count, reserves descriptors plus alignment, then loads data.
The raw path requires successful seek and a full-length read; the compressed
path requires a nonnegative hook result. Header/label/data relocation still
requires consistent nonnegative lengths and sufficient caller/module buffer
extents. The function has no per-track end check or caller allocation-size
parameter, so exactness does not prove malformed-input memory safety. Native
address-valued signed words are not a claim of cross-platform pointer handling.
An older reconstruction reached 5, with debug-profile and read-compare controls
230, 65 and 290 on different hashes. The first complete native cohort matched
261 rows; it does not isolate any count, address or local-lifetime change.

## Editor defaults expose a real capacity caveat

`func_800514F4` is `wess_handle_create_edit_space` in `src/wess/wessedit.c`.
The unchanged body retains genuine byte loop/class counters, signed-word index,
record pointers, word label pointer, separate byte cursors and consumed success
state. Native readiness, allocation, disable/enable, rate and delta-reader
contracts replace reconstructed guesses. Word clearing and byte stream writes
use their actual pointer types. An unsigned driver-track word is deliberately
narrowed by the authored byte counter. Earlier reconstruction 2992 and profile
controls 3603, 3372 and 41547 are different source; the first actual-native cohort
matched all 310 rows as a whole.

The dynamic allocator is a zero-return stub in this target, so successful native
use requires a supplied buffer. There is no direct caller in the inspected
roster, which does not establish safety. The authored default edit-class counts
sum to 24, while default per-sequence track-index capacity is 16. With all 24
eligible tracks free, the default configuration can overrun that index array.
The routine does not check that capacity or caller buffer extent; matching
faithfully retains the limitation rather than introducing an out-of-bounds
mechanism for code generation.

Valid editor use must restrict generated slot indices to actual sequence index
capacity, ensure sequence/track tables cover the shared byte-representable scan
limit, and provide aligned labels and per-slot stream storage within allowance.
Per-slot data size must cover four bytes per label plus the two initial stream
bytes; counts must be nonnegative and representable. These are bounded valid
configuration preconditions, not a claim arbitrary or default invocations meet
them. Default track/sequence scan capacities alone do not cure the distinct
24-versus-16 per-sequence limit. No safety fix, initialization trick or invented
storage is part of this exact source.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `func_80050030` | `8b709a66ad8cd9405b77` |
| `func_80055F4C` | `51c2ecc8836bd91b17ff` |
| `func_800514F4` | `6137c23147cf8100dfc1` |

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
