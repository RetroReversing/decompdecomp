/* The native GBA port's window (consoles/gba/native): SDL3 on the program's first thread, the game on its own. The sound paces the
   game: it waits while more than three frames of it are queued. */
#include "runtime.h"

#include <SDL3/SDL.h>
#include <stdio.h>
#include <string.h>

#define WIDTH 240
#define HEIGHT 160
#define RATE 65536
#define QUEUED (RATE / 60 * 3 * 4)

volatile u32 port_buttons;
static u32 picture[WIDTH * HEIGHT];
static SDL_Mutex *lock;
static SDL_AudioStream *stream;
static SDL_AtomicInt fast, silent;

void port_window_picture(const u32 *pixels, int stride) {
    SDL_LockMutex(lock);
    for (int y = 0; y < HEIGHT; y++) memcpy(picture + y * WIDTH, pixels + y * stride, WIDTH * 4);
    SDL_UnlockMutex(lock);
}

void port_window_sound(const int16_t *samples, int count) {
    static Uint64 next;
    if (SDL_GetAtomicInt(&fast)) { next = 0; return; }
    if (stream && SDL_PutAudioStreamData(stream, samples, count * 4)) {
        for (int i = 0; i < 100 && SDL_GetAudioStreamQueued(stream) > QUEUED; i++) SDL_DelayNS(1000000);
        return;
    }
    Uint64 now = SDL_GetTicksNS(), frame = 16742706; /* 280,896 cycles of 2^24 a second */
    next = next && next + frame > now ? next + frame : now;
    SDL_DelayNS(next - now);
}

static u32 held(SDL_Gamepad *pad) {
    static const struct { SDL_Scancode key; SDL_GamepadButton button; } map[10] = { /* KEYINPUT's order */
        {SDL_SCANCODE_X, SDL_GAMEPAD_BUTTON_EAST}, {SDL_SCANCODE_Z, SDL_GAMEPAD_BUTTON_SOUTH},
        {SDL_SCANCODE_BACKSPACE, SDL_GAMEPAD_BUTTON_BACK}, {SDL_SCANCODE_RETURN, SDL_GAMEPAD_BUTTON_START},
        {SDL_SCANCODE_RIGHT, SDL_GAMEPAD_BUTTON_DPAD_RIGHT}, {SDL_SCANCODE_LEFT, SDL_GAMEPAD_BUTTON_DPAD_LEFT},
        {SDL_SCANCODE_UP, SDL_GAMEPAD_BUTTON_DPAD_UP}, {SDL_SCANCODE_DOWN, SDL_GAMEPAD_BUTTON_DPAD_DOWN},
        {SDL_SCANCODE_S, SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER}, {SDL_SCANCODE_A, SDL_GAMEPAD_BUTTON_LEFT_SHOULDER}};
    const bool *keys = SDL_GetKeyboardState(NULL);
    u32 bits = 0;
    for (int i = 0; i < 10; i++)
        if (keys[map[i].key] || (pad && SDL_GetGamepadButton(pad, map[i].button))) bits |= 1u << i;
    if (pad) {
        int x = SDL_GetGamepadAxis(pad, SDL_GAMEPAD_AXIS_LEFTX), y = SDL_GetGamepadAxis(pad, SDL_GAMEPAD_AXIS_LEFTY);
        bits |= (x > 16000) << 4 | (x < -16000) << 5 | (y < -16000) << 6 | (y > 16000) << 7;
    }
    if ((bits & 0x30) == 0x30) bits &= ~0x30u; /* the console's pad can't press both */
    if ((bits & 0xC0) == 0xC0) bits &= ~0xC0u;
    return bits;
}

/* Called before the game's thread draws anything it must not lose: the lock is made by the loader. */
__attribute__((constructor)) static void prepare(void) { lock = SDL_CreateMutex(); }

int port_window(const char *title) {
    SDL_Window *window;
    SDL_Renderer *renderer;
    SDL_Gamepad *pad = NULL;
    if (!SDL_Init(SDL_INIT_VIDEO | SDL_INIT_GAMEPAD) || !SDL_CreateWindowAndRenderer(title, WIDTH * 4, HEIGHT * 4, SDL_WINDOW_RESIZABLE, &window, &renderer)) {
        printf("error the window didn't open: %s\n", SDL_GetError());
        return 1;
    }
    SDL_AudioSpec spec = {SDL_AUDIO_S16, 2, RATE};
    if (SDL_InitSubSystem(SDL_INIT_AUDIO) && (stream = SDL_OpenAudioDeviceStream(SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &spec, NULL, NULL)))
        SDL_ResumeAudioStreamDevice(stream);
    SDL_SetRenderLogicalPresentation(renderer, WIDTH, HEIGHT, SDL_LOGICAL_PRESENTATION_INTEGER_SCALE);
    SDL_SetRenderVSync(renderer, 1);
    SDL_Texture *texture = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_XBGR8888, SDL_TEXTUREACCESS_STREAMING, WIDTH, HEIGHT);
    SDL_SetTextureScaleMode(texture, SDL_SCALEMODE_NEAREST);
    for (;;) {
        SDL_Event event;
        while (SDL_PollEvent(&event)) {
            if (event.type == SDL_EVENT_QUIT) return 0;
            if (event.type == SDL_EVENT_GAMEPAD_ADDED && !pad) pad = SDL_OpenGamepad(event.gdevice.which);
            if (event.type == SDL_EVENT_GAMEPAD_REMOVED && pad && event.gdevice.which == SDL_GetGamepadID(pad)) { SDL_CloseGamepad(pad); pad = NULL; }
        }
        port_buttons = held(pad);
        SDL_SetAtomicInt(&fast, SDL_GetKeyboardState(NULL)[SDL_SCANCODE_TAB]);
        SDL_LockMutex(lock);
        SDL_UpdateTexture(texture, NULL, picture, WIDTH * 4);
        SDL_UnlockMutex(lock);
        SDL_SetRenderDrawColor(renderer, 0, 0, 0, 255);
        SDL_RenderClear(renderer);
        SDL_RenderTexture(renderer, texture, NULL, NULL);
        if (!SDL_RenderPresent(renderer)) SDL_Delay(16);
    }
}
