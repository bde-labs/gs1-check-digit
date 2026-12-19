"""Inspect project files for export hygiene."""

import os


def classify_entry(relative, mode, data=b""):
    """Return a problem for one entry, or None."""
    kind = mode & 0o170000
    if kind == 0o120000:
        return "symlink: " + relative
    name = relative.rsplit("/", 1)[-1]
    if kind == 0o040000 and name == "__pycache__":
        return "pycache: " + relative
    if kind == 0o100000 and name != ".git":
        if b"\0" in data:
            return "nul: " + relative
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            return "utf8: " + relative
    return None


def scan_tree(root):
    """Return the first tree problem, or None for a clean tree."""
    def walk(directory, prefix):
        with os.scandir(directory) as entries:
            ordered = sorted(entries, key=lambda entry: entry.name)
        for entry in ordered:
            relative = prefix + entry.name
            mode = entry.stat(follow_symlinks=False).st_mode
            kind = mode & 0o170000
            data = b""
            if kind == 0o100000 and entry.name != ".git":
                with open(entry.path, "rb") as source:
                    data = source.read()
            problem = classify_entry(relative, mode, data)
            if problem:
                return problem
            if kind == 0o040000 and entry.name != ".git":
                problem = walk(entry.path, relative + "/")
                if problem:
                    return problem
        return None
    return walk(root, "")
