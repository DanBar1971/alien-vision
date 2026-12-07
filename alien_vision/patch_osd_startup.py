from pathlib import Path
p=Path("/usr/local/go2rtc/create_config.py")
s=p.read_text()
anchor='# Write go2rtc_config to /dev/shm/go2rtc.yaml'
assert s.count(anchor)==1
s=s.replace(anchor,'''sys.path.insert(0, "/opt/frigate")
from frigate.api import av_osd_stream
av_osd_stream.startup(config,go2rtc_config,ffmpeg_path)
sys.path.remove("/opt/frigate")

'''+anchor)
p.write_text(s)
