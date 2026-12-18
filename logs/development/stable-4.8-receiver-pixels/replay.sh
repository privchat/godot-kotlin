set -eu
archive=logs/development/stable-4.8-mirror-window
python3 -B parity/clip-hover/test_receiver_pixels.py
python3 -B parity/clip-hover/test_guard.py
python3 -B parity/test_window_mips.py
python3 -B "$archive/verify.py"
python3 -B parity/clip-hover/verify_packed.py "$archive" --restored --mirror --window-mirror
shasum -a 256 "$archive/reference.zip" "$archive/logs.zip"
