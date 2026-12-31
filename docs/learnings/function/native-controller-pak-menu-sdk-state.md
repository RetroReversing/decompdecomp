---
title: Native controller pak menus use SDK state and real buffers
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
| `func_800362D4` | 208 | 1 | `ffe5b062933c6b28b835975e318690850731a97b326c7a3a85bef6b2cccbf44c` |
| `func_800349A4` | 152 | 1 | `ef45085b6cad7fc7a237ff1b5f7e31b065b0729abe03bcb797710a21534ee271` |
| `func_80034C04` | 180 | 1 | `5dffa7207b2e55475d578a2404e0fc84c98c3bac7d8c7e1f6bfed64bc03b4610` |

Profile 1 (IDO 5.3):

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Controller pak flow preserves retry structure and callbacks

`func_800362D4` is `M_ControllerPak` in `src/m_main.c`. The complete native body
uses one genuine return-status local and structured retry/other-label paths.
Actual menu table extents, check/read/create integer-return contracts, void
repair and typed MiniLoop callbacks replace reconstructed graph and ABI guesses.
MiniLoop's genuine start, stop, ticker and drawer contracts are retained; no
extra temporary, store, qualifier or callback parameter was manufactured.
Earlier reconstructions reached 722 and 624; a status-switch control scored
3869. The first full native cohort matched all 208 rows. This is complete
body/context evidence, not an isolated control-flow rewrite experiment.

## Screen ticker relies on real SDK state and menu protocol

`func_800349A4` is `M_ScreenTicker` in the same file. Its four consumed locals
preserve repeat handling, 16-file navigation, eight visible rows, edge-triggered
exit/delete, size guard, nested two-item confirmation, deletion and restoration.
Actual owning globals and two-entry delete-menu definition are retained. External
file state is owned as a 16-entry OSPfsState array by `src/i_pak.c`.

The authentic SDK OSPfsState has a 32-byte extent with word file size/game code,
halfword company code and real extension/name arrays; actual alignment completes
that record. Catalog spacing alone was not used to invent a short byte object
or tail. Direct helper/callback contracts follow actual declarations and native
consumption, including integer file delete and controller-pak entry, void save/
restore and genuine MiniLoop callback roles.

Entry initializes cursor and window position; navigation clamps cursor to
0 through 15 and keeps the window valid. The selected index and pointer are
initialized before use and saved in real locals across confirmation callbacks.
The fixed file-state array retains its identity; successful deletion clears
only that selected size. Earlier machine/profile frontiers 3748, 3603 and 1269
were other sources. The first full native cohort matched 152 rows, without a
new uninitialized path or manufactured stack home. Arbitrary corrupted menu
state and malformed external data remain outside the bounded proof.

## Pak drawer's genuine 32-byte buffer is fully consumed

`func_80034C04` is `M_ControllerPakDrawer`. The real 32-byte character buffer,
row/index/y roles, byte cursor and consumed size local retain actual declaration
and use. The draft had mistaken the buffer for a scalar. The same complete SDK
record and actual 256-byte character-translation table accompany the external
16-file array; real global definitions remain genuinely owned.

For valid entry/ticker state, window start is 0 through 8 and eight drawer rows
stay within the 16 files. The name loop reads at most 16 characters; optional
extension and terminator fit at most 19 bytes in the real buffer. Native byte
loads bound character-table indices to 0 through 255. Shifted file size needs
at most eight decimal digits plus terminator; the free-space label with any
signed-word value also fits the buffer. Actual text/copy/variadic formatting
contracts and initialized buffer consumers support these bounds, rather than
an arbitrary stack-shaping array.

The free-space variable's authored declaration in this translation unit is
plain signed word while its owner uses volatile; no new qualifier was inserted
and no universal concurrency claim follows. Character drawing is used for its
drawing side effects, with no meaningful returned value claimed. The earlier
7.1/5.3 profile notes scored 3528/3283 on another body/context; the first complete
native cohort matched 180 rows. Neither exactness nor these valid-window checks
prove arbitrary damaged-Pak or malformed-state safety.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `func_800362D4` | `28eafbd416118ea8476a` |
| `func_800349A4` | `087f8fd9b545037c25c6` |
| `func_80034C04` | `bb35e285370423f4f2b5` |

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
