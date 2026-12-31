---
title: IDO string arena updates match when they consume the recorded reservation
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A private 56-instruction string allocator is saved and independently verified
exact. The decisive controlled **595 -> 0** change makes the arena updates
consume the value just assigned to the real last-reservation global. The
complete typed baseline scored **550**; matching the native final store order
alone scored **595**. No isolated readback-only child from the 550 ordering was
judged, so the two effects must not be credited as independent improvements.
No game C, assembly, ROM bytes or assets are included here.

The public counterpart is `ED_NewString` in
[official Quake pr_edict.c](https://github.com/id-Software/Quake/blob/master/WinQuake/pr_edict.c).
Its complete escape-copy algorithm and two-pointer/two-integer local group were
retained. The native port uses an existing string arena instead of the public
hunk allocation call. Native reset initializes its cursor and remaining-byte
count; the entity-loading caller consumes the recorded reservation to undo
both updates for a rejected entity. These actual references establish the
bookkeeping roles. The matched string-length callee takes a byte pointer and
returns a signed 32-bit count to NUL; the allocator returns the original output
pointer. No stale or additional call argument was introduced.

The copy includes NUL, converts the newline escape, and preserves the native
handling of other escaped characters. The exact change leaves that loop intact.
It records the reservation extent first, then reads that assigned global value
for the cursor advance and remaining-byte decrement. The three native objects
have distinct addresses. No call, indirect access or write to the reservation
object intervenes, so both reads observe the assigned value. No alias, proxy
global, new storage, qualifier or type change is needed. This proof retains the
native valid string/arena domain; it does not extend signed counts to overflowing
lengths or authorize writing beyond the arena.

All six local judgments used the full replacement flags below, with the stated
compiler/profile exception:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

| Source/profile control | Score |
| --- | ---: |
| Retained typed source, IDO 7.1 with `-g3` added | 1030 |
| Same source, normal IDO 7.1; fresh baseline rows | 550 |
| Native final bookkeeping store order | 595 |
| Unchanged baseline, IDO 5.3 | 550 |
| Separate genuinely consumed local reservation extent | 550 |
| Same-order 595 source with assigned global readback | 0 |

The exact source SHA-256 is
`98fbf1c4d448a5300a185244ed17607f6b4605f618fd15b554247ce146ebd4c6`.
The 595 source SHA-256 is
`9db3249185cb06c31e0b7572906fc8db72b4988daa892a5d6031be07beb93b48`.
The exact child recovers the target's reservation-address construction and
register carriers. No compiler-pass diagnosis established a general mechanism.
The coordinator independently reproduced exactness. Fresh owned trial
`2cb63aaddf9bc37d2da0` confirmed it, and one ordinary suggestion saved it.
Read-back and independent verification confirmed matched 0, all 56 rows equal,
both full source hashes, the saved header and the IDO 7.1 MIPS1 profile.
Supported cleanup revoked the connection and removed its private session.

A proposal-only audit of 121 relevant registered repairs and three nearby
legacy families produced no exact child. Existing forwarding families generally
move an earlier local definition into a later global store. This case needs the
store and preceding loop retained, with only subsequent uses changed. Private
queue entry `1798739999-b15a`, filed without compiler preflight, requests that
distinct guarded suffix capability. No new rule or general safety claim is
made. Triage requires genuine complete compiler-predefine context, effective
qualifier/width facts and a suffix proof excluding calls, control-flow changes,
reassignments and possible aliasing writes. It does not authorize a broad
identifier substitution or enabling quarantined macro families.
