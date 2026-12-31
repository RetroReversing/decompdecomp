/* The options of the mods built into the game (docs/MODDING.md, "Options"): mod_options.c's side for the menus that
   show them (live.c's page, window/sdl.c's settings menu). Every call may come from any thread. */
#pragma once
#include <stddef.h>

int port_mod_options(void); /* how many there are; 0 without mods, and in every build but Play with mods */
/* One option for a menu: its mod's name, its own, and its value as shown. 0 when there is no such option. */
int port_mod_option(int i, char *mod, size_t mod_size, char *name, size_t name_size, char *value, size_t value_size);
void port_mod_option_step(int i, int direction);        /* the next (1) or previous (-1) value; a text has none */
int port_mod_option_choose(int i, const char *text);    /* a value as the file writes it; 0: not one it takes */
void port_mod_option_reset(int i);                      /* back to the mod's default */
char *port_mod_options_json(size_t *size);              /* the whole list, for a page; free() it */
