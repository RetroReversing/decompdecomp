"""Stand-ins for the SDK's and the sound libraries' functions that no project has C for, by the name their bytes prove
(sdk_library.identify): the port supplies them (runtime.c) in place of the game's own.

Written from public hardware documentation (GBATEK) and from what the callers pass and take, never from the libraries' source
or a decompilation of them.

- **Sound** (the SDK's music player and GAX): **silent**. Nothing is mixed and no channel is started, so a game that waits for a
  tune to end by asking its player waits for ever.
- **EEPROM saves**: the chip's eight-byte blocks, read and written in the cartridge's save as the chip would hold them.
"""
from __future__ import annotations

# name -> (the runtime's function, or None: it does nothing and returns 0; what to say)
_SILENT = (None, "silent: the port has no sound mixer for it")
_EEPROM_QUIET = (None, "does nothing: the port's save needs no setting up and no timer")

STAND_INS: dict[str, tuple[str | None, str]] = {
    **{name: _SILENT for name in (
        "GAX2_estimate", "GAX2_new", "GAX2_new_fx", "GAX2_init", "GAX2_init_soundhw", "GAX2_jingle", "GAX_irq", "GAX_play",
        "GAX_fx", "GAX_fx_ex", "GAX_fx_note", "GAX_fx_status", "GAX_stop", "GAX_stop_fx", "GAX_pause", "GAX_resume",
        "GAX_set_fx_volume", "GAX_set_music_volume", "GaxResetSoundHardware", "GaxStopDma",
        "m4aSoundInit", "m4aSoundMain", "m4aSongNumStart", "m4aSongNumStartOrChange", "m4aSongNumStartOrContinue",
        "m4aSongNumStop", "m4aSongNumContinue", "m4aMPlayAllStop", "m4aMPlayAllContinue", "m4aMPlayContinue",
        "m4aMPlayFadeOut", "m4aMPlayImmInit", "SoundMain", "SoundMainRAM", "SoundInit_rev01", "SoundVSync_rev01",
        "SoundVSyncOff_rev01", "SoundVSyncOn_rev01", "SoundMode_rev01", "SoundClear_rev01", "SoundChannelClear",
        "SoundDriverInit", "SoundDriverMain", "SoundDriverMode", "SoundDriverVSync", "SoundDriverVSyncOff",
        "SoundDriverVSyncOn", "MPlayMain_rev01", "MPlayOpen_rev01", "MPlayStart_rev01", "MPlayStop_rev01", "MPlayContinue",
        "MPlayFadeOut", "MPlayTempoControl", "MPlayVolumeControl", "MPlayPitchControl", "MPlayPanpotControl",
        "MPlayModDepthSet", "MPlayLFOSpeedSet", "MPlayExtender")},
    **{name: _EEPROM_QUIET for name in ("IdentifyEeprom", "SetEepromTimerIntr", "StartEepromTimer", "StopEepromTimer",
                                        "EepromTimerIntr")},
    "ReadEepromDword": ("eeprom_read", "reads the block from the cartridge's save"),
    "ProgramEepromDword": ("eeprom_write", "writes the block to the cartridge's save"),
    "VerifyEepromDword": ("eeprom_verify", "compares the block with the cartridge's save"),
}
