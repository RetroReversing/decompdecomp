---
title: ProDG for GBA pads before literal pools with zeros
kind: finding
compiler: SN GCC 2.95.2 (ProDG for GBA 1.10)
evidence: controlled
date: 2026-12-24
---

SN Systems' GCC 2.95.2 for GBA (`cc1thm`, "SN BUILD v1.02", `-mthumb-interwork -O2`) writes a bare `.align 2` before a
function and its literal pools, where agbcc writes `.align 2, 0`. SN's assembler (AGBAs 1.0.4.536) fills the skipped
bytes with zeros; GNU `as` fills Thumb code with `nop` (`46C0`).

Measured on a file with a jump table, literal pools and a string: GNU `as` on the compiler's output as it is differs
from AGBAs at both pads that fall inside or after a function (`14e0 c046` against `14e0 0000`). With `, 0` added to
each `.align`, `.text` is byte for byte AGBAs', Thumb and ARM (`tests/test_kits.py`,
`test_prodg_code_is_byte_for_byte_what_sn_s_own_assembler_makes`). `kits/prodggba.py` compiles that way.

So a pad of zeros before a pool does not tell ProDG from agbcc. The code can: on the demo's `entity_spawn` (37
instructions), the C that ProDG's compiler builds exactly scores 1,770 with agbcc at the same flags.

Rejected: AGBAs itself in the pipeline. It marks Thumb functions `STT_ARM_TFUNC` (13), which readers that look for
`STT_FUNC` skip.

Controlled evidence only: a homemade file and the demo game built with ProDG. No retail ProDG game has been tried.
