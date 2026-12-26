---
title: The original SN64 packs run through wibo-i686 under FEX-Emu on Linux Arm and compile the same objects as on x86
kind: finding
compiler: SN Systems N64 GCC 2.8.1, 2.7.2 (0001, 0001 + 0004 assembler, 0004, 0006) through wibo
evidence: controlled
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

Not one function: a corpus. Every C file of the pinned ultralib source (445 files, decompals/ultralib e24c836) through
the real driver (`consoles/n64/sn64.py`: cppn64, cc1n64, asn64, the pinned PsyQ-to-ELF converter built from source on
each machine) with each pack's default flags from toolchains.toml, `-O2` replaced by `-O0`, `-O1`, `-O2` and `-O3`, and
`-g` added; ultralib's GCC defines (`-D_MIPS_SZLONG=32 -DF3DEX_GBI -DBUILD_VERSION=VERSION_L -DNDEBUG -D_FINALROM ...`).
Five packs: sn-n64-281, sn-n64-272-0001, sn-n64-272-0001-as0004, sn-n64-272-0004, sn-n64-272-0006. 8,900 compiles a side.

- Arm: Debian bookworm arm64 (Docker on Apple Silicon), wibo 1.2.0's `wibo-i686` under FEX-Emu FEX-2612.1 (the PPA's
  jammy `fex-emu-armv8.0` package), the launcher toolchains.py writes.
- x86: Debian bookworm amd64 (emulated by the Docker VM), the same `wibo-i686`. The 64-bit `wibo-x86_64` (the pinned
  Linux x86 build) crashed at once there: it switches to 32-bit code segments, which no user-mode emulator follows.
  Output folders had the same path on both sides (the driver's object records it).

The source change, and the measured result before and after (scores, the judge used):

Every object both sides produced is byte-identical: 8,705 of 8,705 (281: 1,741; 0001: 1,744; 0001+as0004: 1,736;
0004: 1,742; 0006: 1,742). 195 compiles failed on both sides alike (ultralib code SN's compilers or the converter
refuse). 34 more failed only on x86 the first time, each with the driver's Python killed by SIGSEGV in 0.0 s (the
emulated x86 machine, not the compiler): rerun, all 34 compiled and matched the Arm objects. C++ (cc1pln64.exe from
0001 and 0006, a small class/template/virtual file at -O0..-O3 -g): 8 of 8 objects identical; the 2.8.1 C++ front end
(sn-n64-cxx) refused those files on both sides, so it was not proved and keeps x86 and Mac parts only.

The real installer and compiler path on arm64 (`toolchains.install` of wibo, the converter and the five packs, then
`compiler.compile_source` through `project.compiler_config`) compiled with prlimit and under bwrap.

Speed, one compile at a time, 5 packs x 22 files at -O2: Arm (FEX) 1.34-1.36 s a file, x86 (emulated amd64 on the
same Mac) 0.78-0.84 s: FEX is about 1.7x slower than the emulated x86, so likely 2-3x slower than a native x86 core.
Starting a process costs the same on both (0.05-0.06 s): the time goes to JIT-compiling each compiler run's code, which
FEX does again in every process.

Failed experiments that would otherwise be repeated:

- FEX found from its own folder (not /usr) crashes as the guest starts (`NoExec instruction in entry block:
  FFFFF000`): it gives the 32-bit guest its vDSO from the thunk folders. `FEX_THUNKGUESTLIBS`/`FEX_THUNKHOSTLIBS`
  pointing at the unpacked folders fix it.
- `prlimit --as` (compiler.LIMITS' 2 GB) crashes FEX at any size up to 256 GB: it reserves the address space above the
  guest's 4 GB as it starts. `--data` needs 8 GB. Compiles through it keep the CPU and file-size limits only; the
  32-bit guest can't use more than 4 GB anyway.
- FEX's releases on GitHub carry no binaries; the PPA's jammy build is the one that runs on bookworm (glibc 2.34,
  libstdc++ 12). Superseded PPA files may be removed, so the pin may need moving to a newer build later.

What is controlled evidence and what is one function:

Controlled: the same compilers, sources, flags and driver on both machines, every output compared. The x86 side was
itself emulated (amd64 Docker on Apple Silicon) with wibo-i686, not the pinned wibo-x86_64 on an Intel PC; the
compilers are deterministic 32-bit programs, so this compares the emulators, and both gave the same bytes.
