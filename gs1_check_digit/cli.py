"""Command line interface for saved GS1 digit strings."""

import os
import sys

USAGE = "usage: gs1-check-digit <file>\n"
CLASSES = {8: "gtin-8", 12: "gtin-12", 13: "gtin-13", 14: "gtin-14", 17: "gsin", 18: "sscc"}


def read_saved(path):
    """Read a small regular file without following a symbolic link."""
    try:
        mode = os.lstat(path).st_mode
        if mode & 0o170000 != 0o100000:
            return "unreadable"
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            chunks = []
            remaining = 65
            while remaining:
                chunk = os.read(fd, remaining)
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            data = b"".join(chunks)
        finally:
            os.close(fd)
        return "too-large" if len(data) > 64 else data
    except OSError:
        return "unreadable"


def classify(data):
    if len(data) > 64:
        return "too-large", None
    if data.endswith(b"\n"):
        data = data[:-1]
    if b"\n" in data or b"\r" in data:
        return "bad-line", None
    if any(byte < 48 or byte > 57 for byte in data):
        return "bad-char", None
    kind = CLASSES.get(len(data))
    if kind is None:
        return "bad-length", None
    total = sum((byte - 48) * (3 if index % 2 == 0 else 1)
                for index, byte in enumerate(reversed(data[:-1])))
    if (10 - total % 10) % 10 != data[-1] - 48:
        return "bad-check", None
    return kind, data.decode("ascii")


def main(argv=None, read_saved=None):
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) == 1 and argv[0] in ("-h", "--help"):
        sys.stdout.write("gs1-check-digit: check one saved GS1 digit string\n" + USAGE)
        return 0
    if len(argv) != 1 or argv[0].startswith("-"):
        sys.stderr.write(USAGE)
        return 2
    if read_saved is None:
        read_saved = globals()["read_saved"]
    try:
        result = read_saved(argv[0])
    except OSError:
        result = "unreadable"
    if isinstance(result, bytes):
        kind, digits = classify(result)
        if digits is not None:
            sys.stdout.write("gs1 " + kind + " " + digits + "\n")
            return 0
        result = kind
    sys.stdout.write("error " + result + "\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
