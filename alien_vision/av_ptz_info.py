"""Non-blocking, bounded capability lookup. No changes to PTZ commands."""
import asyncio
import logging
import time

logger = logging.getLogger(__name__)

class PTZInfoGuard:
    def __init__(self, response_timeout=4, query_timeout=15, cooldown=15, max_pending=2, cache_ttl=30):
        self.response_timeout=response_timeout
        self.query_timeout=query_timeout
        self.cooldown=cooldown
        self.max_pending=max_pending
        self.cache_ttl=cache_ttl
        self.cache={}
        self.pending={}
        self.retry_after={}

    async def _query(self, controller, camera):
        return await asyncio.wait_for(controller.get_camera_info(camera),self.query_timeout)

    async def _run(self, controller, camera, key):
        result={}
        coro=self._query(controller,camera)
        try:
            if controller.loop.is_closed() or not controller.loop.is_running():
                coro.close()
                return {}
            try:
                future=asyncio.run_coroutine_threadsafe(coro,controller.loop)
            except RuntimeError:
                coro.close()
                return {}
            # Upstream dev awaits wrap_future instead of blocking FastAPI with result().
            result=await asyncio.wrap_future(future)
            if not isinstance(result,dict):
                result={}
            return result
        except asyncio.CancelledError:
            raise
        except Exception as error:
            logger.warning("ONVIF info unavailable for %s (%s)",camera,type(error).__name__)
            return {}
        finally:
            self.pending.pop(key,None)
            if result:
                self.cache[key]=(time.monotonic()+self.cache_ttl,result)
                self.retry_after.pop(key,None)
            else:
                self.cache.pop(key,None)
                self.retry_after[key]=time.monotonic()+self.cooldown

    async def get(self, controller, camera):
        key=(id(controller),camera)
        now=time.monotonic()
        # Purge old cooldown entries (including removed cameras).
        self.retry_after={k:v for k,v in self.retry_after.items() if v>now}
        self.cache={k:v for k,v in self.cache.items() if v[0]>now}
        cached=self.cache.get(key)
        if cached is not None:
            return cached[1]
        task=self.pending.get(key)
        if task is None:
            if key in self.retry_after or len(self.pending)>=self.max_pending:
                return {}
            task=asyncio.create_task(self._run(controller,camera,key))
            self.pending[key]=task
        try:
            # Do not cancel a shared query when a caller disconnects or times out.
            # Slots remain occupied until the actual ONVIF query finishes.
            return await asyncio.wait_for(asyncio.shield(task),self.response_timeout)
        except asyncio.TimeoutError:
            return {}

guard=PTZInfoGuard()

async def get_ptz_info(controller,camera):
    from frigate.ptz.av_ptz import mode
    if mode(camera)=="fixed":
        return {}
    return await guard.get(controller,camera)
