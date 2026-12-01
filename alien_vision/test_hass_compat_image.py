"""Check the real installed API/schema and routing against the pinned image."""
import asyncio
import ast
import httpx
from pathlib import Path
from fastapi import FastAPI, Depends
from frigate.api.defs.query.review_query_parameters import ReviewQueryParams
from frigate.api.defs.query.events_query_parameters import EventsQueryParams
from frigate.api.defs.query.media_query_parameters import MediaLatestFrameQueryParams

app=FastAPI()
@app.get("/review")
def review(params: ReviewQueryParams=Depends()):
    return {"sort":params.sort}
@app.get("/events")
def events(params: EventsQueryParams=Depends()):
    return {"sort":params.sort}
@app.get("/latest.jpg")
def image(params: MediaLatestFrameQueryParams=Depends()):
    return {"height":params.height}
async def main():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as client:
        for path in ("/review","/events"):
            for value in ("date_asc","date_desc"):
                r=await client.get(path,params={"sort":value})
                assert r.status_code==200 and r.json()["sort"]==value,r.text
        r=await client.get("/latest.jpg",params={"height":240})
        assert r.status_code==200 and r.json()["height"]==240
    src=Path("/opt/frigate/frigate/api/review.py").read_text()
    ast.parse(src)
    assert 'if params.sort == "date_asc":' in src
    assert "review_query.order_by(order_by).limit(limit)" in src
    print("HA integration compatibility: real FastAPI query schemas and shipped Review patch verified")
asyncio.run(main())
