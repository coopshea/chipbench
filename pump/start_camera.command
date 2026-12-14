#!/bin/zsh
# Double-click (or `open`) to stream the microscope to pump/out/cam/latest.jpg from the Terminal app.
cd "/path/to/chipbench" || exit 1
for try in 1 2 3; do
  uv run python pump/cam_bridge.py ${1:-0} && break
  echo "Retrying in 3 s (allow the camera prompt if macOS shows one)..."; sleep 3
done
