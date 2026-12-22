"""Run a build, and run it again if it failed at a download.

    python tools/retry_downloads.py python tools/build_android.py arm64-v8a

The Android build fetches its tools from Maven, which refuses a busy address for a while
("429 Too Many Requests"), and GitHub's machines share theirs with everyone's. Waiting is the
cure, so a build that failed that way is run again after each of :data:`WAITS`, keeping what
it had already fetched. Any other failure is the build's own, and is passed on at once.
"""

import re
import subprocess
import sys
import time
from collections.abc import Callable, Sequence

WAITS = (60, 300, 600)  # seconds before each new try
FAILED_DOWNLOAD = re.compile(
    r"while downloading artifacts from the network"  # Flutter, of Gradle
    r"|Could not (GET|HEAD) 'https?://"  # Gradle
    r"|Received status code (429|5\d\d) from server"
)


def run(command: Sequence[str]) -> tuple[int, bool]:
    """Run ``command``, showing what it prints; return its exit code and if a download failed."""
    failed_download = False
    with subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
    ) as process:
        for line in process.stdout or ():
            print(line, end="", flush=True)
            failed_download = failed_download or FAILED_DOWNLOAD.search(line) is not None
    return process.returncode, failed_download


def main(command: Sequence[str], sleep: Callable[[float], None] = time.sleep) -> int:
    """Run ``command`` until it passes, fails for a reason of its own, or is out of tries."""
    if not command:
        print("Say what to run: retry_downloads.py COMMAND...", file=sys.stderr)
        return 2
    for wait in WAITS:
        code, failed_download = run(command)
        if code == 0 or not failed_download:
            return code
        print(f"::warning::A download failed; trying again in {wait} seconds.", flush=True)
        sleep(wait)
    return run(command)[0]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
