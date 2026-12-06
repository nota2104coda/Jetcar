#!/bin/bash
# Creates the Python environment for the MuJoCo simulator (package jetcar_mujoco).
# Safe to re-run. Called from setup-env.sh; can also be run on its own.
#
# The venv lives outside the repo, so moving the repo can't break it, and uses
# --system-site-packages so it shares ROS 2's rclpy and the system numpy (1.26 on Ubuntu 24.04).
# numpy is pinned to the system version so pip can't replace the numpy that ROS was built against.
set -e

VENV_DIR="${JETCAR_MUJOCO_VENV:-$HOME/.venvs/jetcar-mujoco}"
SYS_NUMPY=$(/usr/bin/python3 -c "import numpy; print(numpy.__version__)" 2>/dev/null || true)
if [ -z "$SYS_NUMPY" ]; then
    echo "System numpy not found; installing python3-numpy"
    sudo apt install -y python3-numpy
    SYS_NUMPY=$(/usr/bin/python3 -c "import numpy; print(numpy.__version__)")
fi

echo "--- MuJoCo venv: $VENV_DIR (system numpy $SYS_NUMPY) ---"
MISSING=""
for pkg in python3-venv libegl1 libgl1 libglfw3 libegl-dev libopengl-dev libglfw3-dev; do
    dpkg -s "$pkg" >/dev/null 2>&1 || MISSING="$MISSING $pkg"
done
[ -n "$MISSING" ] && sudo apt install -y $MISSING
mkdir -p "$(dirname "$VENV_DIR")"
if [ ! -x "$VENV_DIR/bin/python" ]; then
    /usr/bin/python3 -m venv --system-site-packages "$VENV_DIR"
fi

CONSTRAINTS=$(mktemp)
echo "numpy==$SYS_NUMPY" > "$CONSTRAINTS"
"$VENV_DIR/bin/python" -m pip install --upgrade --constraint "$CONSTRAINTS" mujoco
rm -f "$CONSTRAINTS"

# Check: mujoco imports, numpy is still the system one, and EGL rendering works (GPU if available)
MUJOCO_GL=egl "$VENV_DIR/bin/python" - <<'EOF'
import numpy, mujoco
m = mujoco.MjModel.from_xml_string("<mujoco><worldbody><geom type='sphere' size='.1'/></worldbody></mujoco>")
r = mujoco.Renderer(m, 48, 64)
from OpenGL import GL
print(f"mujoco {mujoco.__version__}, numpy {numpy.__version__} ({numpy.__file__})")
print("EGL renderer:", GL.glGetString(GL.GL_RENDERER).decode())
EOF
