---
title: On Linux Arm, the FEXServer that FEX starts held each SN64 compile's pipes open for a second
kind: finding
compiler: SN Systems N64 GCC 2.8.1, 2.7.2 (0001, 0001 + 0004 assembler, 0004, 0006) through wibo-i686 under FEX-Emu FEX-2612.1
evidence: controlled
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags:

Every SN64 compile on Linux Arm (docs/learnings/finding/sn64-wibo-fex-linux-arm.md): the driver
(`consoles/n64/sn64.py`) runs cppn64.exe, cc1n64.exe and asn64.exe, each through the `wibo` launcher, which runs
wibo-i686 under FEX. compiler.py runs the driver with its stdout and stderr on pipes and reads them to the end, and
gives each compile a TMPDIR of its own.

FEX talks to a FEXServer (it listens on `<TMPDIR>/<uid>.FEXServer.Socket` and on the abstract socket
`@<uid>.FEXServer.Socket`, so every process in the same network namespace finds it); when none answers, FEX starts one,
and that server inherits FEX's stdout and stderr. It stays about a second after its last client, so the driver's pipes stayed
open that long after the compiler had finished, and compiler.py waited for them. A compile measured inside the driver
took 0.5 s; compiler.py saw 1.6 s. With the driver's output sent to /dev/null instead of a pipe the same compile took
0.4-0.6 s, and with a FEXServer already running it took 0.6 s on a pipe too.

The source change, and the measured result before and after (scores, the judge used):

The launcher (toolchains.FEX_LAUNCHER) starts the server itself before running FEX: `FEXServer -p 5` with its input and
output on /dev/null. FEXServer returns at once (2 ms) whether it started one or one was already running; FEX then finds
it and starts none. `-p 5` keeps it five seconds after its last client, so back-to-back compiles (and parallel
workers) share one server. The toolchain part's `launcher = 2` reinstalls Arm wibo
folders written with the old launcher.

Speed, ultralib files at -O2 -g, one compile at a time, the driver on pipes with a TMPDIR per compile as compiler.py
runs it, in Debian bookworm arm64 Docker on Apple Silicon (2 CPUs): sn-n64-281, 22 files, 1.33 s a file with the old
launcher and no server running, 0.35 s with the new; earlier alternating runs of 11 files gave 1.32-1.64 s against
0.63-0.65 s on a busier VM. (A server left running by the new launcher serves the old one's compiles too, so a
comparison must start the old launcher's run with none: `FEXServer -k`.) Over the whole corpus below, two compiles at
a time: 0.40 s a file.

Byte comparison: all 445 C files of the pinned ultralib source at -O0/-O1/-O2/-O3 with -g and each pack's default flags
(sn-n64-281, -272-0001, -0001-as0004, -0004, -0006), through the real driver, new launcher against the old one (whose
objects #10147 matched with x86): 8,885 of 8,885 objects byte-identical; the other 15 of the 8,900 compiles failed
on both sides alike.

Under bwrap (compiler.py's sandbox when it is installed) there was no delay with either launcher: bwrap's process
namespace ends the server with the driver. The Arm cloud image has no bwrap, so its compiles took the delay. The
Rust gateway's SN64 steps don't read the pipes and were not delayed.

Failed experiments that would otherwise be repeated:

- FEX-Emu's disk cache and tuning switches: docs/learnings/experiment/sn64-fex-diskcache-and-tuning-on-arm.md.
- A container whose PID 1 doesn't reap children (`docker run` without `--init`, PID 1 `sleep`) fills with zombie
  FEXServers, one per compile, with either launcher: after about 4,000 compiles every fork failed with EAGAIN. The
  spot VM runs its container with `--init` (packaging/offload/spot-vm-startup.sh), which reaps them; keep it.

What is controlled evidence and what is one function:

Controlled: the same compilers, files, flags and driver; only the launcher changed, and every object was compared. The
timings come from a 2-CPU Docker VM on a Mac shared with other work, so they vary by about a quarter from run to run;
the delay itself (about a second a compile) is far outside that.
