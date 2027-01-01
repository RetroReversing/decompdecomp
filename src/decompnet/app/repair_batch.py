"""Run a function's declared repairs in one call to the Rust library instead of one Python call each.

A draft pass asks every declared repair (about 800 for a MIPS function) for its children, one `registry.run`-shaped call at a
time. When the installed `decomprepair` has the pure-Rust library (app/native_library.py puts it there), `decomprepair_run_many_json`
answers all of them on the library's own worker threads in one call that holds no interpreter lock: the cost is the repairs, not
800 round trips. What it does not change is what the pass already guarantees per stage (`repair_generation.call`: partitions,
skipped crashers, deadlines, the raw-stage cache, family filters): `serve` hands each repair back as a stage that carries the
repair's own module and name, so those checks and the cache key see exactly what they saw before, and only the work inside the
stage is the library's answer. A repair the library declines (not a Rust twin, handed back, panicked, malformed) is not served: the
caller runs its Python function as always.

A Rust call can't be interrupted, so the batch is asked for in small pieces on threads of its own and given up on at the
deadline (`run_within`): the repairs that finished keep their answers, and the ones running are named in the log. One
call for the whole batch lost every answer when one module outlasted the worker."""
import ctypes
import json
import logging
import os
import threading
import time
from contextlib import contextmanager

from ..repairs import _bounded as bounded
from . import repair_generation

log = logging.getLogger(__name__)
THREADS = max(1, int(os.environ.get('DECOMP_REPAIR_BATCH_THREADS') or min(4, os.cpu_count() or 1)))  # one pass shares the machine
# Even one repair is worth the JSON round trip: without it the caller runs the installed package's Python, which stands still
# while the library goes on, so a search that named one family (float_literal_global) got no child where all families gave two.
MINIMUM = 1
# The longest a batch may take with no nearer deadline: far beyond a working one (seconds), for a lane that sets none.
BATCH_SECONDS = 5 * bounded.SECONDS
# A piece of the batch holds one repair per this many characters of context: each call parses the context again, so a huge
# function's goes with several repairs, and a usual one's alone (measured: 4% more CPU at 40,000 characters).
CHUNK_CHARS = 65536
# The stage a proposal worker is in while its library threads run (proposal_crashes.py). A crash there can't say which
# repair did it, so once it is skipped for a function the batch goes one repair at a time, each under its own stage.
BATCH_STAGE = 'decompnet.app.repair_batch.serve'

_LOCK = threading.Lock()
_STATE = {}
_PREFETCHED = threading.local()


@contextmanager
def prefetched(answers_by_module):
    """Temporarily serve pre-computed declared repair answers (from rust-deep-lanes); None restores normal batching."""
    previous = getattr(_PREFETCHED, 'answers', None)
    _PREFETCHED.answers = answers_by_module
    try:
        yield
    finally:
        _PREFETCHED.answers = previous


def _library():
    """The Rust library's `decomprepair_run_many_json`, loaded from where the `decomprepair` package loads its engine, or None."""
    with _LOCK:
        if 'call' in _STATE:
            return _STATE['call']
        _STATE['call'] = None
        if os.environ.get('DECOMP_RUST_CORE') == '0' or os.environ.get('DECOMP_REPAIR_BATCH') == '0':
            return None
        try:
            from decomprepair import _rust_core
            path = _rust_core._find_library()
            if path is None:
                return None
            lib = ctypes.CDLL(str(path))
            run, free = lib.decomprepair_run_many_json, lib.decomprepair_free
        except (ImportError, AttributeError, OSError):
            return None
        run.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        run.restype = ctypes.POINTER(ctypes.c_uint8)
        free.argtypes = [ctypes.POINTER(ctypes.c_uint8), ctypes.c_size_t]
        free.restype = None
        _STATE['call'] = (run, free)
        return _STATE['call']


def available():
    return _library() is not None


def shared_body(requests):
    """`requests` as the library's shared-context form, `{"contexts": [...], "requests": [{"module", "context": <index>}]}`.

    Every repair of a pass gets the same source and header (a 20-function pass sent 144 MB of JSON, almost all of it those texts
    again), so each distinct context goes once and the library parses and encodes it once."""
    contexts, index, out = [], {}, []
    for request in requests:
        context = request.get('context', {})
        # A pass hands its repairs the very same text objects, so a text is known by identity (all of them are alive for the
        # call); anything else is small and compared by value.
        key = tuple(sorted((k, ('s', id(v)) if isinstance(v, str) else ('j', json.dumps(v, sort_keys=True))) for k, v in context.items()))
        at = index.get(key)
        if at is None:
            at = index[key] = len(contexts)
            contexts.append(context)
        out.append({**request, 'context': at})
    return {'contexts': contexts, 'requests': out}


def _call(run, free, payload, threads):
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    size = ctypes.c_size_t(0)
    pointer = run(body, len(body), threads, ctypes.byref(size))
    if not pointer:
        return None
    try:
        return json.loads(ctypes.string_at(pointer, size.value).decode('utf-8'))
    finally:
        free(pointer, size.value)


