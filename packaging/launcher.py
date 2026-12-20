#!/usr/bin/python3
"""PC Monitor: opens the dashboard (see app.py). Options: --minimized, --browser."""
import os
import runpy
import sys

here = os.path.dirname(os.path.realpath(__file__))
lib = os.path.join(here, "lib")   # bundled psutil, nvidia-ml-py, segno
sys.path[:0] = [here, lib]
os.environ["PYTHONPATH"] = lib + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")
sys.argv[0] = os.path.join(here, "app.py")
runpy.run_path(sys.argv[0], run_name="__main__")
