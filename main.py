#!/usr/bin/env python3
"""Astral Age Sprint entry.

Copies the sheet of stills from this entry's video (keyframes.jpg) to
/output/entry.png and prints its path. Standard library only.
Deterministic: the same file is written on every run.
"""

import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main() -> None:
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    src_path = os.path.join(HERE, "keyframes.jpg")
    if not os.path.isfile(src_path):
        raise FileNotFoundError(f"keyframes sheet not found: {src_path}")
    out_path = os.path.join(out_dir, "entry.png")
    shutil.copyfile(src_path, out_path)
    if os.path.getsize(out_path) != os.path.getsize(src_path):
        raise RuntimeError(
            f"copied entry size mismatch: {out_path} "
            f"({os.path.getsize(out_path)} bytes) != {src_path} "
            f"({os.path.getsize(src_path)} bytes)"
        )
    os.chmod(out_path, 0o644)
    print(out_path)


if __name__ == "__main__":
    main()
