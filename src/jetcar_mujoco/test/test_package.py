"""Task 2.1: the Python side imports, and runs with the sim venv's MuJoCo."""
import mujoco

import jetcar_mujoco


def test_python_package_imports():
    assert jetcar_mujoco.__name__ == "jetcar_mujoco"


def test_mujoco_from_venv():
    assert mujoco.__version__.startswith("4.")
