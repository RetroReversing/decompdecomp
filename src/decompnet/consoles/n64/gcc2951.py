"""GCC 2.95.1 (mips-elf) with the assembly rules of fzurita/n64-bfn-decomp's wrapper, then GNU as.

The game's own assembler was SN's, but the original asn64 cannot read this compiler's `%hi`/`%lo` output, so the
decompilation project that found the toolchain rewrites cc1's assembly the way asn64 expanded and scheduled it.
Its wrapper is downloaded at a pinned commit and used as it is. Run as a standalone script inside the compiler
sandbox: every tool path is explicit, and nothing is looked up.
"""

from __future__ import annotations

import argparse
import importlib.util
import subprocess
from pathlib import Path

PROFILE = 'decompdecomp'


def load(wrapper: Path):
    spec = importlib.util.spec_from_file_location('bfn_asn64', wrapper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def compile_source(cc: Path, cpp: Path, assembler: Path, wrapper: Path,
                   source: Path, output: Path, include: Path, flags: list[str]) -> None:
    for tool in (cc, cpp, assembler, wrapper):
        if not tool.is_file():
            raise ValueError(f'Missing {tool.name}: reinstall GCC 2.95.1 and its dependencies in Compilers & tools.')
    defines = [f for f in flags if f.startswith(('-D', '-U', '-I'))]
    compiler_flags = [f for f in flags if f not in defines]
    preprocessed = output.with_suffix('.i')
    subprocess.run([str(cpp), '-P', '-nostdinc', '-D__GNUC__=2', '-D_LANGUAGE_C', '-D_MIPS_SZINT=32',
                    '-D_MIPS_SZLONG=32', '-D_MIPS_SZPTR=32', '-I' + str(include), *defines,
                    str(source), str(preprocessed)], check=True, timeout=30)
    module = load(wrapper)
    module.GCC2951_W32_CC1, module.GAS = str(cc), str(assembler)
    module.PROFILES[PROFILE] = dict(kind='gcc', cc='gcc2951_w32', cc_flags=compiler_flags, asn64=True,
                                    cop1_nop=True, gas_flags=['-O0'], li_fp_to_rodata=True)
    ok, error = module.compile_c_with_profile(str(source), str(output), PROFILE, include_dirs=[str(include)],
                                              preproc_i_path=str(preprocessed))
    if not ok:
        raise ValueError(error)


def main():
    parser = argparse.ArgumentParser()
    for option in ('cc', 'cpp', 'assembler', 'wrapper'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('include', type=Path)
    parser.add_argument('flags', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        compile_source(args.cc, args.cpp, args.assembler, args.wrapper,
                       args.source.resolve(), args.output.resolve(), args.include.resolve(), args.flags)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
