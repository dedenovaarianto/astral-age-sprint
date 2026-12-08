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
    out_path = os.path.join(out_dir, "entry.png")
    shutil.copyfile(os.path.join(HERE, "keyframes.jpg"), out_path)
    os.chmod(out_path, 0o644)
    print(out_path)


if __name__ == "__main__":
    main()
