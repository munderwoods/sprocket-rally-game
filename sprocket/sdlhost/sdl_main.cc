// Sprocket Rally without the engine's window and renderer: an SDL2 host.
//
// The game draws its whole picture on the CPU into a small framebuffer, and its sound is
// its own synthesiser, so all a host has to do is show that framebuffer, play that sound and
// hand over the keys and pads. The engine's host does it through a Vulkan renderer that
// wants features some GPUs do not have (a Raspberry Pi 4's is one); this one asks only for
// what SDL2 can do anywhere, including straight to the display with no desktop (KMS/DRM),
// which is how it runs on a Pi beside a media player.
//
// Built by tools/build-sdl.sh as one unit with the game's own sources (below), against the
// engine's core and math only.
//
//   SPROCKET_ASSETS    the asset folder (default: assets/ beside the program)
//   SPROCKET_WINDOW    WxH: a window that size instead of the whole screen (for a desktop)
//   SPROCKET_STRETCH   1: fill the screen's width whatever its pixel shape (a 4:3 tube driven
//                      at 720x480 has pixels that are not square)
//   SPROCKET_OVERSCAN  percent to shrink the picture by, for a tube that hides its edges
//   SPROCKET_AUDIO     the sound buffer in sample frames (default 2048: 64 ms at 32 kHz). A small
//                      one is quicker to the ear but runs dry on a slow machine, which crackles
//   SPROCKET_SECONDS   leave by itself after that long (for trying it out unattended)
// On leaving it says how it ran: ticks, frames, and the longest tick.
//
// Leaving: Esc at the title screen, or Start and Back held together for a second.
#define SPROCKET_SDL 1
#include "../src/art.cc"
#include "../src/game.cc"
#include "../src/hud.cc"
#include "../src/menu.cc"
#include "../src/race.cc"
#include "../src/render.cc"
#include "../src/snes_audio.cc"
#include "../src/track.cc"
#include <SDL2/SDL.h>

namespace kv {
// The engine's names for its keys (the controls screen shows them). The engine's own table is
// in its input module, which this build does not have; the order is the Key enum's.
const char* key_name(Key k) {
    static const char* const names[] = {
        "Unknown",
        "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M",
        "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z",
        "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
        "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12",
        "Escape", "Space", "Enter", "Tab", "Backspace",
        "Left", "Right", "Up", "Down",
        "LShift", "RShift", "LCtrl", "RCtrl", "LAlt", "RAlt",
        "LGui", "RGui",
    };
    const u32 i = (u32)k;
    return i < sizeof names / sizeof names[0] ? names[i] : "Key";
}
} // namespace kv

namespace sr {
// what the engine's build asks the window for; here there is one screen and no window
int  display_count(void*) { return 1; }
void display_apply(void*, int, int) {}
void display_set_icon(void*) {}
bool pad_is_keyboard(void*) { return false; }
const char* pad_name(void* pad) {
    const char* name = pad ? SDL_GameControllerName((SDL_GameController*)pad) : nullptr;
    return name ? name : "GAMEPAD";
}
} // namespace sr

