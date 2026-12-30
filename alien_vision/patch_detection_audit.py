"""Patch only pinned native filter branches; verify original/patched decisions."""
import ast
from pathlib import Path


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Unexpected pinned detection runtime: "+old[:100])
    return source.replace(old,new,1)


def patch_filter(source):
    start=source.index("def is_object_filtered(")
    end=source.index("\n\ndef ",start)
    fn=source[start:end]
    fn=once(fn,"def is_object_filtered(obj, objects_to_track, object_filters):",
            "def is_object_filtered(obj, objects_to_track, object_filters, audit=None):")
    # Exact first-failure branches; preserve native order and comparisons.
    for condition,indent,reason in (
        ("if object_name not in objects_to_track:",4,"not_tracked"),
        ("if obj_settings.min_area > object_area:",8,"min_area"),
        ("if obj_settings.max_area < object_area:",8,"max_area"),
        ("if obj_settings.min_score > object_score:",8,"min_score"),
        ("if obj_settings.min_ratio > object_ratio:",8,"min_ratio"),
        ("if obj_settings.max_ratio < object_ratio:",8,"max_ratio"),
        ("if obj_settings.rasterized_mask[y_location][x_location] == 0:",12,"mask"),
    ):
        anchor=" "*indent+condition+"\n"+" "*(indent+4)+"return True"
        fn=once(fn,anchor," "*indent+condition+"\n"+" "*(indent+4)+"if audit is not None:\n"+
                " "*(indent+8)+f'audit.record(object_name, "{reason}")\n'+" "*(indent+4)+"return True")
    fn=once(fn,"    return False","    if audit is not None:\n        audit.record(object_name, \"accepted\")\n    return False")
    return source[:start]+fn+source[end:]


def patch_detect(source):
    source=once(source,"from frigate.util.builtin import EventsPerSecond",
                "from frigate.util.builtin import EventsPerSecond\nfrom frigate.util.av_detection_audit import DetectionAudit")
    source=once(source,"    object_filters,\n):\n    tensor_input",
                "    object_filters,\n    audit=None,\n):\n    tensor_input")
    source=once(source,"    region_detections = object_detector.detect(tensor_input)\n",
                "    region_detections = object_detector.detect(tensor_input)\n    if audit is not None:\n        audit.region()\n")
    source=once(source,"        if (x_min >= detect_config.width - 1) or (y_min >= detect_config.height - 1):\n            continue",
                "        if (x_min >= detect_config.width - 1) or (y_min >= detect_config.height - 1):\n            if audit is not None:\n                audit.record(d[0], \"outside_frame\")\n            continue")
    source=once(source,"        if is_object_filtered(det, objects_to_track, object_filters):",
                "        if is_object_filtered(det, objects_to_track, object_filters, audit=audit):")
    source=once(source,"    fps_tracker = EventsPerSecond()\n","    audit = DetectionAudit(getattr(camera_metrics, \"av_detection_audit\", None))\n    fps_tracker = EventsPerSecond()\n")
    source=once(source,"        updated_configs = config_subscriber.check_for_updates()\n",
                "        updated_configs = config_subscriber.check_for_updates()\n"
                "        if any(k in updated_configs for k in (\"enabled\", \"detect\", \"motion\", \"objects\")):\n"
                "            audit.reset()\n"
                "        audit.publish(camera_config.enabled and camera_config.detect.enabled)\n")
    source=once(source,"                        camera_config.objects.filters,\n                    )",
                "                        camera_config.objects.filters,\n                        audit=audit,\n                    )")
    source=once(source,"        # add to the queue if not full\n",
                "        audit.frame(len(regions))\n        # add to the queue if not full\n")
    return source


def patch_metrics(source):
    return once(source,'        self.stalls_last_hour = manager.Value("i", 0)\n',
                '        self.stalls_last_hour = manager.Value("i", 0)\n        self.av_detection_audit = manager.dict()\n')


