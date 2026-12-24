"""The settings gba-recomp v0.4 really has, chosen once per project in the Porting tab's "Port options" card and carried by
every export of the matched build (docs/PORTING.md, "GBA: export and options").

gba-recomp reads two files from the player's configuration folder: input.cfg (which key and which gamepad button press each
console button, the stick) and av.cfg (the screen it imitates, sound). `SPEC` lists the rows the card draws, with exactly
the words those files take (read from its crates input-config and screen). What it has no setting for is not offered:
window size (the window starts at 3x, can be resized, F11 is full screen), fast forward, rumble, where the save goes.

Play from the app is not touched: it uses the player's own gba-recomp settings.
"""
from __future__ import annotations

import json

from ....network import NetworkError

KEY = "gba-port-options:{}"
INTRO = ("gba-recomp's own settings for the exported game, chosen here once for this project: every export of the matched "
         "build carries them, and the player can change the screen and sound in the game's menu (Escape). Play in the app "
         "uses your own gba-recomp settings instead. None changes what the game computes.")
APPLIES = ["window", "app"]  # the exports (consoles/gba/matched/export.py)
BUTTONS = [("a", "Button A"), ("b", "Button B"), ("select", "Select"), ("start", "Start"), ("right", "Right"),
           ("left", "Left"), ("up", "Up"), ("down", "Down"), ("r", "Button R"), ("l", "Button L")]
# gba-recomp's own defaults (input-config), so a project that changes nothing plays as its own gba-recomp would
KEY_DEFAULTS = ["Z", "X", "RightShift", "Enter", "Right", "Left", "Up", "Down", "S", "A"]
PAD_DEFAULTS = ["East", "South", "Select", "Start", "DPadRight", "DPadLeft", "DPadUp", "DPadDown", "RightTrigger",
                "LeftTrigger"]
KEYS = ([chr(c) for c in range(ord("A"), ord("Z") + 1)] + [str(n) for n in range(10)]
        + ["Up", "Down", "Left", "Right", "Enter", "Space", "Tab", "Backspace", "LeftShift", "RightShift"])
PAD_NAMES = {"South": "Bottom face button", "East": "Right face button", "West": "Left face button",
             "North": "Top face button", "LeftTrigger": "Left shoulder", "RightTrigger": "Right shoulder",
             "LeftTrigger2": "Left trigger", "RightTrigger2": "Right trigger", "Select": "Select", "Start": "Start",
             "LeftThumb": "Left stick press", "RightThumb": "Right stick press", "DPadUp": "D-pad up",
             "DPadDown": "D-pad down", "DPadLeft": "D-pad left", "DPadRight": "D-pad right"}


def _row(key, label, section, names: dict, default: str, hint: str) -> dict:
    return {"key": key, "label": label, "section": section, "values": list(names), "names": names, "default": default,
            "hint": hint, "applies": APPLIES}


