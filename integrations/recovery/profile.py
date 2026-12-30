"""A bounded close for a private Chromium profile inside the disposable VM."""
from contextlib import contextmanager
import errno
import shutil
import tempfile
import time


@contextmanager
def private_profile():
    path = tempfile.mkdtemp()
    try:
        yield path
    finally:
        # A renderer can finish a late write after the browser process exits.
        # Retry only directory-not-empty, never ignore a persistent cleanup error.
        for attempt in range(21):
            try:
                shutil.rmtree(path)
                break
            except OSError as exc:
                if exc.errno not in (errno.ENOTEMPTY, errno.EEXIST) or attempt == 20:
                    raise
                time.sleep(.2)
