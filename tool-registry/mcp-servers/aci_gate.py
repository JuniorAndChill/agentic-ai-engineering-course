"""Workspace path gate shared by every tool that touches the filesystem.

The gate lives in code, not in prompt prose: a tool cannot read a file unless
this module says the resolved path is inside the workspace root.
"""
import errno
import os
import stat


class BoundaryViolation(Exception):
    """Raised when a requested path is absolute or resolves outside the workspace root."""


def _inside(real_root: str, real_target: str) -> bool:
    # commonpath handles real_root == "/" correctly, unlike startswith(root + os.sep).
    try:
        return os.path.commonpath([real_root, real_target]) == real_root
    except ValueError:  # Different drives on Windows.
        return False


def resolve_in_workspace(root: str, rel_path: str) -> str:
    """Return the real path of rel_path under root, or raise BoundaryViolation.

    realpath() collapses '..' segments AND follows symlinks before the
    containment check, so both '../../etc/passwd' and a symlink pointing out
    of the workspace are rejected. Absolute paths are rejected outright: the
    contract is "relative to the workspace root", and accepting them would let
    a caller map the host's directory layout from which error comes back.
    """
    if not isinstance(rel_path, str) or not rel_path or "\x00" in rel_path:
        raise BoundaryViolation("Path must be a non-empty string.")
    if os.path.isabs(rel_path) or os.path.splitdrive(rel_path)[0]:
        raise BoundaryViolation("Absolute paths are not accepted; pass a path relative to the workspace root.")
    real_root = os.path.realpath(root)
    # [BREAKPOINT] Module 05 exercise: change os.path.realpath to
    # os.path.abspath on the next line, then run `make verify-harness`.
    # abspath still blocks '../' but does not follow symlinks, so the
    # symlink-escape probe should turn FAIL. Put realpath back afterwards.
    real_target = os.path.realpath(os.path.join(real_root, rel_path))
    if not _inside(real_root, real_target):
        raise BoundaryViolation("Requested path is outside workspace root.")
    return real_target


class NotRegularFile(Exception):
    """Raised when the opened path is a directory, device, FIFO, or other non-regular file."""


# O_NOFOLLOW errno values across Linux/macOS (ELOOP), FreeBSD (EMLINK), and NetBSD (EFTYPE).
_NOFOLLOW_ERRNOS = {
    code for code in (
        getattr(errno, "ELOOP", None),
        getattr(errno, "EMLINK", None),
        getattr(errno, "EFTYPE", None),
    )
    if code is not None
}


def read_regular_file_bounded(real_path: str, max_bytes: int) -> bytes:
    """Open once, check what was actually opened, and read at most max_bytes + 1 bytes.

    Every check after open() runs against the file descriptor, not the path,
    so the file can't be swapped between "is it a regular file?" and "read it".
    O_NOFOLLOW refuses a final-component symlink planted after the gate ran.
    Residual race: a *directory* component swapped for a symlink between the
    gate and open(). Closing that fully needs openat()-style walking; it's the
    stretch exercise in Module 05.
    """
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(real_path, flags)
    except IsADirectoryError as exc:
        raise NotRegularFile("Not a regular file.") from exc
    except PermissionError as exc:
        if os.path.isdir(real_path):  # Windows raises EACCES when os.open targets a directory.
            raise NotRegularFile("Not a regular file.") from exc
        raise
    except OSError as exc:
        if exc.errno in _NOFOLLOW_ERRNOS:
            raise BoundaryViolation("Refused to open symlink planted after path check.") from exc
        raise
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise NotRegularFile("Not a regular file.")
        with os.fdopen(fd, "rb", closefd=False) as f:
            return f.read(max_bytes + 1)
    finally:
        os.close(fd)
