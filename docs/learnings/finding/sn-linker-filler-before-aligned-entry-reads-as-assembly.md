---
title: Uninitialised linker words before an aligned entry make a compiled function read as assembly (SN)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:
An N64 C++ game linked with SN's tools. Each object starts on a 16-byte boundary and the one to three words before it
are not zeros but whatever was in the linker's buffer (ASCII such as "S3ST" and "cdtr"). The split kept them as the
first instructions of the function after them, mostly small constructors, and the app set those aside as hand-written:
"reads $t2 before setting it", "uses ll/sc", "uses daddi", "writes $s3 before saving it".

The source change, and the measured result before and after (scores, the judge used):
None to the C: `trim_start` to the 16-byte boundary. Sixteen such entries were trimmed; each then matched (0, by the
app) with plain constructors or accessors under the profile its neighbours use, most of them at the first typed
compile. A new entry starts with the project's default compiler, so it needs a compiler trial of its own.
`cut_entries.fronted` now does the trim at import and in Check boundaries, when the aligned address is called or
pointed at and only the words before it give the asm reason. It finds 11 of the 16. The other five it leaves for
review: nothing in the image proves the entry for two of them, or an overlay at the same address enters one of the
words before it.

Failed experiments that would otherwise be repeated:
Trying to match the entry with the words in front of it, or searching for the "routine" in the SDK: the first one to
three words are no instructions.

What is controlled evidence and what is one function:
Sixteen functions of one game. The rule was also run read-only over the other N64 projects on the machine: no matched
function is cut by it.
