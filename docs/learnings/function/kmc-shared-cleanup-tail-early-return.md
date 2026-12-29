---
title: KMC 2.7.2 shared cleanup call cross-jumped from early returns
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
status: matched
families: [early_return_shared_cleanup_call]
evidence: verified
date: 2026-12-29
---

## Symptom

A 323-instruction N64 function (`tarzan` `func_802152A4`, `code_80240000_1285A0`) stayed at score **450** with only 3 operand diffs:

```text
 i j func_802152A4+0x4bc               | j func_802152A4+0x4e4
```

An earlier note had misread the relocated target jump labels (`.L802466D0` / `.L802466F8`, `0x28` bytes apart) as an unfixable overlay VRAM jump anomaly. Reading the tail assembly showed `.L802466D0` was the shared cleanup tail already emitted at the end of the enclosing `if` block:

```asm
.L802466D0:
jal        freeActorWithLinkedFlag
addu       $a0, $s3, $zero
j          .L802466F8
nop
```

## Change and measured result

| Edit | Score | Notes |
| --- | --- | --- |
| Saved best (`best.c`) | 450 | 3 bare early `return;` statements jump to epilogue (`+0x4e4`) |
| Add `func_8000AEF8(arg0);` before all 3 bare early `return;` statements | **0** | KMC 2.7.2 cross-jumps all 4 call-and-return tails to `.L802466D0` (`+0x4bc`) |

- Controlled rule check: `decomp-repair` JSON rule `early_return_shared_cleanup_call` (`RetroReversing/decomp-repair#7969`) transforms `best.c` + target assembly directly to score `0`, emits no child when the calls are already present, when assembly is omitted, or on a function without the shared tail.
- Evidence level: single function (`func_802152A4`).
