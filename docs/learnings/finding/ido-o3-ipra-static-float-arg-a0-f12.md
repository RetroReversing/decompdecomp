---
title: IDO -O3 IPRA passes a static helper's second float parameter in $f12 alongside $a0
kind: finding
compiler: IDO 5.3 / 7.1 -O3 -mips2 -G 0 -non_shared
evidence: verified
date: 2026-12-14
---

The rule, and which pass or input decides it:

Under MIPS O32, a standalone (non-`static`) C function cannot receive both an integer/pointer argument in `$a0` and a floating-point argument in `$f12` (`$fa0`): `(void *arg0, f32 arg1)` passes `arg1` in `$a1` (requiring `mtc1 $a1, $f12`), while `(f32 arg1, void *arg0)` passes `arg0` in `$a1`. However, under IDO 5.3 and IDO 7.1 `-O3` (`uopt`/`ujoin` interprocedural register allocation, IPRA), a `static` helper compiled in the same translation unit as multiple callers (so it is not inlined) has its calling convention specialized so that `(void *arg0, f32 arg1)` receives `arg0` directly in `$a0` and `arg1` directly in `$f12`.

What the function (or case) looked like and the exact compiler and flags:

A 13-instruction N64 `libultra` `audio/cseqp.c` static helper (`static void __setUsptFromTempo(ALCSPlayer *seqp, f32 tempo)`), situated immediately after SDK functions `alSndpNew` and `__CSPPostNextSeqEvent`, and called from two functions in the same TU (`__CSPHandleMetaMsg` and `alCSPNew`) that both place the player pointer in `$a0` and the tempo float directly in `$fa0` (`$f12`):

```asm
lw        $v0, 0x18($a0)
addiu     $t8, $zero, 0x1E8
beql      $v0, $zero, .L802359EC
sw        $t8, 0x24($a0)
lwc1      $ft0, 0x8($v0)
mul.s     $ft1, $fa0, $ft0
trunc.w.s $ft2, $ft1
mfc1      $t7, $ft2
jr        $ra
sw        $t7, 0x24($a0)
sw        $t8, 0x24($a0)
.L802359EC:
jr        $ra
nop
```

The source change, and the measured result before and after (scores, the judge used):

- **Standalone non-`static` `(f32 arg1, void *arg0)` (`ido-7.1 -O2`, isolated `fast_judge.py`)**: score **25** (5 register rows: 4 `$a1` vs `$a0` and 1 `mul.s` operand order).
- **Standalone non-`static` `(void *arg0, f32 arg1)` (`ido-5.3`/`ido-7.1 -O2`, isolated `fast_judge.py`)**: score **105** (extra `mtc1 $a1, $f12` plus `mul.s` operand order).
- **`static` helper with 2 callers in the same TU (`ido-5.3 -O3` and `ido-7.1 -O3`, isolated `fast_judge.py`)**: score **5** (exact `$a0` and `$f12` entry ABI with no `mtc1`, leaving only the `mul.s` operand order). With only 1 caller in the TU, `-O3` inlines the `static` helper completely. Under `ido-5.3 -O2` with the same 2 callers, IDO keeps the standard O32 ABI (`mtc1 $a1, $f12`, score **105**).

Failed experiments that would otherwise be repeated:

- Standard O32 non-`static` prototypes `(void *, f32)` (score **105**) and `(f32, void *)` (score **25**) cannot express simultaneous `$a0` + `$f12` entry registers under any IDO `-O2`/`-O3` standalone compile.
- Adding dummy callers to a standalone candidate is unfaithful scaffolding and should not be used to force a match. Its
  real callers are the answer (next section).

It is exact with its real callers, not only recognisable (another N64 game, 2026-12-26):

- csplayer.c's own copy of the helper, saved at **25** alone under `ido-7.1 -O2` with the parameters swapped. The body as
  published (`seqp->uspt = (s32)((f32)tempo * seqp->target->qnpt);`), `static`, in one source with the file's voice handler,
  MIDI and meta-event handlers, under `ido-5.3 -O3 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`: **0**, applied for
  this function only. The same unit under `ido-7.1 -O2` is 100 (`mtc1 $a1, $f12` is back).
- The matched voice handler's saved C already was that unit: at `-O3` a library function is usually saved with its whole
  file. seq.c's 12-instruction 16-bit reader (30 alone) was 0 the same way, from the saved unit of its matched sibling, the
  32-bit reader. So read the saved C of matched callers *and siblings* first, and judge it as the open function.

Actionable takeaway:

When a small function next to SDK `libultra` routines reads both `$a0` (pointer) and `$f12` (float) on entry without
`mtc1`, and its callers load both directly before the `jal`, it is a `static` SDK helper compiled with IDO `-O3`. Judge it in
one unit with its callers instead of trying O32 prototypes, and send the unit with `suggest(function, compiler, flags,
source, text)`. The profile probe builds such units itself (`app/library_units.py`). Set it aside as SDK only when no unit is exact.

What is controlled evidence and what is one function:

Controlled: compiling the same `static` function + 2 callers under `ido-5.3 -O2` (score 105, `mtc1 $a1, $f12`) vs `ido-5.3 -O3` and `ido-7.1 -O3` (score 5, exact `$a0` + `$f12` entry ABI). One function: `libultra` `audio/cseqp.c` `__setUsptFromTempo`.
The unit match is one more function, `csplayer.c`'s copy, recorded by the app.