def patch_stats(source):
    return once(source,'            **connection_quality,\n        }\n',
                '            **connection_quality,\n        }\n'
                '        try:\n'
                '            audit = getattr(camera_stats, "av_detection_audit", None)\n'
                '            sample = audit.get("snapshot") if audit is not None else None\n'
                '            if isinstance(sample, dict):\n'
                '                stats["cameras"][name]["av_detection_audit"] = sample\n'
                '        except (OSError, EOFError, ValueError):\n'
                '            pass\n')


def extract(source,name,env):
    node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name==name)
    tree=ast.Module(body=[ast.ImportFrom(module="__future__",names=[ast.alias(name="annotations")],level=0),node],type_ignores=[])
    exec(compile(ast.fix_missing_locations(tree),"<native-filter-fixture>","exec"),env)
    return env[name]


def verify(old_filter,new_filter,old_detect,new_detect):
    from types import SimpleNamespace as N
    from frigate.util.av_detection_audit import DetectionAudit
    sink={}
    audit=DetectionAudit(sink)
    old=extract(old_filter,"is_object_filtered",{})
    new=extract(new_filter,"is_object_filtered",{})
    base=dict(min_area=10,max_area=100,min_score=.5,min_ratio=.2,max_ratio=3,rasterized_mask=None)
    def row(area=50,score=.7,ratio=1):
        return ("car",score,(0,0,1,1),area,ratio)
    for reason,det,changes,tracked in (
        ("not_tracked",row(),{},[]),
        ("min_area",row(area=9),{},["car"]),
        ("max_area",row(area=101),{},["car"]),
        ("min_score",row(score=.49),{},["car"]),
        ("min_ratio",row(ratio=.1),{},["car"]),
        ("max_ratio",row(ratio=3.1),{},["car"]),
        ("mask",row(),{"rasterized_mask":[[0,0],[0,0]]},["car"]),
        ("accepted",row(area=10,score=.5,ratio=.2),{},["car"]),
        ("accepted",row(area=100,score=.5,ratio=3),{},["car"]),
    ):
        f={"car":N(**{**base,**changes})}
        assert old(det,tracked,f)==new(det,tracked,f,audit)==(reason!="accepted")
    env={"create_tensor_input":lambda *a:None,"is_object_filtered":old}
    od=extract(old_detect,"detect",env)
    nd=extract(new_detect,"detect",{"create_tensor_input":lambda *a:None,"is_object_filtered":new})
    detector=N(detect=lambda _: [("car",.8,(.1,.1,.2,.2)),("car",.8,(.1,1.1,.2,1.2))])
    args=(N(width=100,height=100),detector,None,None,(0,0,100,100),["car"],{})
    assert od(*args)==nd(*args,audit=audit)
    audit.frame(1)
    audit.publish(True)
    sample=sink["snapshot"]
    assert sample["regions"]==1 and sample["frames"]==1
    counts=sample["classes"]["car"]
    assert counts["outside_frame"]==1 and counts["accepted"]==3
    assert all(counts[k]==1 for k in ("not_tracked","min_area","max_area","min_score","min_ratio","max_ratio","mask"))
    print("PASS: actual packaged native filter branches and detection decisions unchanged")


if __name__=="__main__":
    root=Path("/opt/frigate/frigate")
    filter_path=root/"util/object.py"
    detect_path=root/"video/detect.py"
    metrics_path=root/"camera/__init__.py"
    stats_path=root/"stats/util.py"
    old_filter=filter_path.read_text()
    old_detect=detect_path.read_text()
    new_filter=patch_filter(old_filter)
    new_detect=patch_detect(old_detect)
    updated={filter_path:new_filter,detect_path:new_detect,
             metrics_path:patch_metrics(metrics_path.read_text()),stats_path:patch_stats(stats_path.read_text())}
    for path,source in updated.items():
        ast.parse(source)
    verify(old_filter,new_filter,old_detect,new_detect)
    for path,source in updated.items():
        path.write_text(source)
