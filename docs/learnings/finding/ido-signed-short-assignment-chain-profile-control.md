---
title: IDO signed-short assignment chains distinguish two fixed-source compiler profiles
kind: finding
compiler: IDO 7.1 / IDO 5.3 -O2 -mips1
evidence: controlled
date: 2026-12-31
---

Three related N64 callbacks matched under IDO 5.3 when their unchanged canonical sources still differed under
IDO 7.1. Each source retained a plain chained assignment between signed-short record members. The IDO 7.1
outputs contained an additional pair of 16-bit sign-extension instructions at the chain and further
register differences; the IDO 5.3 outputs matched the target bytes exactly.

This synthetic schematic illustrates the shared source shape. It is not an extracted function or an
independently compiled minimal reproducer:

```c
struct Counter {
    short shown;
    short remaining;
};

void update(struct Counter *counter)
{
    counter->shown = counter->remaining = counter->remaining - 1;
}
```

The measured final sources used this ordinary nested assignment with subtraction by one or two. They did
not use a pre-decrement expression, a word-sized arithmetic temporary, a separate narrow counter, padding,
volatile storage or register annotations. The declarations represented the actual signed-halfword fields.
The complete functions also contained other calls and stores; the results below measure those complete
sources, rather than this schematic in isolation.

The same source text was held fixed within each compiler-profile comparison:

| Canonical source | Target instructions | IDO 7.1 score | IDO 5.3 score | Additional IDO 7.1 differences |
| --- | ---: | ---: | ---: | --- |
| Callback A, subtract one | 55 | 290 | **0** | 18 general-register rows and one sign-extension pair |
| Callback B, subtract two with an early fallback | 67 | 300 | **0** | 20 general-register rows and one sign-extension pair |
| Callback C, subtract one before object initialization | 100 | 320 | **0** | 24 general-register rows and one sign-extension pair |

Full measured profiles:

- IDO 7.1: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`
- IDO 5.3: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`

Only the compiler version and warning-suppression option differed between these profiles. The optimization
level, instruction set and remaining options stayed fixed. The extra pair in IDO 7.1 was `sll` followed by
`sra`, each shifting by 16, on the chain's intermediate value. The targets did not contain that pair. The
original-compiler judge accepted each IDO 5.3 result as byte-identical, and the app separately verified and
saved all three source/profile pairs at score 0. The retained canonical sources were checked against the
saved exact source records; failed edited candidates were not substituted for the fixed-source controls.

An earlier experiment on callback C used an explicit word-sized result and two halfword stores. That source
scored 120 under both profiles. Other unsuccessful IDO 7.1 forms included a narrow result with a separate
decrement (120), an update followed by readback (229, with an extra halfword load and frame differences), and
word or halfword snapshots of the old value (125). Adding `-g3` to the word-temporary form scored 790. These
were distinct candidate sources, not alternate spellings of the saved canonical chain. In particular, the
edited source's 120 under IDO 5.3 did not test whether the original chain could match under that profile.

The broader reconstructions corrected record types, vector/callee contracts and source structure together.
Their improvement from earlier fitted candidates is not attributed to the chain alone. What is controlled
here is each fixed canonical source's profile comparison. These are three related functions from one program,
not an independent survey of compilers or a universal short-assignment rule. No compiler pass or allocator
implementation was inspected: neither the cause of the extra sign extension nor the downstream register
choices is established. An alternative source might still match under IDO 7.1, and an exact result alone does
not prove which historical compiler built the original program.

Use this as a reason to preserve and retest the canonical chain when changing profiles, before retaining a
staged arithmetic workaround. The [canonical-source retest finding](ido-retest-canonical-source-after-profile-change.md)
records the broader source/profile interaction. The [unsigned-halfword literal-chain case](ido-unsigned-halfword-constant-chain.md)
changes the lvalue type under a fixed compiler and concerns a reload, so it is a different experiment.
The [IDO 5.3 aggregate-copy observation](ido53-at-block-copy-decides-the-compiler.md) is another profile clue;
it does not establish the mechanism of these signed-short chains.

Private paired sources, source hashes, profile controls and exact verification records remain outside this
repository. No game-derived function C, field offsets, extracted assembly, ROM bytes or assets are included.
