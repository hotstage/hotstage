"""Drop the host page cache for the given files (posix_fadvise DONTNEED), so
a measurement can start with a cold host cache without root. Prints the
host's Cached figure before and after, in MiB."""

import os
import sys


def cached():
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith("Cached:"):
                return int(line.split()[1]) // 1024
    return -1


before = cached()
for path in sys.argv[1:]:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fdatasync(fd)
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
    finally:
        os.close(fd)
print(f"cached_mib before={before} after={cached()}")