namespace {
using namespace kv;

Key key_of(SDL_Scancode sc) {
    if (sc >= SDL_SCANCODE_A && sc <= SDL_SCANCODE_Z) return (Key)((u32)Key::A + (u32)(sc - SDL_SCANCODE_A));
    if (sc >= SDL_SCANCODE_1 && sc <= SDL_SCANCODE_9) return (Key)((u32)Key::Num1 + (u32)(sc - SDL_SCANCODE_1));
    if (sc >= SDL_SCANCODE_F1 && sc <= SDL_SCANCODE_F12) return (Key)((u32)Key::F1 + (u32)(sc - SDL_SCANCODE_F1));
    switch (sc) {
    case SDL_SCANCODE_0: return Key::Num0;
    case SDL_SCANCODE_ESCAPE: return Key::Escape;
    case SDL_SCANCODE_SPACE: return Key::Space;
    case SDL_SCANCODE_RETURN: case SDL_SCANCODE_KP_ENTER: return Key::Enter;
    case SDL_SCANCODE_TAB: return Key::Tab;
    case SDL_SCANCODE_BACKSPACE: return Key::Backspace;
    case SDL_SCANCODE_LEFT: return Key::Left;
    case SDL_SCANCODE_RIGHT: return Key::Right;
    case SDL_SCANCODE_UP: return Key::Up;
    case SDL_SCANCODE_DOWN: return Key::Down;
    case SDL_SCANCODE_LSHIFT: return Key::LShift;
    case SDL_SCANCODE_RSHIFT: return Key::RShift;
    case SDL_SCANCODE_LCTRL: return Key::LCtrl;
    case SDL_SCANCODE_RCTRL: return Key::RCtrl;
    case SDL_SCANCODE_LALT: return Key::LAlt;
    case SDL_SCANCODE_RALT: return Key::RAlt;
    case SDL_SCANCODE_LGUI: return Key::LGui;
    case SDL_SCANCODE_RGUI: return Key::RGui;
    default: return Key::Unknown;
    }
}

int button_of(u8 b) {
    switch (b) {
    case SDL_CONTROLLER_BUTTON_A: return (int)PadButton::South;
    case SDL_CONTROLLER_BUTTON_B: return (int)PadButton::East;
    case SDL_CONTROLLER_BUTTON_X: return (int)PadButton::West;
    case SDL_CONTROLLER_BUTTON_Y: return (int)PadButton::North;
    case SDL_CONTROLLER_BUTTON_BACK: return (int)PadButton::Back;
    case SDL_CONTROLLER_BUTTON_GUIDE: return (int)PadButton::Guide;
    case SDL_CONTROLLER_BUTTON_START: return (int)PadButton::Start;
    case SDL_CONTROLLER_BUTTON_LEFTSTICK: return (int)PadButton::LStick;
    case SDL_CONTROLLER_BUTTON_RIGHTSTICK: return (int)PadButton::RStick;
    case SDL_CONTROLLER_BUTTON_LEFTSHOULDER: return (int)PadButton::LShoulder;
    case SDL_CONTROLLER_BUTTON_RIGHTSHOULDER: return (int)PadButton::RShoulder;
    case SDL_CONTROLLER_BUTTON_DPAD_UP: return (int)PadButton::DpadUp;
    case SDL_CONTROLLER_BUTTON_DPAD_DOWN: return (int)PadButton::DpadDown;
    case SDL_CONTROLLER_BUTTON_DPAD_LEFT: return (int)PadButton::DpadLeft;
    case SDL_CONTROLLER_BUTTON_DPAD_RIGHT: return (int)PadButton::DpadRight;
    default: return -1;
    }
}

struct Host {
    Input  in;
    bool   hit[(u32)Key::Count] = {};      // presses since the last tick
    u32    hit_pad = 0, hit_pads[KV_MAX_GAMEPADS] = {};
    SDL_GameController* pads[KV_MAX_GAMEPADS] = {};
    SDL_JoystickID      pad_ids[KV_MAX_GAMEPADS] = {};
};

int pad_slot(const Host& h, SDL_JoystickID id) {
    for (u32 i = 0; i < KV_MAX_GAMEPADS; ++i) if (h.pads[i] && h.pad_ids[i] == id) return (int)i;
    return -1;
}

f32 stick(i16 v) {
    f32 f = (f32)v / 32767.0f;
    if (f < -1.0f) f = -1.0f;
    return (f > -KV_PAD_DEAD_ZONE && f < KV_PAD_DEAD_ZONE) ? 0.0f : f;
}

// (how long the synthesiser takes, for the report on leaving: the audio thread adds these up)
static SDL_atomic_t s_audio_us, s_audio_frames, s_audio_worst_us;
void audio_fill(void*, Uint8* stream, int len) {
    const Uint64 t0 = SDL_GetPerformanceCounter();
    const u32 frames = (u32)len / (2 * sizeof(f32));
    sr::snd_sdl_fill((f32*)(void*)stream, frames);
    const int us = (int)((SDL_GetPerformanceCounter() - t0) * 1000000 / SDL_GetPerformanceFrequency());
    SDL_AtomicAdd(&s_audio_us, us);
    SDL_AtomicAdd(&s_audio_frames, (int)frames);
    if (us > SDL_AtomicGet(&s_audio_worst_us)) SDL_AtomicSet(&s_audio_worst_us, us);
}

} // namespace

