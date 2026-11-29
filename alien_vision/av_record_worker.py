"""Run blocking recording queries off the ASGI loop, at most two at once."""
import time
from functools import wraps, partial
import anyio
from frigate.models import Recordings
from frigate.api.av_monitor import timing

LIMITER = None

def background_record_query(fn):
    @wraps(fn)
    async def wrapper(*args, **kwargs):
        global LIMITER
        if LIMITER is None:
            LIMITER = anyio.CapacityLimiter(2)
        started = time.monotonic()
        failed = True
        def call():
            with Recordings._meta.database.connection_context():
                return fn(*args, **kwargs)
        try:
            response = await anyio.to_thread.run_sync(call, limiter=LIMITER)
            failed = getattr(response, "status_code", 200) >= 400
            return response
        finally:
            timing(fn.__name__, time.monotonic()-started, failed)
    return wrapper
