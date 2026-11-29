"""Verify the shipped worker against the actual image's FastAPI and Peewee."""
import asyncio
import tempfile
import time
import threading
from pathlib import Path
from types import SimpleNamespace
import httpx
from fastapi import FastAPI, Query
from peewee import SqliteDatabase
from frigate.api import av_record_worker as w

async def main():
    with tempfile.TemporaryDirectory() as tmp:
        db=SqliteDatabase(str(Path(tmp)/"test.db"))
        with db.connection_context():
            db.execute_sql("CREATE TABLE probe (value integer)")
            db.execute_sql("INSERT INTO probe VALUES (42)")
        w.Recordings=SimpleNamespace(_meta=SimpleNamespace(database=db))
        app=FastAPI()
        lock=threading.Lock()
        active=0
        peak=0
        main_thread=threading.get_ident()

        @app.get("/probe")
        @w.background_record_query
        def probe(name: str=Query(...)):
            nonlocal active,peak
            assert threading.get_ident()!=main_thread
            with lock:
                active+=1
                peak=max(active,peak)
            try:
                time.sleep(.1)
                return {"name":name,"value":db.execute_sql("SELECT value FROM probe").fetchone()[0]}
            finally:
                with lock:active-=1

        @app.get("/ping")
        async def ping():
            return {"ok":True}

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as client:
            work=asyncio.gather(*(client.get("/probe",params={"name":str(i)}) for i in range(5)))
            await asyncio.sleep(.025)
            assert (await client.get("/ping")).json()=={"ok":True}
            results=await work
            assert peak==2,peak
            assert all(x.status_code==200 and x.json()["value"]==42 for x in results)
            assert (await client.get("/probe")).status_code==422
    print("Recording worker: actual FastAPI routing, SQLite reads, bounded concurrency and event-loop responsiveness verified")

asyncio.run(main())
