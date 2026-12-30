"""A bound on the repair library's native calls, which nothing in Python can interrupt.

The call runs on a thread of its own (ctypes releases the interpreter lock) and the caller waits for it only so long.
One module can run for minutes on a very large function (over eight on a 246,000-character one), and a caller that waited
for it lost everything it had: a proposal worker was stopped with its whole batch's answers inside. A call given up on
goes on in its thread until it ends; a proposal worker that left one behind is closed by the app (`ABANDONED`)."""
import contextvars
import logging
import os
import threading
import time

log = logging.getLogger('decompdecomp')
SECONDS = float(os.environ.get('DECOMP_REPAIR_FAMILY_SECONDS') or 120)  # one repair's share, as repair_generation's cap
BY = contextvars.ContextVar('repair_deadline', default=None)  # time.monotonic() by which the request should answer
ABANDONED = threading.Event()  # a call was left running in this process since `clear`
_LATE: list[str] = []


def clear():
    ABANDONED.clear()
    _LATE.clear()


def left(cap=None):
    """The seconds a native call starting now may take: `cap`, or less when the request's deadline is nearer."""
    cap = SECONDS if cap is None else cap
    by = BY.get()
    return cap if by is None else min(cap, by - time.monotonic())


def late(message):
    """Log that a deadline cost proposals, and keep it for a proposal worker's answer (its own log is not shown)."""
    log.warning('%s', message)
    if len(_LATE) < 20:
        _LATE.append(message)


def taken():
    out = list(_LATE)
    _LATE.clear()
    return out


def run(function, seconds):
    """(True, function()) when it ends within `seconds`, else (False, None) with the call left running. What it raises is
    raised here. An interrupt of the wait (the family timer's SIGALRM) leaves the call running too."""
    done = threading.Event()
    box = []

    def work():
        try:
            box.append((True, function()))
        except BaseException as error:  # noqa: BLE001 (handed to the caller)
            box.append((False, error))
        done.set()

    threading.Thread(target=work, daemon=True, name='repair-native').start()
    try:
        finished = done.wait(max(0, seconds))
    except BaseException:
        ABANDONED.set()
        raise
    if not finished:
        ABANDONED.set()
        return False, None
    ok, value = box[0]
    if not ok:
        raise value
    return True, value
