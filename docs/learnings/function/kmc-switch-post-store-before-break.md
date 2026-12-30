---
title: KMC switch post-store must sink past trailing member stores before break
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags:

`func_80242CF8_code_80240000_122360` in `tarzan` (unit `code_80240000_122360`, 153 instructions), compiled with `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`. A 6-arm `switch` (`case 1`, `4`, `5`, `6`, `3`, `default`) assigns constants to `s32 var_v0` and stores `arg0->m50 = var_v0;` immediately after the switch. In `case 1`, `temp_s2->m70 = 0;` sits between `var_v0 = 0x1C;` and `break;`. With `var_v0` live out of the switch, GCC cross-jumps `case 5` into `case 3` (both assign `0x28`), shifts the jump table targets, and swaps `$s1`/`$s2` (saved best score `1730`).

The source change, and the measured result before and after (scores, the judge used):

Measured with `fast_judge.py` and confirmed live via `compile_and_diff` (`f23b0377774f3c699f0e`):
- Saved best (`var_v0` assigned in arms, `arg0->m50 = var_v0;` after `switch`): **1730**.
- Existing `decomp-repair` rule `switch_post_store_into_cases` (replaces `var_v0 = val;` in place, leaving `arg0->m50 = 0x1C;` before `temp_s2->m70 = 0;` in `case 1`): **250** (1 extra `sw $v0, 0x50($s1)` in `case 1` because GCC cannot merge it into the shared tail store).
- Sinking `arg0->m50 = val;` to immediately before `break;` (past `temp_s2->m70 = 0;` in `case 1`) and dropping `var_v0`: **0** (byte-identical).

Extended `rules/switch_post_store_into_cases.json` in `RetroReversing/decomp-repair#8512` to sink past 1–3 trailing member constant stores (`->`, `.`, or `M2C_FIELD`) directly before `break;`, with the original in-place replacement kept as an optional fallback.

Failed experiments that would otherwise be repeated:

- Leaving `arg0->m50 = 0x1C;` before `temp_s2->m70 = 0;` in `case 1` prevents tail-merging `sw $v0, 0x50($s1)` (score 250).

What is controlled evidence and what is one function:

One function (`func_80242CF8_code_80240000_122360`, 1730 → 250 with old rule → 0 with extended rule), corroborated by matched neighbor `func_80242268_code_80240000_122360` (97% similar, already writes `arg0->m50 = K;` immediately before `break;` in every arm).
