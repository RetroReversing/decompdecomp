# Widescreen (16:9)

Windows games: the resolution the game asks for and the projection it builds from it.

---

- Find where the display mode is chosen (a list of modes, `ChangeDisplaySettings`, the back buffer's width and
  height in the Direct3D present parameters, `SetDisplayMode` in DirectDraw) and where the projection is built
  (`D3DXMatrixPerspectiveFovLH` and its relatives, or the game's own code filling a matrix or a D3D viewport).
- Games of the 4:3 era often build the projection from a constant 1.3333 or from 640/480 whatever the mode is:
  compute the aspect from the real width and height instead.
- Keep the vertical field of view and widen the horizontal one. A game that fixes the horizontal field of view
  crops the top and bottom at 16:9: correct the vertical term.
- The HUD and menus are laid out for 640x480 or 800x600 coordinates and scaled: scale them by height and center
  them, or anchor the edge elements, where the 2D scale is set.