int main(int, char**) {
    using namespace kv;
    SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, "0");
    SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS, "1");
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMECONTROLLER | SDL_INIT_EVENTS) != 0) { fprintf(stderr, "sprocket: SDL_Init: %s\n", SDL_GetError()); return 1; }

    Game* g = sdl_game_start();
    if (!g) { fprintf(stderr, "sprocket: the assets could not be loaded (SPROCKET_ASSETS, or assets/ beside the program)\n"); SDL_Quit(); return 1; }

    int ww = 0, wh = 0;
    Uint32 flags = SDL_WINDOW_FULLSCREEN_DESKTOP;
    if (const char* win = getenv("SPROCKET_WINDOW")) { if (sscanf(win, "%dx%d", &ww, &wh) == 2 && ww > 0 && wh > 0) flags = 0; }
    SDL_Window* window = SDL_CreateWindow("Sprocket Rally", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, ww ? ww : 640, wh ? wh : 480, flags);
    if (!window) { fprintf(stderr, "sprocket: no window: %s\n", SDL_GetError()); SDL_Quit(); return 1; }
    SDL_Renderer* ren = SDL_CreateRenderer(window, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC | SDL_RENDERER_TARGETTEXTURE);
    if (!ren) ren = SDL_CreateRenderer(window, -1, SDL_RENDERER_SOFTWARE);
    if (!ren) { fprintf(stderr, "sprocket: no renderer: %s\n", SDL_GetError()); SDL_Quit(); return 1; }
    SDL_ShowCursor(SDL_DISABLE);
    SDL_RendererInfo info;
    SDL_GetRendererInfo(ren, &info);
    SDL_GetRendererOutputSize(ren, &ww, &wh);
    fprintf(stderr, "sprocket: video '%s', renderer '%s', %dx%d\n", SDL_GetCurrentVideoDriver(), info.name, ww, wh);
    // black at once, and twice (a flipping display has two buffers): whatever was on the screen
    // before, or nothing in particular, is otherwise what shows until the first picture is ready
    for (int i = 0; i < 2; ++i) { SDL_SetRenderDrawColor(ren, 0, 0, 0, 255); SDL_RenderClear(ren); SDL_RenderPresent(ren); }

    // the game's picture, as it is; and a copy scaled by whole numbers with hard edges, which
    // is then fitted to the screen smoothly: no column or row of game pixels comes out wider
    // than its neighbours, which on a tube shows as a shimmer when the picture scrolls
    SDL_Texture* frame = SDL_CreateTexture(ren, SDL_PIXELFORMAT_ABGR8888, SDL_TEXTUREACCESS_STREAMING, sr::FB_MAXW, sr::FB_H);
    SDL_Texture* big = nullptr;
    int big_kx = 0, big_ky = 0;

    SDL_AudioSpec want{}, got{};
    int audio_frames = getenv("SPROCKET_AUDIO") ? atoi(getenv("SPROCKET_AUDIO")) : 2048;
    if (audio_frames < 256) audio_frames = 256;
    if (audio_frames > 8192) audio_frames = 8192;
    want.freq = sr::snd_sdl_rate(); want.format = AUDIO_F32SYS; want.channels = 2; want.samples = (Uint16)audio_frames; want.callback = audio_fill;
    sr::snd_sdl_start();
    SDL_AudioDeviceID audio = SDL_OpenAudioDevice(nullptr, 0, &want, &got, 0);
    if (audio) { SDL_PauseAudioDevice(audio, 0); fprintf(stderr, "sprocket: audio '%s', %d Hz, %d frames a buffer\n", SDL_GetCurrentAudioDriver(), got.freq, (int)got.samples); }
    else fprintf(stderr, "sprocket: no audio device (%s): running silent\n", SDL_GetError());

    static Host h;
    const bool stretch = getenv("SPROCKET_STRETCH") && atoi(getenv("SPROCKET_STRETCH")) != 0;
    const f32 overscan = getenv("SPROCKET_OVERSCAN") ? (f32)atof(getenv("SPROCKET_OVERSCAN")) / 100.0f : 0.0f;
    const f64 step = 1.0 / 60.0;
    f64 acc = 0;
    Uint64 last = SDL_GetPerformanceCounter();
    f32 leave_held = 0;
    bool running = true;
    const f64 run_for = getenv("SPROCKET_SECONDS") ? atof(getenv("SPROCKET_SECONDS")) : 0.0;
    const Uint64 began = last;
    u32 n_ticks = 0, n_frames = 0;
    f64 worst_tick = 0, tick_time = 0;
    while (running) {
        SDL_Event ev;
        while (SDL_PollEvent(&ev)) {
            switch (ev.type) {
            case SDL_QUIT: running = false; break;
            case SDL_KEYDOWN: {
                Key k = key_of(ev.key.keysym.scancode);
                if (k != Key::Unknown) { h.in.sampled.set(k, true); if (!ev.key.repeat) h.hit[(u32)k] = true; }
            } break;
            case SDL_KEYUP: { Key k = key_of(ev.key.keysym.scancode); if (k != Key::Unknown) h.in.sampled.set(k, false); } break;
            case SDL_CONTROLLERDEVICEADDED: {
                SDL_GameController* c = SDL_GameControllerOpen(ev.cdevice.which);
                if (!c) break;
                SDL_JoystickID id = SDL_JoystickInstanceID(SDL_GameControllerGetJoystick(c));
                if (pad_slot(h, id) >= 0) { SDL_GameControllerClose(c); break; }
                int slot = -1;
                for (u32 i = 0; i < KV_MAX_GAMEPADS && slot < 0; ++i) if (!h.pads[i]) slot = (int)i;
                if (slot < 0) { SDL_GameControllerClose(c); break; }
                h.pads[slot] = c; h.pad_ids[slot] = id;
                GamepadState& p = h.in.sampled.pads[slot];
                p = GamepadState{}; p.connected = true; p.id = (u32)id; p.native = c;
                fprintf(stderr, "sprocket: pad %d: %s\n", slot + 1, sr::pad_name(c));
            } break;
            case SDL_CONTROLLERDEVICEREMOVED: {
                int slot = pad_slot(h, ev.cdevice.which);
                if (slot < 0) break;
                SDL_GameControllerClose(h.pads[slot]);
                h.pads[slot] = nullptr;
                h.in.sampled.pads[slot] = GamepadState{};
            } break;
            case SDL_CONTROLLERBUTTONDOWN: case SDL_CONTROLLERBUTTONUP: {
                int slot = pad_slot(h, ev.cbutton.which), b = button_of(ev.cbutton.button);
                if (slot < 0 || b < 0) break;
                bool down = ev.type == SDL_CONTROLLERBUTTONDOWN;
                h.in.sampled.pads[slot].set((PadButton)b, down);
                if (down) { h.hit_pad |= 1u << b; h.hit_pads[slot] |= 1u << b; }
            } break;
            case SDL_CONTROLLERAXISMOTION: {
                int slot = pad_slot(h, ev.caxis.which);
                if (slot < 0) break;
                GamepadState& p = h.in.sampled.pads[slot];
                switch (ev.caxis.axis) {
                case SDL_CONTROLLER_AXIS_LEFTX: p.axes[(u32)PadAxis::LeftX] = stick(ev.caxis.value); break;
                case SDL_CONTROLLER_AXIS_LEFTY: p.axes[(u32)PadAxis::LeftY] = stick(ev.caxis.value); break;
                case SDL_CONTROLLER_AXIS_RIGHTX: p.axes[(u32)PadAxis::RightX] = stick(ev.caxis.value); break;
                case SDL_CONTROLLER_AXIS_RIGHTY: p.axes[(u32)PadAxis::RightY] = stick(ev.caxis.value); break;
                case SDL_CONTROLLER_AXIS_TRIGGERLEFT: p.axes[(u32)PadAxis::LeftTrigger] = (f32)ev.caxis.value / 32767.0f; break;
                case SDL_CONTROLLER_AXIS_TRIGGERRIGHT: p.axes[(u32)PadAxis::RightTrigger] = (f32)ev.caxis.value / 32767.0f; break;
                default: break;
                }
            } break;
            default: break;
            }
        }

        Uint64 now = SDL_GetPerformanceCounter();
        f64 dt = (f64)(now - last) / (f64)SDL_GetPerformanceFrequency();
        last = now;
        if (dt > 0.1) dt = 0.1; // a stall (a track being built) is not caught up tick for tick
        acc += dt;
        SDL_GetRendererOutputSize(ren, &ww, &wh);
        int ticks = 0;
        while (acc >= step && ticks < 4) {
            acc -= step; ++ticks;
            for (u32 i = 0; i < (u32)Key::Count; ++i) g->hit[i] = h.hit[i];
            g->hit_pad = h.hit_pad;
            for (u32 i = 0; i < KV_MAX_GAMEPADS; ++i) g->hit_pads[i] = h.hit_pads[i];
            memset(h.hit, 0, sizeof h.hit); h.hit_pad = 0; memset(h.hit_pads, 0, sizeof h.hit_pads);
            const Uint64 t0 = SDL_GetPerformanceCounter();
            sprocket_tick_sdl(*g, &h.in, (f32)step, ww, wh);
            const f64 took = (f64)(SDL_GetPerformanceCounter() - t0) / (f64)SDL_GetPerformanceFrequency();
            ++n_ticks; tick_time += took;
            if (took > worst_tick && g->state != State::Boot) worst_tick = took; // (loading is slow on purpose)
            if (took > 0.05) { acc = 0; break; } // a tick that built a track: carry on from here, do not hurry to catch up
            // Start and Back held together for a second: out, from anywhere, with only a pad in hand
            bool both = false;
            for (u32 i = 0; i < KV_MAX_GAMEPADS; ++i) { const GamepadState& p = h.in.sampled.pads[i]; if (p.connected && p.down(PadButton::Start) && p.down(PadButton::Back)) both = true; }
            leave_held = both ? leave_held + (f32)step : 0.0f;
            if (g->quit || leave_held >= 1.0f) running = false;
        }
        if (ticks == 4) acc = 0;

        if (g->frame_dirty) {
            g->frame_dirty = false;
            const sr::Frame& f = g->frame;
            // where it goes: the shape the game asked for, or the whole width; a whole number of
            // screen lines to each of the game's when that costs little of the height
            f32 dw = g->show_w, dh = g->show_h;
            if (stretch) { dw = (f32)ww; dh = (f32)wh; }
            dw *= 1.0f - overscan; dh *= 1.0f - overscan;
            int ky = (int)(dh / (f32)f.h);
            if (ky >= 1 && dh - (f32)(ky * f.h) < dh * 0.2f) dh = (f32)(ky * f.h); else ky = (int)(dh / (f32)f.h + 0.999f);
            if (ky < 1) ky = 1;
            int kx = (int)(dw / (f32)f.w + 0.999f);
            if (kx < 1) kx = 1;
            SDL_Rect src{0, 0, f.w, f.h};
            SDL_UpdateTexture(frame, &src, f.px, f.w * 4);
            if (!big || big_kx != kx * f.w || big_ky != ky * f.h) {
                if (big) SDL_DestroyTexture(big);
                big_kx = kx * f.w; big_ky = ky * f.h;
                big = SDL_CreateTexture(ren, SDL_PIXELFORMAT_ABGR8888, SDL_TEXTUREACCESS_TARGET, big_kx, big_ky);
                if (big) SDL_SetTextureScaleMode(big, SDL_ScaleModeLinear);
            }
            SDL_Rect dst{(int)(((f32)ww - dw) * 0.5f), (int)(((f32)wh - dh) * 0.5f), (int)dw, (int)dh};
            if (big && SDL_SetRenderTarget(ren, big) == 0) {
                SDL_RenderCopy(ren, frame, &src, nullptr);
                SDL_SetRenderTarget(ren, nullptr);
                SDL_SetRenderDrawColor(ren, 0, 0, 0, 255);
                SDL_RenderClear(ren);
                SDL_RenderCopy(ren, big, nullptr, &dst);
            } else {
                SDL_SetRenderDrawColor(ren, 0, 0, 0, 255);
                SDL_RenderClear(ren);
                SDL_RenderCopy(ren, frame, &src, &dst);
            }
            SDL_RenderPresent(ren); // (waits for the display's next frame)
            ++n_frames;
        } else SDL_Delay(1);
        if (run_for > 0 && (f64)(SDL_GetPerformanceCounter() - began) / (f64)SDL_GetPerformanceFrequency() >= run_for) running = false;
    }
    {
        const f64 secs = (f64)(SDL_GetPerformanceCounter() - began) / (f64)SDL_GetPerformanceFrequency();
        fprintf(stderr, "sprocket: %.1f s: %u ticks (%.1f a second, %.2f ms each, longest %.1f ms), %u frames (%.1f a second)\n",
                secs, n_ticks, (f64)n_ticks / secs, n_ticks ? tick_time * 1000.0 / (f64)n_ticks : 0.0, worst_tick * 1000.0, n_frames, (f64)n_frames / secs);
        const int af = SDL_AtomicGet(&s_audio_frames);
        if (af > 0) fprintf(stderr, "sprocket: sound: %.1f ms of work for each second of it, the slowest buffer %.1f ms\n",
                            (f64)SDL_AtomicGet(&s_audio_us) / 1000.0 / ((f64)af / (f64)sr::snd_sdl_rate()), (f64)SDL_AtomicGet(&s_audio_worst_us) / 1000.0);
    }

    if (audio) SDL_CloseAudioDevice(audio);
    sdl_game_stop(g);
    for (SDL_GameController* c : h.pads) if (c) SDL_GameControllerClose(c);
    if (big) SDL_DestroyTexture(big);
    SDL_DestroyTexture(frame);
    SDL_DestroyRenderer(ren);
    SDL_DestroyWindow(window);
    SDL_Quit();
    return 0;
}
