---
title: SN GCC 2.8.1: a menu builder's constant-indexed m2c stores are one running counter, stepped in the for header
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 169-instruction N64 function that fills a table of 0x10-byte menu entries and their 32-byte text buffers, then hands
the count to a layout call. The function's recorded profile was KMC GCC 2.7.2 `-O1 -g` (m2c draft, 9040); it is SN GCC
2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64` (`-mfp32` judges alike).

The source change, and the measured result before and after (scores, the judge used):
m2c writes every entry index as a constant, `(1 * 0x10) + &table`, `(3 << 5) + &text`, with `var_s3 = 4`. In the
source they are one running counter: `n = 0; ... table[n++].text = ...; strcpy(text[n], ...)`, typed records for the
entries. The first typed rewrite scored 18585 under the recorded profile and 10 under the SN profile. The last two
rows were the order of the loop's two steps: `n++;` at the end of the body with `i++` in the header gave `n` before `i`;
`for (i = 0; i < 6; i++, n++)` is exact. The app's judge and `fast_judge.py` agree (0).

Failed experiments that would otherwise be repeated:
`getSlotAddress(.., i++)` with an empty `for` step scored 80; `table[n++].text = text[n];` at the end of the body
left the same 10. The library's `for_tail_step_to_header` makes the exact child from the 10 source (run with
`prove_chain.py`); from m2c's draft its families reach 8330 within 400 judged variants, none rebuilding the counter.

What is controlled evidence and what is one function: one function.
