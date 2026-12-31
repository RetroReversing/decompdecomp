---
title: Native system ticker requires SDK types and producer protocol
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
| `func_80049040` | 372 | 1 | `26cdd2936fae3b668d288d18b128072e799e6f82a0d711227ecdcce778b0007c` |

Profile 1 (IDO 5.3):

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Complete SDK declarations replace byte views

`func_80049040` is `I_SystemTicker` in `src/i_main.c`, identified by its complete
VI/SP/DP/PreNMI event and task scheduling state machine. The unchanged body and
eight genuinely consumed locals match all 372 rows in the first actual-native
cohort. Historical machine/profile scores 26709, 26559 and 23746 used different
sources; there is no isolated local, frame, qualifier or compiler cause claim.

Pinned SDK definitions supply 24-byte OSMesgQueue with actual count field,
pointer messages, full 64-byte/eight-aligned OSTask union, unsigned yield result,
104-byte OSPfs and six-byte OSContPad. Native pad records have three real
halfwords. Thread pointers remain authentically opaque; no guessed thread
layout or alignment object is introduced. Real block/nonblock and queue-count
macros retain their actual semantics.

SDK receive/send, controller, task-load/start/yield/yielded, framebuffer and
cache signatures come from actual headers. Separate motor start/stop routines
consume one OSPfs pointer, consistent with the older SDK API; a later two-argument
motor macro is not substituted. The native audio worker returns signed-word
task-address bits or zero, and the PreNMI routine is void with no arguments.
Native 32-bit address conventions are not a portable pointer contract.

## Genuine ownership and initialized producer protocol

The retained definitions are objects actually owned and used by this translation
unit: synchronization/controller words, five message queues, pad-data pointer
and two framebuffer pointers, with authentic initial state. Controller-pak and
three rumble arrays are externally owned two-element objects in `src/i_pak.c`;
client count is externally owned. Definitions from unrelated initialization
routines or speculative cross-object stack-end expressions were not copied.

Actual initialization provides VI capacity 16, graphics input/completion
capacities three each in separate halves of six-message storage, and audio
capacity four. Graphics producers enqueue real native 64-byte task records from
a three-task pool; audio produces genuine OSTask addresses when initialized.
All queues/memory are initialized before ticker creation. This establishes the
actual producer/consumer protocol rather than arbitrary byte-record compatibility.

Framebuffer side derives from a task flag, yielding only indices 0/1 on the
paths that consume it. Task pointers initialize to null and become live only
after successful dequeue; a previous task is consumed only after a confirmed
yield. Pending audio assumes the real single consumer: no other consumer drains
it between count check and dequeue. Blocking event receive relies on initialized
SDK queues and registered events. These are valid-runtime protocol constraints,
not arbitrary-event/malformed-queue safety or an unbounded signed-counter proof.

Native mode producers select one or two clients, keeping rumble and OSPfs
accesses within their actual two-element arrays. Pad-data initialization supplies
enough storage for the controller API's four six-byte records; that distinct
capacity does not enlarge the rumble arrays. Neither pointer width nor this
exact match proves universal aliasing, volatile qualification or concurrency
correctness.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `func_80049040` | `9f8724734d55ec9b80dc` |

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
