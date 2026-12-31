---
title: IDO sliding-ring decoder byte-exact chain, saved and independently verified
kind: function
compiler: IDO 5.3 / 7.1 -O2 -mips1
evidence: observation
date: 2026-12-31
---

**SAVED BYTE-EXACT / INDEPENDENTLY VERIFIED.** A private 221-instruction
adaptive-Huffman/LZ sliding-ring decoder reached byte-identical output in the
local direct judge, then was saved through a fresh owned trial after earlier
publication requests failed. The coordinator independently verified the saved match.
No game C, assembly, ROM bytes or assets are included here.

The public counterpart is `DecodeD64` in
[DOOM64-RE decodes.c](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/decodes.c).
Its complete eight-integer automatic declaration group was retained. Native callee
return widths, byte cursor globals, table accesses and all branches were checked.
The native entry omits public allocation/initialization/cleanup operations absent
from its assembly; copying those would add behavior. Public source file SHA-256:
`df003ca55391b5eff49632792301d8b6f47e29cf50a9a8204f60f336d69f19cc`.
Algorithm identity is strong evidence; textual identity with the original game
source is unknown. Native initialization proves a window of **21903**, whereas
this public version uses **21902**. Native external storage and separated tables
were proved independently, rather than copying the public aggregate layout.

Every measured step below used IDO 5.3 with exactly:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The local direct judge measured each whole source serially. Hashes identify private
source files, not public fixtures. Score zero means linked bytes agree, not just
that rendered disassembly agrees.

| Score | Source SHA-256 | Only change from preceding row |
| --- | --- | --- |
| 1410 | `89af8f4727e192d047113aa10da4eaa772ab68eb37831e17c51a9339ba824981` | Full public/native typed baseline |
| 865 | `c1698af126f05d131d9fd7e7b6006e9d414ad558a44979819dd3575b1c02d59e` | Bind the complete distance sum to an existing used local, then subtract it |
| 410 | `4b575b17c5945c2d341a451ac5ccb2ab2cde81ce8024f98cec71ba8242bf7a54` | Move the existing store-cursor copy just after the bit-reading call, before distance arithmetic |
| 25 | `8b4577d85e48a83a172455aa2fb86dcd0083fba37fe16c00ccbd125f52de5376` | Remove the redundant byte mask inside the literal output byte cast |
| 0 | `6bc28013a89ec4fb30c91ee247c750d76cbc91f06afec0d4c81296920007acbd` | Express only the history-copy RHS with index-first pointer addition |

IDO 7.1, with identical flags and unchanged source, tied both the 1410 and 410
controls, including their full rendered difference rows. It was not measured on
the other three sources. Historical draft scores are not controlled comparisons
with this chain. An alternative cursor-reuse source was prepared but never judged.

For reproducible profile identifiers, SHA-256 of UTF-8
`compiler-id + "\n" + exact-flags + "\n"` is:

- `ido-5.3`: `f8c8c18d6959e0cd53a32bc51eb9cc66ac16e4ea9f8a4536a59aa071d51681e1`
- `ido-7.1`: `6ea58b99b15920cafc13b48166f4a6ce3170ae5bc3fb33623ad6f264258d0a90`

These are explicit profile-string hashes, not hashes of compiler binaries or app
trial records. Private source hashes and receipts preserve the actual experiments.

The first change kept the existing sum grouping and used a genuinely consumed
local; it added no padding, unused variable or artificial expression. In generic
terms, `distance = (base + bits) + length; cursor = head - distance;` changed the
observed distributed subtraction into the target's sum followed by subtraction.
The valid native domain bounds distance to 3..21903 and length to 3..64. Staging
also preserves the original expression's defined signed-arithmetic executions.

Cursor assignment motion was checked against the actual complete header: plain
integer locals, no relevant macro, escape, volatile access, intervening call or
mutation. It moved no memory access. At 410, all opcodes, frame size, instruction
order and branch bytes agreed; 82 rendered register positions still differed.

The mask change is generically `(unsigned char)(value & 255)` to
`(unsigned char)value` for the proved byte destination/type. At 25, the only five
remaining rows were reversed `addu` operands in the compiler-unrolled history
copy. The last change was generically `bytes[index]` to `*(index + bytes)` at one
copy RHS; the separate output RHS was preserved. Bounds and plain pointer/index
semantics were proved from the actual context. This was not a spelling grid.

These are controlled source effects along one chain, not a general explanation
of IDO internals. In particular, removing the mask may alter internal temporary
numbering or register allocation, but neither mechanism was isolated. The final
five operand reversals were measured together after changing one source access;
there is no independent per-unrolled-row causal result. Baseline typing and public
local selection are combined changes, not isolated declaration evidence.

Repair audit used an existing prebuilt CLI, with no Rust or game compilation.
Nearby source families include `mask_to_narrow_cast`, `arithmetic_operand_order`
and measured cursor scheduling. Direct offline calls on the private seeds found
no child from `sum_into_dying_operand` or `byte_subscript_int_first`.
`narrow_cast_index` emitted a mask-to-cast candidate, but that is not proof it
reaches the exact mask-removal child. The internal module names
`measured_cursor_schedule` and `near_match_repairs` were refused as undeclared
repairs by this CLI; their source inspection is not an execution coverage claim.
No complete automatic recovery chain or lane/budget coverage was established.
No new rule was added: safe general staging, assignment motion and byte/index
rewrites require complete macro/type/binding context, not a source-only regex.

Publication history must remain separate from local matching evidence. The first
function-only submission confirmed byte equality but refused application after a
short temporary claim expired. A fresh normal owned claim then renewed throughout
one submission, which returned only pending responses for about thirty minutes
before the gateway timed out. The coordinator identified the app project lock as
the publication blocker. Timeout alone did not identify the server phase or prove
cancellation. Supported session cleanup completed; the read-only check at that time
still showed the historical open score, no saved source and no remaining claim.
Those requests did not save a match, and their sessions were revoked and cleaned up.
Private source and full receipts were retained.

A later serialized publication used a new owned, renewing session and fresh exact
trial `a031031de9361dc3aa4c`, with the unchanged final source hash above and IDO 5.3
flags shown here. Ordinary `suggest` returned `MATCH`, saving the source, header
and compiler flags together for this function only. Read-back confirmed `matched`,
score 0, and the same best/matched source hash; supported cleanup revoked the new
session and removed its worktree. The coordinator independently checked the saved
state and all 221 instruction rows: every row agreed. A full audit of 1,383 saved
sources completed without errors and retained the exact source hash. This later
successful save does not change the earlier timeout evidence or establish that
the snapshot fix was deployed.
