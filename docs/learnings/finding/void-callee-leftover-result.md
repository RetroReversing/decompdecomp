---
title: A callee matched as void can still be read for its result when it ends in a call
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A matched callee written `void` ends in a plain call statement, `read(ADDR);`, and its caller keeps `$v0` after the
`jal` (`sw $v0` / `addu $v0,$s0` on the way out). The callee's bytes are the same with `return read(ADDR);` under a
non-void result type when the call is last, so its match does not prove `void`; the callers do.

Source: a 21-instruction wrapper (disable interrupts, set a flag word, send a command, restore, return the command's
result) declared the callee `s32` locally and kept the result in a local. Exact on the first compile of that plain C
(score 0, the app's judge). `signatures.py` flags `void-result-read` for the call.

Failed experiments: resubmitting the corrected callee with `replace_matched` was refused by the running app, whose
`compile_and_diff` does not take that argument.

Controlled: the callee retyped to `s32` with `return` on its last call also scores 0 in the isolated judge (its own
profile, gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2). That is one callee; the app's saved source was not replaced.
