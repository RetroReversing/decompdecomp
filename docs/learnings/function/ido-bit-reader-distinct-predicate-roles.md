---
title: IDO bit reader matches after separating refill and return predicate roles
kind: function
compiler: IDO 5.3 / 7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A private 27-instruction bit reader is **saved and independently verified exact**.
The controlled final change was **20 -> 0**: one integer local held a refill
predicate and later the returned bit; giving those two genuinely consumed roles
separate integer locals removed four initial register differences. Neither local
is padding, dead storage or a fake argument. No game C, assembly, bytes or assets
are included here.

The public algorithm counterpart is `ReadBinary` in
[DOOM64-RE decodes.c](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/decodes.c),
public file SHA-256
`df003ca55391b5eff49632792301d8b6f47e29cf50a9a8204f60f336d69f19cc`.
The complete public/native baseline preceded local edits. Algorithm identity is
supported by the verified codec call chain; original source text and local names
remain unknown.

The native contract uses a 32-bit counter, a signed 32-bit bit buffer and a mutable
unsigned-byte input cursor. It tests the **old** counter as unsigned against 1,
then stores its decrement. Thus only old zero refills: one unsigned byte is read,
the input cursor advances, and the counter resets to 7. The exact source uses an
unsigned counter so decrement wrap is defined. Word width and the unsigned test
do not independently prove the original global object's signedness; a public
signed-counter control also scored 20 in the valid domain.

Native initialization sets the counter and buffer to zero. Refill and countdown
keep the old counter in 0..7. At most eight left shifts of a byte occur before the
next refill, bounding the buffer by 65280; the signed buffer shift is defined in
that actual context. Return is an integer 0/1 from bit 7. The native entry has no
call, bounds check or EOF return: it refills directly from the byte cursor. The
caller handles the codec's EOF symbol. Copying the public `ReadByte` overflow/EOF
helper here would add behavior absent from the target.

All measurements used the full replacement profile below, with only the compiler
or `-g3` exception named in the table. MIPS1 replaced the historical MIPS2 setting;
it was not appended to it.

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The 12 source/profile pairs were measured serially with the local linked exact
judge. Hashes identify private sources, not public fixtures. These rows include
independent controls; they are not all a cumulative chain.

| Score | Compiler / extra flag | Source SHA-256 | Measured control |
| --- | --- | --- | --- |
| 1075 | ido-5.3  | `119aa53de5d0be8fec8c3dd6d725c560c4bdb2af0e9fca952b2a34f517e3d2f0` | Complete public/native adaptation with unsigned word state and one used local |
| 975 | ido-5.3  | `e8438fd9bb5e52e42f16a46953f6eef8d6a16b19667a78e32c6311ec1b06883e` | Public signed buffer/local contract, preserving unsigned old-counter guard |
| 20 | ido-5.3  | `33f46c05448bf3ba3f745385134b9d90235b804a27dcfdce189f6d4ffbaaff81` | Consume the refill predicate in the used local; direct byte refill; nonzero bit test |
| 20 | ido-5.3  | `44f465c1d17f00b56b8826091fff4d5d2e4f202f65abb9d366f6b21b16c8d294` | Compute predicate before a separate decrement (unchanged first register swap) |
| 30 | ido-7.1  | `33f46c05448bf3ba3f745385134b9d90235b804a27dcfdce189f6d4ffbaaff81` | Unchanged 20 source, IDO 7.1 control |
| 180 | ido-5.3 -g3 | `33f46c05448bf3ba3f745385134b9d90235b804a27dcfdce189f6d4ffbaaff81` | Unchanged 20 source, IDO 5.3 with -g3 |
| 20 | ido-5.3  | `f022c2a719cd56c7bc32c82e53eaffb76ac87ec5912743808d1325c83a1a5d1a` | Unsigned old-counter == 0 instead of < 1 |
| 615 | ido-5.3  | `ab84b98027df3a9e5926b576d662b61885bc825582758acdbf091eb87dac1db5` | Bind the actual old counter to a separate used local |
| 20 | ido-5.3  | `2e5149b13ab23de4c988fb05d6b42f0c918f422d2a34c47dc2e50c4cc500c234` | Public signed counter with explicit unsigned old-value test |
| 20 | ido-5.3  | `fadab4e78e88657ace9879652e9f8a7fb12b7d3b51752150f8dbb61d4a3a18a5` | Consume the same predicate assignment directly in the guard |
| 860 | ido-5.3  | `c1f579961776518b57fbf82c9f996c152671da2c5a779de396fd159a7d1d7fa8` | Test unsigned decrement underflow instead of old-value zero |
| 0 | ido-5.3  | `8dd0e8723dfdc3278c0fb01b9b1b73b73f17cc4872134fdf6e325d66cbfb84a4` | Split the consumed refill predicate from the consumed returned bit |

