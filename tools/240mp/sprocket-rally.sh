#!/bin/sh
# Sprocket Rally on the TV, and the screen back when it is quit.
#
# Takeover mode, as for RetroArch and Moonlight: only one process can hold the display, and
# 240-MP has to let go first. The game here is its SDL build (~/games/sprocket,
# tools/build-sdl.sh): it draws its own picture on the CPU and SDL puts it straight on
# KMS/DRM, since the Pi 4's GPU cannot run the renderer the PC version uses.
#
# To leave: Esc at the title screen, or hold Start and Select together for a second.
#
# Everything below can be overridden from the environment.
set -eu

: "${DATA_ROOT:?is not set - run this from the 240-MP Scripts module}"

GAME=${SPROCKET_DIR:-$HOME/games/sprocket/build/sdl/sprocket-rally}

if [ ! -x "$GAME/sprocket-rally" ]; then
    echo "The game is not built: $GAME/sprocket-rally is missing." >&2
    echo "Build it with: cd ~/games/sprocket && tools/build-sdl.sh" >&2
    exit 1
fi
if [ ! -f "$GAME/assets/sprocket/art.bin" ]; then
    echo "The game's assets are missing from $GAME/assets." >&2
    exit 1
fi

# SDL picks a video backend at runtime and there is no desktop here for it to find; naming
# the KMS one saves it guessing.
export SDL_VIDEODRIVER=kmsdrm
# The composite output is 720x480 on a 4:3 tube, so its pixels are not square: fill the
# width rather than fitting a 4:3 box inside it.
export SPROCKET_STRETCH=${SPROCKET_STRETCH:-1}
# A tube hides its edges. Shrink the picture a little so the lap counter and the item box
# are not under the bezel; 0 fills the screen.
export SPROCKET_OVERSCAN=${SPROCKET_OVERSCAN:-6}

# A newer SDL, when one has been built beside the game (~/games/sdl3: SDL3 and sdl2-compat,
# which the SDL2 build runs on unchanged): Debian's SDL2 does not know the 2026 Steam
# Controller, so without it that pad is only a mouse and keyboard.
SDL_NEW=${SPROCKET_SDL_LIB:-$HOME/games/sdl3/lib}
if [ -f "$SDL_NEW/libSDL2-2.0.so.0" ] && [ -f "$SDL_NEW/libSDL3.so.0" ]; then
    export LD_LIBRARY_PATH="$SDL_NEW${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi

echo "Sprocket Rally: Esc at the title, or Start+Select held, to come back"
cd "$GAME"
exec ./sprocket-rally
