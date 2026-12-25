/* What the native GBA port's parts share: runtime.c (the hardware layer), window.c (its window) and the tables the build
   writes (tables.c). */
#ifndef PORT_RUNTIME_H
#define PORT_RUNTIME_H
#include <stdint.h>

typedef uint32_t u32;
typedef uint64_t u64;

struct port_function { u32 address, size, rom; void *code; const char *name; };
struct port_field { u32 console, here, size, pointer; };
struct port_moved { u32 address, count, console_size, size, fields; const struct port_field *field; unsigned char *here; u32 defined; const char *name; };

extern const struct port_function port_functions[];
extern const u32 port_function_count;
extern const struct port_moved port_moved[];
extern const u32 port_moved_count;
struct port_irqs { u32 count, clears_all, slot[14], note[14]; unsigned char order[14]; };
extern const struct port_irqs port_irqs; /* count 0: the game's own C handles its interrupts */
void port_dispatch(void);
extern const u32 port_rom_crc; /* the ROM the tables were made from */
void port_main(void);

void port_swi(int number, u64 *r);
void port_missing(const char *name, void *from);
u64 port_rt___divsi3(u64 *r), port_rt___udivsi3(u64 *r), port_rt___modsi3(u64 *r), port_rt___umodsi3(u64 *r);
u64 port_rt_eeprom_read(u64 *r), port_rt_eeprom_write(u64 *r), port_rt_eeprom_verify(u64 *r);
u64 port_rt_memcpy(u64 *r), port_rt_memmove(u64 *r), port_rt_memset(u64 *r), port_rt_memcmp(u64 *r);
u64 port_rt_strcpy(u64 *r), port_rt_strcmp(u64 *r), port_rt_strlen(u64 *r), port_rt_strcat(u64 *r);

/* the window (window.c), on the program's first thread while the game runs on its own */
extern volatile u32 port_buttons;                  /* what the player holds, as KEYINPUT's bits */
void port_window_picture(const u32 *pixels, int stride);
void port_window_sound(const int16_t *samples, int count);
int port_window(const char *title);
#endif
