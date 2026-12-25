"""Record backend stages and process output in a private, per-user log."""
import os
from datetime import datetime
from contextlib import contextmanager


@contextmanager
def progress(directory, send):
    path = directory / "installation.log"
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8", buffering=1) as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(f"\n{datetime.now().astimezone().isoformat()} cerelac-rice\n")

        def emit(message):
            stream.write(message + "\n")
            send(message)

        try:
            yield emit
        except BaseException as error:
            emit(f"Operation failed: {error}")
            raise
