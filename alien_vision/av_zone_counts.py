"""Read-only, bounded zone counts from native stored event timeline.

Counts distinct tracked event IDs in each recorded zone, not physical objects,
people, crossings, occupancy or all activity. A track can count in several zones.
"""
import math
import time

VEHICLES = frozenset(("car","truck","bus","motorcycle","bicycle","bike","vehicle","van"))
MAX_ROWS = 10000
MAX_GROUPS = 256
HOURS = (1, 24, 168)


def validate(camera, hours, view, category, cameras):
    if not isinstance(camera,str) or camera not in cameras:
        raise ValueError("Seleciona uma câmara.")
    if type(hours) is not int or hours not in HOURS or view not in ("vehicles","objects"):
        raise ValueError("Período ou galeria inválidos.")
    if (not isinstance(category,str) or not 1<=len(category)<=60
            or any(ord(c)<32 for c in category)):
        raise ValueError("Categoria inválida.")
    if category!="all" and ((category in VEHICLES)!=(view=="vehicles")):
        raise ValueError("Categoria incompatível com a galeria.")


def summarize(rows, camera, start, end, view, category="all"):
    """Deduplicate zone observations for the same event, never infer direction."""
    seen=set()
    by_zone={}
    ignored=0
    limited=len(rows)>MAX_ROWS
    for row in rows[:MAX_ROWS]:
        stamp=row.get("timestamp")
        event_id=row.get("source_id")
        label=row.get("event_label")
        data=row.get("data")
        if (row.get("camera")!=camera or row.get("source")!="tracked_object"
                or row.get("class_type")!="entered_zone"
                or type(stamp) not in (int,float) or not math.isfinite(stamp)
                or not start<=stamp<end or not isinstance(event_id,str)
                or not 1<=len(event_id)<=100 or not isinstance(label,str)
                or not 1<=len(label)<=60 or not isinstance(data,dict)
                or data.get("label")!=label):
            ignored+=1
            continue
        if ((label in VEHICLES)!=(view=="vehicles")
                or (category!="all" and label!=category)):
            continue
        zones=data.get("zones")
        if (not isinstance(zones,list) or not 1<=len(zones)<=64
                or any(not isinstance(z,str) or not 1<=len(z)<=100 or any(ord(c)<32 for c in z) for z in zones)):
            ignored+=1
            continue
        seen.add(event_id)
        for zone in sorted(set(zones)):
            key=(zone,label)
            if key not in by_zone and len(by_zone)>=MAX_GROUPS:
                limited=True
                continue
            by_zone.setdefault(key,set()).add(event_id)
    return {"schema":"alien.vision.zone-counts.v1","camera":camera,
            "after":start,"before":end,"view":view,"category":category,
            "tracks":len(seen),"rows_scanned":min(len(rows),MAX_ROWS),
            "row_limit":MAX_ROWS,"limited":limited,"ignored_rows":ignored,
            "zones":[{"zone":zone,"label":label,"tracks":len(ids)}
                     for (zone,label),ids in sorted(by_zone.items())],
            "policy":"Distinct stored event IDs observed in recorded zone-entry timeline rows, not unique physical subjects."}


def query(camera, hours, view, category, cameras):
    from frigate.models import Timeline, Event
    validate(camera,hours,view,category,cameras)
    end=time.time()
    start=end-hours*3600
    labels=Event.label.in_(sorted(VEHICLES)) if view=="vehicles" else Event.label.not_in(sorted(VEHICLES))
    if category!="all":
        labels=labels & (Event.label==category)
    with Timeline._meta.database.connection_context():
        rows=list(Timeline.select(Timeline.timestamp,Timeline.camera,Timeline.source,
                                  Timeline.source_id,Timeline.class_type,Timeline.data,
                                  Event.label.alias("event_label"))
                  .join(Event,on=((Timeline.source_id==Event.id)&(Timeline.camera==Event.camera)))
                  .where((Timeline.camera==camera)&(Timeline.timestamp>=start)&(Timeline.timestamp<end)
                         &(Timeline.source=="tracked_object")&(Timeline.class_type=="entered_zone")
                         &(Event.false_positive==False)&labels)
                  .order_by(Timeline.timestamp.desc()).limit(MAX_ROWS+1).dicts())
    return summarize(rows,camera,start,end,view,category)
