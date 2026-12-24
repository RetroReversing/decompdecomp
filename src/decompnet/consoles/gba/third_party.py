"""The third-party libraries GBA games link, as each names itself in the cartridge (app/third_party.py says what
finding one proves). Every pattern was written from lines found in cartridges of the user's own and checked on a
collection of them; the versions seen are in the comments. Sound engines nearly all: the console maker's music player
has a name of its own in the SDK's table (sdk_library.py).

Which functions are a library's is known for three: Krawall and Maxmod, whose source is published, and only for what of
it was written in assembly (third_party_signatures.tsv, made by tools/gba_third_party_signatures.py); and GAX, from
community decompilations (gax_signatures.tsv, made by tools/gba_gax_signatures.py).
"""

from __future__ import annotations

import re

from ...app.third_party import Marker

MARKERS = (
    # "GAX Sound Engine v2.01b (Jun 22 2001) (c) Shin'en Multimedia. Code: B.Wodok"; 1.99d to 3.05B, "3.03A-NJ" too
    Marker("GAX Sound Engine", "Shin'en Multimedia", "sound engine",
           re.compile(rb"GAX Sound Engine v?(?P<version>\d+\.\d+[\w-]*) \((?P<date>[A-Z][a-z]{2} [ \d]\d \d{4})\) "
                      rb"\xa9 Shin'en Multimedia")),
    # "$Id: Krawall $Date: 2003/09/01 06:51:01 $", later "$Id: Krawall $Id: version.h 8 2005-04-21 12:24:45Z seb $"
    Marker("Krawall", "Sebastian Kienzl", "module player",
           re.compile(rb"\$Id: Krawall \$(?:Date: |Id: version\.h \d+ )(?P<date>\d{4}[/-]\d\d[/-]\d\d) [ -#%-~]*\$")),
    # "LS_Play (C) Logik State 2003 www.LogikState.com", and GBAModPlay of 2002 and 2003
    Marker("LS_Play", "Logik State", "module player",
           re.compile(rb"(?P<name>LS_Play|GBAModPlay) \(C\) Logik State (?P<date>\d{4}) (?i:www\.LogikState\.com)")),
    # "Sonix Sound System for GBA v1.096 + GSM (c)2002-2003 Cosmigo GmbH"; 1.09c without the GSM decoder
    Marker("Sonix Sound System", "Cosmigo", "sound engine",
           re.compile(rb"Sonix Sound System for GBA v(?P<version>\d+\.\d+\w*(?: \+ GSM)?) \(c\)[\d-]+ Cosmigo GmbH")),
    # the header of the sound bank its tool makes (two counts, then this): the bank names the player, not a version
    Marker("Maxmod", "Mukunda Johnson", "sound system", re.compile(rb"\*maxmod\*"),
           "its sound bank is in the game, which has no version"),
)
