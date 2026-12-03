"""
Fetch a sample traffic video to test the detection pipeline against.

No video is committed to the repository (binary assets don't belong in git,
and licensing varies by source) — this script downloads one using yt-dlp
from a URL you provide, or from the curated CC-licensed defaults below.

Setup:
    pip install yt-dlp

Usage:
    python scripts/download_sample_video.py
    python scripts/download_sample_video.py --url "https://www.youtube.com/watch?v=XXXXXXXX"

Curated starting points (verify current license/terms before use — all are
general "free to use" stock-footage listings of real traffic intersections
and motorcycle riders at signals, which fit this project's red-light /
no-helmet scenarios well):
  - https://www.pexels.com/video/motorcycle-riders-in-full-stop-with-the-red-light-4887861/
  - https://pixabay.com/videos/search/traffic%20intersection/
  - https://pixabay.com/videos/search/traffic%20light%20intersection/

For a from-scratch academic prototype, recording your own short clip at a
nearby intersection (with appropriate permission) is also a perfectly valid
— and often the most convincing for a live demo — source, per the
synopsis's "Assumptions" (1.3): "the project has access to sample traffic
videos ... that may be used for academic testing with appropriate permission."
"""
import argparse
import subprocess
import sys
from pathlib import Path

DEST_DIR = Path(__file__).resolve().parent.parent / "data" / "sample_videos"

DEFAULT_URLS = [
    "https://www.pexels.com/video/motorcycle-riders-in-full-stop-with-the-red-light-4887861/",
]


def download(url: str, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "-f", "mp4",
        "-o", str(out_dir / "%(title).60s.%(ext)s"),
        url,
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main():
    parser = argparse.ArgumentParser(description="Download a sample traffic video for CiviSight AI.")
    parser.add_argument("--url", help="A specific video page URL to download (overrides the defaults).")
    args = parser.parse_args()

    urls = [args.url] if args.url else DEFAULT_URLS
    for url in urls:
        try:
            download(url, DEST_DIR)
        except subprocess.CalledProcessError as exc:
            print(f"Failed to download {url}: {exc}. "
                  f"Try --url with a different clip, or drop your own .mp4 into {DEST_DIR}.")


if __name__ == "__main__":
    main()
