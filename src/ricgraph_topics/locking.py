"""Single local writer per cache; graph CAS also protects different hosts."""

import fcntl
import os
from pathlib import Path


class WriterBusy(RuntimeError):
    pass


class WriterLock:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.fd = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            os.close(self.fd)
            self.fd = None
            raise WriterBusy("Another topics run uses this cache") from exc
        return self

    def __exit__(self, *args):
        fcntl.flock(self.fd, fcntl.LOCK_UN)
        os.close(self.fd)
        self.fd = None
