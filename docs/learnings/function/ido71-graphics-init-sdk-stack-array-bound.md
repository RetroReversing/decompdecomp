---
title: IDO 7.1 graphics initialization with SDK records and a stack array bound
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 279-instruction native graphics initializer creates task pools, message queues, video settings, controller state
and a graphics thread. Its saved source scored 6295. Reconstructing the native protocol with the installed SDK's
types and API declarations eventually produced an exact match under the profile above. Independent normal judging,
an exact compiler trial, ordinary submission and a saved-state readback confirmed score 0 for all 279 instructions.
No game source, ROM bytes or private addresses are included here.

The task pool contains three 64-byte SDK `OSTask` union records. A separate 3072-byte array provides three
1024-byte DRAM stacks. Read-only object extents and native stores establish these sizes; no array extent was added
to influence the compiler without backing storage. The initializer also uses the complete 80-byte SDK video-mode
record, four-byte controller status records, real floating-point scale arguments and the documented queue, event,
controller and six-argument thread-creation contracts. Other SDK objects can remain opaque when only their
addresses cross API boundaries. The clearing helper has its genuine three-argument, void-returning contract.

The first complete SDK reconstruction scored 4860. It expressed the boot-microcode extent as subtraction between
separate linker-symbol arrays; that candidate did not reproduce the native extent calculation. Explicit integer
address subtraction, together with the native task-pool endpoint and video-selection guard, scored 3045. Subsequent
SDK field access, an address bound and a video-mode switch reached 1965. Those combined edits were not isolated
controls, so their individual contributions are not established.

At 1965, all differences were in the initial task loop's address setup, induction step, store offsets and temporary
registers. The remaining queue, video, controller and thread protocol matched. A top-tested pointer loop using an
unrelated integer-address bound scored 2410 and retained an initial guard absent from the target. Bottom-tested
paired updates, a postincrement on the final store and a genuine boot-size local each remained at 1965. Adding
`-g3` to the 1965 candidate worsened it to 2520.

Using a top-tested pointer loop over the genuine stack array, with its own one-past endpoint, closed the remaining
1965-point gap. The stack pointer advances by 128 `u64` elements and the task pointer advances by one real task.
Relative to the already top-tested 2410 candidate, changing the bound to that same-array endpoint measured 2410
to 0. This is measured code-generation evidence for this source and profile; the optimization mechanism has not
been verified in compiler source, and the original source spelling is unknown.

Two later representation corrections each preserved score 0: declare the actual two-entry framebuffer-pointer
array and access its first element explicitly, then traverse the actual SDK `OSTask` union array through its task
member instead of incrementing a pointer to a member structure across union records. These checks support the
final native contracts; they do not establish a scheduling benefit from either correction. The two framebuffer
pointers and the following separate pointer were independently confirmed by native consumers and object extents.

The result needs no padding, extra automatic storage, volatile accesses, forced registers or uninitialized locals.
It is one verified native reconstruction, not a general repair recipe. In particular, replacing unrelated linker
addresses with an invented array bound would be unsound. Any reusable bound rewrite needs genuine object-size,
containment, stride and exit-behavior evidence. No new safe C-only repair rule was established by this match.
