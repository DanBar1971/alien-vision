"""Small API backport for HA integration 5.16.0, on pinned Frigate 0.18.3."""
import ast
from pathlib import Path

def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Unexpected upstream source: " + old[:100])
    return source.replace(old,new,1)

def patch_query(source):
    return replace(source,"    after: float | SkipJsonSchema[None] = None\n\n\nclass ReviewSummaryQueryParams",
        "    after: float | SkipJsonSchema[None] = None\n    sort: str | SkipJsonSchema[None] = None\n\n\nclass ReviewSummaryQueryParams")

def patch_review(source):
    return replace(source,
        "    # Apply ordering and limit\n    review_query = (\n        review_query.order_by(ReviewSegment.severity.asc())\n        .order_by(ReviewSegment.start_time.desc())\n        .limit(limit)\n        .dicts()\n        .iterator()\n    )",
        """    # Match the upstream review sort contract; default remains newest first.
    # Keep permission filtering, per-user status and limit unchanged.
    if params.sort == "date_asc":
        order_by = ReviewSegment.start_time.asc()
    else:
        order_by = ReviewSegment.start_time.desc()

    review_query = review_query.order_by(order_by).limit(limit).dicts().iterator()""")

TARGETS = {"api/defs/query/review_query_parameters.py":patch_query,"api/review.py":patch_review}
if __name__ == "__main__":
    root=Path("/opt/frigate/frigate")
    results={}
    for name,fn in TARGETS.items():
        p=root/name
        out=fn(p.read_text())
        ast.parse(out)
        results[p]=out
    for p,out in results.items():
        p.write_text(out)
