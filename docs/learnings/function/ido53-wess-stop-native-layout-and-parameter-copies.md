---
title: IDO 5.3 WESS stop: native records and genuine parameter copies
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

One 128-instruction WESS immediate-stop routine matched with the exact profile above.
The published counterpart is `queue_wess_seq_stop` in
[DOOM64-RE's pinned wessapi.c](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/wessapi.c#L1096).
The local standalone judge returned score 0; an independent repeat agreed, and the
app's ordinary compiler-trial save recorded matched status and best score 0.

The native reconstruction used a 24-byte sequence record, a signed sequence number,
an active flag and stop flag in its first byte, and an 80-byte track record with its
driver selector at byte 16. A compiler-specific word-bitfield view recovered the
target's flag tests; this does not establish the original header's spelling.
The callback uses driver command slot 5, the published track-off command. An
independent native dispatch audit supports a 19-command driver view, distinct from
the engine command domain; it does not prove original linker object boundaries.

The initial native rewrite scored 162: instruction order and registers agreed,
with twelve stack-offset differences and one callee-symbol difference. Its frame
was 16 bytes smaller. Restoring the counterpart's declaration and statement order
and three genuine parameter-copy locals, for the sequence number, release option
and release time, while correcting the initial callee, produced score 0. The copies
all feed real uses. They are evidence-backed source roles, not synthetic padding.
The saved release value kept the same stack slot while the active-count byte moved
with the larger frame.

The callee correction is a separate semantic change within that measured bundle:
the sequence validator takes and returns an integer (`int(int)`). Its argument can
already occupy the argument register without an extra setup instruction. A distinct
no-argument readiness predicate is not interchangeable. The release getter takes
no arguments and returns a word; the setter accepts one word and returns no value.
Both matched callees and the public declarations support these signatures.

Under this pinned profile, the counterpart's plain `char` index reads compiled as
unsigned byte loads, compared against sentinel 255 before multiplication by the
track stride. This is an observation of this compile, not a portable C assumption.
An IDO 7.1 diagnostic scored 596 but used an incorrect no-argument validator
declaration; it is neither a valid source candidate nor isolated compiler evidence.

The 162-to-0 result is a bundled comparison, not a controlled test isolating the
callee, parameter copies, or declaration order. No intermediate IDO 5.3 score for
either change alone was measured. The final match verifies one complete source and
profile pair; it does not establish a general rule that copied parameters enlarge
every IDO frame. Recover a public counterpart and actual ABI before explaining a
frame mismatch or inventing storage to fill it.