SPEC = [
    _row("screen", "Screen", "Video", {"frontlit": "Front-lit (gba-recomp's own default)", "raw": "Raw colours",
                                       "unlit": "Unlit", "backlit": "Back-lit", "classic": "Classic"}, "frontlit",
         "Which Game Boy Advance screen the colours imitate."),
    _row("darken", "Darkness", "Video", {"auto": "As the screen chosen", "0": "None", "0.25": "A little",
                                         "0.5": "Half", "1": "Full"}, "auto",
         "How dark a reflective screen looks."),
    _row("response", "Motion response", "Video", {"smart": "Smart (gba-recomp's own default)", "off": "Off",
                                                   "simple": "Simple blend", "persistence": "Persistence"}, "smart",
         "How pixels linger between frames, as the console's screen did."),
    _row("grid", "Pixel grid", "Video", {"auto": "As the screen chosen", "0": "None", "0.25": "Faint", "0.5": "Half",
                                         "1": "Full"}, "auto", "A grid between the pixels."),
    _row("gamut", "Display colours", "Video", {"auto": "Detect", "srgb": "sRGB", "display-p3": "Display P3"}, "auto",
         "The colour space of the display."),
    _row("vsync", "Vertical sync", "Video", {"false": "Off", "true": "On"}, "false",
         "Wait for the display before showing each picture. The game's speed follows the sound either way."),
    _row("enhanced_audio", "Enhanced sound", "Sound", {"false": "Off (as the console)", "true": "On"}, "false",
         "gba-recomp's cleaner resampling of the sound."),
    _row("device", "Gamepad", "Controls", {"gamepad": "Keyboard and gamepad", "keyboard": "Keyboard only"}, "gamepad",
         "The keyboard always works; a gamepad is added to it."),
    _row("dpad_source", "D-pad from", "Controls", {"both": "D-pad and left stick", "dpad": "D-pad only",
                                                   "leftstick": "Left stick and D-pad bindings",
                                                   "rightstick": "Right stick and D-pad bindings"}, "both",
         "Which stick also moves the D-pad."),
    _row("stick_deadzone", "Stick dead zone", "Controls", {"0.25": "Small (0.25)", "0.50": "Half (0.50)",
                                                           "0.75": "Large (0.75)"}, "0.50",
         "How far a stick must move to count."),
    *[_row(f"key_{b}", f"{label}: key", "Controls", {k: k for k in KEYS}, key, "The keyboard key for this button.")
      for (b, label), key in zip(BUTTONS, KEY_DEFAULTS)],
    *[_row(f"pad_{b}", f"{label}: gamepad", "Controls", PAD_NAMES, pad, "The gamepad button for this console button.")
      for (b, label), pad in zip(BUTTONS, PAD_DEFAULTS)],
]
BY_KEY = {row["key"]: row for row in SPEC}


def card() -> list[dict]:
    return [dict(row) for row in SPEC]


def normalize(value) -> dict:
    """The record checked: a value that isn't one of its row's is an error; unknown keys are dropped."""
    out = {row["key"]: row["default"] for row in SPEC}
    if value is None:
        return out
    if not isinstance(value, dict):
        raise NetworkError("Port options are a set of choices from the Porting tab's Port options card.")
    for key, choice in value.items():
        row = BY_KEY.get(key)
        if row is None:
            continue
        if choice not in row["values"]:
            raise NetworkError(f"{row['label']}: choose one of {', '.join(row['values'])}.")
        out[key] = choice
    return out


def read(net, slug: str) -> dict:
    project = net.project_row(slug, sync=False)
    row = net.project_store(project["id"]).one("SELECT value FROM settings WHERE key=?", KEY.format(project["id"]))
    try:
        return normalize(json.loads(row["value"])) if row else normalize(None)
    except (ValueError, NetworkError):
        return normalize(None)


def save(net, slug: str, value) -> dict:
    clean = normalize(value)
    project = net.project_row(slug, sync=False)
    with net.project_store(project["id"]).tx() as db:
        db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (KEY.format(project["id"]), json.dumps(clean)))
    return clean


def input_cfg(options: dict | None) -> str:
    """gba-recomp's input.cfg (input-config's serialize)."""
    o = normalize(options)
    lines = [f"device = {o['device']}", "gamepad_name = ", f"dpad_source = {o['dpad_source']}",
             f"stick_deadzone = {o['stick_deadzone']}"]
    lines += [f"key.{b} = {o[f'key_{b}']}" for b, _ in BUTTONS]
    lines += [f"pad.{b} = {o[f'pad_{b}']}" for b, _ in BUTTONS]
    return "\n".join(lines) + "\n"


def av_cfg(options: dict | None) -> str:
    """gba-recomp's av.cfg."""
    o = normalize(options)
    return "".join(f"{name} = {o[key]}\n" for name, key in (
        ("audio.enhanced", "enhanced_audio"), ("video.screen", "screen"), ("video.darken", "darken"),
        ("video.response", "response"), ("video.grid", "grid"), ("video.gamut", "gamut"), ("video.vsync", "vsync")))
