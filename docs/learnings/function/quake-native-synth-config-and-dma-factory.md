---
title: Native synthesizer configuration and DMA factory contracts
kind: function
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

Quake's native synthesizer initialization routine, `func_8004AB5C` (125
instructions), now has a verified ordinary saved match. This entry contains no
game C, assembly listing, ROM bytes, or audio assets.

The compiler was IDO 7.1 with exactly:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Reconstruct the object its consumer receives

The machine draft fragmented an address-taken configuration across independent
scalars and an undersized word array. The period SDK identifies the complete
36-byte `ALSynConfig`: voice/update limits, the effects-bus field, DMA factory,
heap, output rate, byte-sized effects type, and custom-parameter pointer. Native
consumer accesses corroborate the heap at offset `0x14`, output rate at `0x18`,
`u8` effects type at `0x1C`, and parameters at `0x20`. The byte store and reload
belong to a member of this object. Reconstructing that real aggregate restores
its dataflow into the consumer.

The application's input configuration is a separate native view. Its accessed
field offsets are established by native callers and consumers; that does not
establish the original typedef name or the layout of records reached only by
pointers. Those records remain opaque.

The unwritten members were checked through the entire native consumer chain:
initialization wrapper, SDK initialization, synthesizer constructor, effects
allocator, and effects constructor. The wrapper reads the heap and output rate,
and passes the same configuration onward. The synthesizer reads the physical
voice limit, update limit, factory, heap, output rate and effects type. It sets
its own auxiliary-bus count to one. No consumer reads the configuration's
`maxFXbusses` word, and the configuration pointer does not escape into persistent
storage.

The effects constructor's unsigned switch bounds and six native jump-table
entries establish that only effects type 6 reaches the custom-parameter pointer
load. Types 1 through 5 select built-in parameter arrays; other values use the
default, and type zero bypasses effects construction. Thus leaving `params`
untouched outside the custom case preserves the actual consumer contract. An
unwritten field in the caller alone would not have established this.

## Use the callback's actual contract

The DMA factory takes a state pointer and returns a DMA procedure pointer. The
procedure accepts a signed 32-bit address, signed 32-bit length, and state
pointer, returning a signed 32-bit address value. This agrees with the period
SDK's `ALDMANew` and `ALDMAproc` declarations.

The native synthesizer copies the factory out of the configuration. The native
load constructor passes a decoder state address to it and stores its returned
procedure pointer. The game's factory ignores that state argument and returns
the native DMA callback. A `void(void)` declaration obscured this contract even
though storing its address happened to produce the same machine instruction.
The final source uses the compatible factory declaration and opaque records.

## Measured source controls

These standalone judge measurements all used the full profile above:

| Reconstruction | Score | Observed difference |
| --- | ---: | --- |
| Unchanged saved source | 7321 | Fragmented configuration and draft artifacts |
| Authentic aggregate and native parameter traversal | 50 | Frame/configuration displacement and initial temporary allocation |
| Reused named floating conversion temporary | 625 | Callee-saved floating registers appeared |
| Distinct floating operand/result staging | 1370 | Target frame placement, but changed conversion allocation and evaluation |
| Integer sample-rate staging | 150 | Changed temporary-register selection and final load order |
| Actual delay inputs and conversion results staged | 32 | Frame/configuration eight bytes low and two loads swapped |
| Completed consumed values and final operand assignment expression | 0 | Byte-identical first zero |
| Corrected DMA contract and opaque native-view declarations | 0 | Byte-identical audited source, separately frozen |

The previously stored score was 5431 under its earlier settings. It is not the
same-profile baseline for the 7321 measurement.

The successful declarations name values the routine actually consumes: a reused
voice count, the actual sample rate returned by the platform call, and the three
conversion inputs and results. These genuine roles produce the target frame and
configuration placement. Keeping the last consumed input assignment in its call
argument preserves the native operand evaluation order; making it a preceding
statement swapped two loads in this case. Every added scalar participates in
program dataflow. There is no arbitrary padding, unused local, invented object
extent, volatile qualifier, or changed ABI.

The first zero and the later declaration-corrected zero are distinct artifacts.
An independent ordinary judge confirmed the corrected source before saving.
The app then recompiled and saved the exact source, header and function-only
profile together. A read-only audit found matching best, matched and verified
source digests, the expected header digest, and an exact verification record;
an independent reread of the saved diff confirmed score zero.

Publication used the tool's bare `try_compiler` confirmation followed by
`suggest` with the exact source/profile. This was a workflow deviation from the
skill's required `compiler_experiments` trial followed by `suggest(trial_id)`.
There is no compiler-experiment trial ID to cite. The ordinary saved match was
verified; no duplicate trial or save was made to alter that history.

## Limits and repair applicability

Byte equality is verified for one function. The relationship between source
roles, allocator decisions and stack homes remains an interpretation of these
measurements, not a compiler-source proof or a claim to have recovered the
original declarations. The controls above changed related source aspects
together; they do not isolate a universal stack-placement rule.

A source-only repair must not guess an SDK structure's extent or add storage to
hit a stack offset. Aggregate reconstruction here needs the SDK schema and
native downstream read proof. That is a potential context-aware reconstruction
capability, not a justified generic JSON rule. Moving an assignment into a call
argument likewise needs evaluation-order, aliasing and side-effect guards and
additional reusable evidence. No general repair is claimed from this case.
