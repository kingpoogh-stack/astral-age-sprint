"""Hand in the keyframe sheet of this entry's video.

The video itself (video.mp4) is built beforehand by build_video.py; the
judge reads the sheet of its stills, so this program copies keyframes.jpg
to the output folder as entry.png and prints the path.
"""

import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(os.path.join(here, "keyframes.jpg"), out)
    print(out)


if __name__ == "__main__":
    main()
