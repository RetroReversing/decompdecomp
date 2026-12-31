# 60 frames per second

Runs the game at 60 frames a second where it ran at 30 or fewer, without making it play faster.

---

## Goal

The game draws a new frame every display refresh (60 a second on an NTSC console, 50 on PAL) instead of every second
or third one. It plays at the same speed as before: movement, timers, physics, animation, music and the camera take
as long in real time as they did.

## What to find

1. Where a frame is paced: the place the main loop waits for the display before starting the next frame, and the
   number of refreshes it waits for. That number is the game's frame rate (2 refreshes a frame is 30 fps).
2. What moves by a fixed amount each frame: positions and speeds, timers and counters that tick once a frame,
   animation frame counters, particle lifetimes, camera smoothing, input repeat delays, fades.
3. Whether the game already has a frame time or "frames elapsed" value it scales by. A game that has one needs only
   the pacing changed and that value corrected.

## How to change it

- Change the pacing so one refresh is waited for, with a hook or a patch of the function that does the waiting.
- Keep the game's speed. Prefer the smallest change that does: if the game scales by a frame time value, set it for
  the new rate. If it does not, run the game's update step every second frame and draw every frame, or halve the
  per-frame amounts where they are applied. Say in the summary which of these was done.
- Make the rate an option of the mod (`write_mod_options`): an Enum with id `frame_rate`, choices `Original` and
  `60`, default `60`, read where the frame is paced. The two must play at the same speed; if the change can't be
  undone while the game runs, say in its description that it applies at the next start.
- Leave alone what is counted in real time already (the audio driver, anything timed by the console's clock).

## Done when

- The mod's checks pass and it builds.
- The summary lists what was changed, and names what still runs at the old rate or at double speed (cutscenes
  stepped by frame counts, menus, a physics step that could not be split), so the user knows what to ask for next.

## Notes

A game's logic is often tied to its frame rate in many places. A mod that changes the pacing alone and leaves the
game at double speed is not done: say so and give up on the spec rather than finish it that way.
