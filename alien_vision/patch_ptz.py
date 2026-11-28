"""Patch pinned Frigate manual command dispatcher, not the autotracking controller."""
from pathlib import Path
p=Path("/opt/frigate/frigate/comms/dispatcher.py")
s=p.read_text()
anchor="from frigate.ptz.onvif import OnvifCommandEnum, OnvifController"
call="            self.onvif.handle_command(camera_name, command, param)"
assert s.count(anchor)==1 and s.count(call)==1,"Unexpected dispatcher version"
s=s.replace(anchor,anchor+"\nfrom frigate.ptz.av_ptz import invert_direction as av_invert_direction")
s=s.replace(call,"            command = OnvifCommandEnum[av_invert_direction(camera_name, command.name)]\n"+call)
p.write_text(s)
