---
title: KMC zero-arg indirect call loaded into $a0 with bogus m2c self-argument
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

## Symptom
In N64 overlay functions compiled with `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` (project `tarzan`), an indirect zero-argument function-pointer call whose address is loaded into `$a0` (`lw $a0, %lo(sym)($a0); ...; jalr $a0`) is drafted by m2c with the callee passed as its own sole argument:

- `M2C_FIELD(&func_80238520_code_80232010, M2C_UNK (**)(M2C_UNK), 0x24)(M2C_FIELD(&func_80238520_code_80232010, M2C_UNK (**)(M2C_UNK), 0x24));` (`func_80232904_code_80232018_BF808`)
- `D_8023CA00(D_8023CA00);` (`func_80232AC4_code_80232018_B42F8`)
- `D_8023C988(D_8023C988);` (`func_802335A0_code_80232018_B42F8`)
- `func_8023851C_code_80232018_B42F8(func_8023851C_code_80232018_B42F8);` (`func_80232608_code_80232018_BF808`)
- `D_8023C860(D_8023C860);` (`func_802337FC_code_80232018_B42F8`)

Because the draft passes the callee in `$a0`, the compiler emits an extra `move $a0, $v1` and shifts the function-pointer load and previous stores (`335`: 7 regalloc, 1 extra, 1 different).

## Fix and measured results
Drop the bogus self-argument and type the call as taking `void`:

- Clean C: `extern void (*D_80238544)(void); ... D_80238544();` (matches neighbour `func_8023296C_code_80232018_BF808`).
- Minimal rule rewrites (extended `rules/m2c_vcall_own_address_argument_dropped.json` in `RetroReversing/decomp-repair#7952`, guarded by `lw $a0, %lo(...); ... jalr $a0`):
  - `M2C_FIELD(&sym, ret (**)(...), off)(M2C_FIELD(&sym, ..., off));` → `M2C_FIELD(&sym, ret (**)(void), off)();`
  - `fn(fn);` → `((void (*)(void)) fn)();`

Measured with `fast_judge.py` (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`):
- `func_80232904_code_80232018_BF808`: **335 → 0** (confirmed byte-identical in the app via `setup.py try`)
- `func_80232AC4_code_80232018_B42F8`: **335 → 0** (rule child)
- `func_802335A0_code_80232018_B42F8`: **335 → 0** (rule child)
- `func_80232608_code_80232018_BF808`: **335 → 0** (rule child)
- `func_802337FC_code_80232018_B42F8`: **335 → 0** (rule child)

## Failed experiments
- `prove_chain.py --families all` on `func_80232904_code_80232018_BF808` before the rule extension only reached 175 via `run_weight_scope` (no existing family or rule handled the zero-arg `$a0` self-call form; `m2c_vcall_own_address_argument_dropped` only handled `$a1` with extra arguments).

## Scope of evidence
Controlled across five functions: the single-line removal of the self-argument (with no other change) takes each from 335 to 0. Both new sites also emit 0 children on clean code and on assembly without `lw $a0; ... jalr $a0`.