def run_many(requests, threads=THREADS):
    """The library's answers to `requests` ([{'module', 'context', 'tag'}]), in order, or None when it can't be asked.

    Sent in the shared-context form; a library from before it answers that with an error object, and is then asked with the plain
    array from then on."""
    library = _library()
    if library is None:
        return None
    run, free = library
    answers = None
    if _STATE.get('shared', True):
        answers = _call(run, free, shared_body(requests), threads)
        if not isinstance(answers, list):
            _STATE['shared'] = False
            answers = None
    if answers is None:
        answers = _call(run, free, requests, threads)
    return answers if isinstance(answers, list) and len(answers) == len(requests) else None


def run_within(requests, seconds, threads=THREADS, stages=None):
    """(answers, unfinished, running): `run_many` in pieces, stopped after `seconds`. `answers[i]` is None where the
    library gave none; `unfinished` holds the indexes the deadline left without one, `running` the modules then at work.
    `stages` (one name per request): run one at a time, naming each as it runs, so a crash is blamed on it."""
    size = sum(len(value) for value in requests[0]['context'].values() if isinstance(value, str)) if requests else 0
    step = 1 + size // CHUNK_CHARS
    if stages:
        step, threads = 1, 1
    starts = iter(range(0, len(requests), step))
    answers, running, done = [None] * len(requests), {}, set()
    lock, stop = threading.Lock(), threading.Event()

    def work():
        while not stop.is_set():
            with lock:
                start = next(starts, None)
                if start is None:
                    return
                piece = requests[start:start + step]
                running[start] = [request['module'] for request in piece]
                if stages:
                    repair_generation._mark([stages[start]])
            try:
                got = run_many(piece, 1)
            except (OSError, ValueError, TypeError) as error:
                log.warning('the repair library could not run %s: %s', piece[0]['module'], error)
                got = None
            with lock:
                if stop.is_set():
                    return
                running.pop(start)
                if stages:
                    repair_generation._mark([])
                done.update(range(start, start + len(piece)))
                if got is not None:
                    answers[start:start + len(piece)] = got

    end = time.monotonic() + seconds
    workers = [threading.Thread(target=work, daemon=True, name='repair-batch') for _ in range(max(1, threads))]
    if seconds > 0:
        for worker in workers:
            worker.start()
    try:
        for worker in workers if seconds > 0 else ():
            worker.join(max(0, end - time.monotonic()))
    finally:
        with lock:
            stop.set()
            if running:
                bounded.ABANDONED.set()
            found = list(answers)
            unfinished = set(range(len(requests))) - done
            still = [module for modules in running.values() for module in modules]
    return found, unfinished, still


def _plain(value):
    return list(value) if isinstance(value, tuple) else value


class Served:
    """A stage whose answer the library already computed. It has the module and name of the repair's own function, so the stage
    checks and the cache key in `repair_generation` treat it as that function."""

    _prefetched_instant = True

    def __init__(self, function, children):
        self.__module__ = function.__module__
        self.__qualname__ = function.__qualname__
        self.stage_name = getattr(function, 'stage_name', None)  # (a JSON rule's own name: every rule shares one closure)
        self.children = children

    def __call__(self, **_kwargs):
        return list(self.children)


def serve(repairs, context):
    """{module: stage} for the `repairs` the library answered for `context`. Missing modules are run by the caller as before."""
    pre = getattr(_PREFETCHED, 'answers', None)
    if pre is not None:
        return {repair.module: Served(repair_generation.for_repair(repair), pre[repair.module])
                for repair in repairs if repair.module in pre}
    if len(repairs) < MINIMUM or not available():
        return {}
    pending, requests = [], []
    for repair in repairs:
        function = repair_generation.for_repair(repair)
        arguments = repair.arguments(context)
        if not repair_generation.would_run(function, (), arguments):
            continue
        pending.append((repair, function))
        requests.append({'module': repair.module, 'context': {key: _plain(value) for key, value in arguments.items()}})
    if len(requests) < MINIMUM:
        return {}
    state = repair_generation.ACTIVE.get()
    seconds = bounded.left(BATCH_SECONDS)
    if state is not None and state.deadline is not None:
        seconds = min(seconds, state.deadline - time.monotonic())
    with repair_generation.marked(BATCH_STAGE) as together:
        if together:
            answers, unfinished, running = run_within(requests, seconds)
    if not together:
        answers, unfinished, running = run_within(requests, seconds,
                                                  stages=[repair_generation.stage(function) for _, function in pending])
    served = {}
    if unfinished:
        if state is not None:
            state.incomplete = True  # (nothing from here on is cached as a repair's whole answer)
        bounded.late(f"Repair batch on {context.get('name') or 'a function'} stopped at its deadline: "
                     f"{len(requests) - len(unfinished)} repairs answered, {len(unfinished)} not"
                     + (f"; still running: {', '.join(running[:16])}" if running else ''))
    for index, ((repair, function), answer) in enumerate(zip(pending, answers)):
        if index in unfinished:
            served[repair.module] = Served(function, [])  # (not run again one at a time)
            continue
        if not isinstance(answer, dict) or 'error' in answer or not isinstance(answer.get('children'), list):
            continue
        served[repair.module] = Served(function, [(child['family'], child['source']) for child in answer['children']])
    return served
