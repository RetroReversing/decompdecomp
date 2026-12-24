"""Moved to `decomprepair.csource`, the standalone repair library; this name stays for the rest of the app
(both names are one module, so a patch through either is seen by both). `nonmatch` adds to it what the library's
Python can no longer be released with: NONMATCH wrappers and symbols spelled through a label macro."""

import sys

from decomprepair import csource

from . import nonmatch

nonmatch.install(csource)

# A thread importing this name while another still runs this file gets this module object: it reads the library's.
__getattr__ = csource.__getattribute__
sys.modules[__name__] = csource
