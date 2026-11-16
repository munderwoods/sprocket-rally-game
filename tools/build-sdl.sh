#!/bin/sh
# Builds the SDL2 version of the game (sprocket/sdlhost/sdl_main.cc): no engine window, no
# Vulkan, no kormake. It needs g++, SDL2's development files (libsdl2-dev) and the engine's
# source beside this project (../korvid, or $KORVID), of which it compiles core and math.
#
#   tools/build-sdl.sh            -> build/sdl/sprocket-rally/ : the program and its assets
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
K=${KORVID:-$ROOT/../korvid}
OUT=$ROOT/build/sdl
OBJ=$OUT/obj
PKG=$OUT/sprocket-rally
mkdir -p "$OBJ" "$PKG/assets/sprocket"
CXX=${CXX:-g++}
FLAGS="-std=c++20 -O2 -DNDEBUG -fno-exceptions -fno-rtti -fno-strict-aliasing -ffp-contract=off -fno-math-errno -w"
INC=""
for d in "$K"/modules/*/include; do INC="$INC -I$d"; done

# the engine's core and math, each as one unit (as the engine's own build makes them: their
# files lean on one another's includes), built again only when a source is newer
objs=""
for m in core math; do
    u=$OBJ/$m.unity.cc; o=$OBJ/$m.o
    : > "$u.new"
    for f in "$K"/modules/$m/src/*.cc "$K"/modules/$m/src/posix/*.cc; do [ -f "$f" ] && echo "#include \"$f\"" >> "$u.new"; done
    stale=1
    if [ -f "$o" ] && [ -f "$u" ] && cmp -s "$u" "$u.new"; then
        stale=0
        for f in "$K"/modules/$m/src/*.cc "$K"/modules/$m/src/*.h "$K"/modules/$m/src/posix/*.cc "$K"/modules/$m/include/korvid/$m/*.h; do [ -f "$f" ] && [ "$f" -nt "$o" ] && stale=1; done
    fi
    mv "$u.new" "$u"
    if [ $stale = 1 ]; then echo "  $m"; $CXX $FLAGS $INC -c "$u" -o "$o"; fi
    objs="$objs $o"
done

echo "  the game"
$CXX $FLAGS $INC $(sdl2-config --cflags) "$ROOT/sprocket/sdlhost/sdl_main.cc" "$K/modules/platform_hid/src/input.cc" $objs $(sdl2-config --libs) -lpthread -lm -o "$PKG/sprocket-rally"
cp "$ROOT/sprocket/assets/art.bin" "$ROOT/sprocket/assets/samples.bin" "$PKG/assets/sprocket/"
echo "built $PKG"
