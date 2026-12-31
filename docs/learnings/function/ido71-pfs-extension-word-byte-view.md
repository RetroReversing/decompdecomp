---
title: IDO 7.1 PFS four-byte extension input as a zero word with a byte view (1110 to 0)
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 64-instruction native Controller Pak file-creation routine matched under the exact
profile above. It waits for the save worker, creates a file, checks inconsistent
status, allocates a temporary buffer on success and writes the initial file data.
This is native console code, not an official desktop Quake source counterpart.
Game source and ROM bytes remain private.

The actual seven-argument SDK allocation API takes the Pak object, company code,
game code, game-name bytes, extension bytes, file size and file-number output.
The fifth argument is a four-byte **input**, not the integer output suggested by the
machine draft. Published declarations in pinned
[os_pfs.h](https://github.com/decompals/ultralib/blob/e24c836796df4bf520ff8b11a5c9d2cea3a66cbd/include/PR/os_pfs.h#L182)
were checked against actual callee assembly: the company value is read as an unsigned 16-bit value,
the game name is copied for 16 bytes, the extension is copied for 4 bytes, and the final
pointer addresses a 32-bit file-number result. The same pinned
[allocation implementation](https://github.com/decompals/ultralib/blob/e24c836796df4bf520ff8b11a5c9d2cea3a66cbd/src/io/pfsallocatefile.c)
corroborates these roles. The write API consumes six arguments, including its byte
operation code and final buffer pointer. The Pak object remains opaque here.

The complete typed reconstruction has only two genuine automatic roles: returned
status and the extension input. Both measured forms already had the native `0x38`
frame and placed the extension at `sp+0x30`:

| Extension representation | Local linked score | Relevant generated operation |
| --- | ---: | --- |
| Scoped four-byte unsigned-byte array, all-zero initializer | 1110 | Copy from a literal block |
| One unsigned 32-bit word assigned zero, passed through an unsigned-byte pointer view | 0 | Native `sw $zero` |

Only the extension representation and initialization changed between these probes.
The word is real required storage: the SDK reads all four bytes. Access through an
unsigned-byte view reads its representation; zero makes every byte zero. No extra
member, padding, unused local or fabricated object was added. This is evidence for
this combined representation/initialization change, not an isolated alignment cause,
a universal array-initialization rule or proof of the original source spelling.

The allocator's pointer return also required native evidence. Its last allocation
call leaves its pointer result in the return register, its epilogue preserves that
register, and this caller immediately stores and passes it as the SDK buffer pointer.
The existing saved helper happens to declare a void return; that annotation was not
used as an ABI oracle and its matched source was left unchanged. Correcting this
caller's prototype was part of the initial whole reconstruction, not an isolated
explanation for the measured 1110-to-0 extension control.

The older retained near-match scored 2 with machine temporaries and an oversized
frame; removing one dead temporary had scored 4. Those declaration experiments were
not repeated. Source SHA-256s for the new pair are
`a70533f22ff0bd53ec46e1bc21e3108df421f5dcd75402cc4c3d60fceab9b373`
and exact child
`76f7c570a22535d08bd47b16fc7244d47e6c7e59f83a43562399efe25b396858`.
The captured ELF hash is
`46666ad91e9f9455553ac703ff37afcfd577a844c6b67e6bb171318c017ae768`;
its function/text are 256 bytes with no data, BSS or read-only-data definitions.

An app diagnostic accepted the exact pair, ordinary submission saved the function as matched with score 0,
and both persisted source hashes, the header and full compiler profile were checked.
An independent saved-source judge reproduced all 64 instruction rows equal. The session's
publication holder was revoked and removed. The related
[Pak initializer entry](ido71-native-pak-counted-loop.md) covers different output
objects and directory-loop scheduling; this entry concerns the extension input and
its measured initialization form. No generalized automatic rewrite is claimed.