The unsigned old-value comparison and zero equality are equivalent for every
32-bit unsigned value. Underflow testing was also proved equivalent before it
was judged, but generated different instructions. Signed-state controls used
the initialization/countdown range proof, rather than assuming arbitrary signed
decrement or left shift is defined.

The 20 source already had the target's frame, opcode sequence, memory effects,
refill and final bit conversion. Only four rendered positions differed: the old
counter occupied `$v0` and its predicate `$v1`, whereas the target used `$v1` and
`$v0`. Splitting the early refill predicate from the later returned bit changed
only those source bindings and produced byte-identical output. Both variables
are initialized before use and consumed by their real branch/return roles. This
is one controlled source effect on one function, not a universal allocator rule.

Direct IDO stage diagnostics of the 20 source reconfirmed score 20. The normal
compile, ugen listing and both allocation-listing compiles had the same complete
108-byte function code, SHA-256
`dee64ddd4fb9d1646f286a88d84ce507cc214fb98f4a3635f1d188cdb62243cd`.
The diagnostic reported `output_unchanged: true`; shared header SHA-256 was
`0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43`.
Ugen already had the swapped registers, so assembler scheduling was not the
source of that swap. Uopt's listing assigned the reused local to `$v1`. No exact
source allocation dump was taken: the measured 20 -> 0 effect and target bytes
establish the outcome without claiming a second diagnostic that did not run.
The pass transport rejected split `-G`/`-woff` operands before compiling; a direct
local diagnostic call preserved the complete flags and avoided that validator,
without changing the runtime or flags to fit it.

Earlier saved history is **rejected as a semantic baseline**. Both old attempts
(895 and 755) decremented before testing the wrong counter state; the 755 form
could miss the required old-zero refill. The old profile notes (785 on an earlier
draft) and a separate typed 935 trial were not measurements of this complete
public/native chain. All two saved attempt sources, four notes, one profile
source and one trial receipt were read before the first local compile. There is
no controlled 755 -> 0 source-only comparison.

The coordinator independently recompiled the final source as byte-identical.
A new owned, renewing session prepared fresh exact trial
`acf95638016f3043d495`; ordinary `suggest` returned `MATCH`, saving source, header
and IDO 5.3 flags together for this function only. Read-back showed matched score
0 and identical best/matched source hashes. The coordinator independently
verified all 27 saved rows and completed a 1,390-source audit without errors.
The publication session was revoked and its private worktree removed. A local
zero was not counted as a saved match before this publication.

Repair audit was proposal-only, with no Rust build or further game compilation.
The pinned registry's `local_split_reuse` module emitted two `local_split_new`
children from the 20 source: the early-role split and the later-role split.
`local_web_split` emitted separate definition/use webs; `normalized_phase_split`
emitted none. The installed legacy APIs also offered one `reused_temp_split`
child and five `paired_integer_lifetimes` proposals. Calling those legacy module
names through the declared-repair JSON API was refused as undeclared; the proper
legacy APIs were then checked, so that refusal was not mistaken for no coverage.

These results establish proposal coverage, not fresh scores for generated
children. Generated local names and declaration order differ from the manually
verified exact source; no automatic chain, score or lane/budget recovery was
measured. Existing families already express the safe role split, so no missing
extension or new JSON rule was asserted or queued. Their binding and reaching-
definition guards matter: a generic textual rename cannot prove safe assignment
motion, macro expansion, address escape or joins. The separate old-counter
semantic correction likewise requires the actual native/context contract; it
is not a safe source-only regex repair.
