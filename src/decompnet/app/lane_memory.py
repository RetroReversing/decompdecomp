"""How many search lanes this computer's memory can hold, for the passes that start a child process per lane.

The number of lanes came from the cores alone (deep_throughput.lanes: one and a half per core), so a 10-core Mac with
16 GB started 15 children. A lane is about 530 MB of Python, 300 MB of Rust lane process and its proposal workers: they
took 14 GB, and the Mac swapped 13 GB with the processor saturated by paging."""
from __future__ import annotations

import os
import re
import subprocess
import sys

from .. import limits

LANE_MB = 900  # measured on a PC game's pass: the child, its Rust lane process and its share of proposal workers
DONOR_LANE_MB = 3600  # a cross-game search's lane holds other games' indexes: 18 of them took 66 GB on a 128 GB Mac
SHARE = 3  # the lanes together get at most a third of the memory: compilers, the app and the user need the rest
MINIMUM = 2  # a pass that asked for lanes keeps two, however full the computer is


def available_bytes() -> int | None:
    """Memory a program could get now without swapping, or None where the system doesn't say (Windows: the total
    alone then sizes the lanes)."""
    try:
        if sys.platform == 'darwin':
            text = subprocess.run(['vm_stat'], capture_output=True, timeout=5).stdout.decode(errors='replace')
            size = int(re.search(r'page size of (\d+) bytes', text)[1])
            return size * sum(int(re.search(rf'Pages {kind}:\s+(\d+)', text)[1])
                              for kind in ('free', 'inactive', 'speculative'))
        if sys.platform.startswith('linux'):
            with open('/proc/meminfo') as info:
                return int(re.search(r'MemAvailable:\s+(\d+) kB', info.read())[1]) << 10
    except (OSError, TypeError, ValueError, subprocess.TimeoutExpired):
        pass
    return None


def _lane_bytes(default: int = LANE_MB) -> int:
    """DECOMP_DEEP_LANE_MEMORY_MB says what to allow for each lane instead; 0 turns the limit off."""
    try:
        return max(0, int(os.environ.get('DECOMP_DEEP_LANE_MEMORY_MB', default))) << 20
    except ValueError:
        return default << 20


def fit(count: int, log=None, *, lane_mb: int = LANE_MB) -> int:
    """`count` lanes of about `lane_mb` each, or as many of them as fit in memory. Says so through `log` when it lowers
    the number."""
    lane = _lane_bytes(lane_mb)
    if count <= MINIMUM or not lane:
        return count
    budget = limits._total_memory() // SHARE
    if (available := available_bytes()) is not None:
        budget = min(budget, available)
    fitted = min(count, max(MINIMUM, budget // lane))
    if fitted < count and log is not None:
        log(f'Running {fitted} search lanes instead of {count}: each needs about {lane >> 20} MB, and the lanes may use '
            f'{budget / (1 << 30):.1f} GB of this computer\'s memory now.')
    return fitted
