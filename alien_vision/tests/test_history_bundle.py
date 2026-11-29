import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import patch_history_bundle as p

class HistoryBundleTests(unittest.TestCase):
    def test_exact_pinned_config_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);assets=root/"assets";assets.mkdir()
            f=assets/"x.js"
            f.write_text("const a={maxBufferLength:10,maxBufferSize:2e7,startPosition:b.startPosition};r.current=new H(a),r.current.attachMedia(v.current),r.current.loadSource(b.playlist);")
            p.patch(root)
            s=f.read_text()
            self.assertIn("maxBufferLength:30",s)
            self.assertIn("globalThis.__avBindHistoryHls?.(r.current,v.current)",s)
    def test_unknown_bundle_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"assets").mkdir()
            (root/"assets"/"x.js").write_text("maxBufferLength:10,maxBufferSize:2e7,startPosition:1")
            with self.assertRaises(RuntimeError):p.patch(root)


    def test_seek_controller(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);f=root/"controller.js"
            f.write_text('class C{seekToTimestamp(t,p=!1){if(t<this.timeRange.after)return;this.waitAndPlay()}waitAndPlay(){return new Promise(e=>{this.playerController.addEventListener("seeked",e);if("ManagedMediaSource"in window)setTimeout(e,1000)})}seekToTimelineItem(t){}}')
            p.patch_seek_controller(root)
            s=f.read_text()
            self.assertIn("globalThis.__avWaitAndPlay(this.playerController)",s)
            self.assertIn("globalThis.__avCancelSeekPlay(this.playerController);",s)


    def test_live_aspect(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);f=root/"live.js"
            f.write_text('const id="player-container";const ratio=r.width&&r.height?r.width/r.height:c.detect.width/c.detect.height;')
            p.patch_live_aspect(root)
            self.assertIn('globalThis.__avLiveAspect?.(c.name,',f.read_text())
    def test_other_view_is_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);f=root/"other.js"
            original='const ratio=r.width&&r.height?r.width/r.height:c.detect.width/c.detect.height;'
            f.write_text(original)
            with self.assertRaises(RuntimeError):p.patch_live_aspect(root)
            self.assertEqual(f.read_text(),original)


    def test_grid_aspect(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);f=root/"grid.js"
            f.write_text('const r=c.detect.width/c.detect.height;let x=r>2?`${g&&"col-span-2"} aspect-wide`:r<1?`${g&&"row-span-2 h-full"} aspect-tall`:"aspect-video";const a=c.live.streams||{};')
            p.patch_grid_aspect(root)
            self.assertIn('globalThis.__avLiveAspect?.(c.name,',f.read_text())


    def test_native_history_and_cache_namespace(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);assets=root/"assets";assets.mkdir()
            src='const a={maxBufferLength:10,maxBufferSize:2e7,startPosition:b.startPosition};class C{waitAndPlay(){return new Promise(e=>{if("ManagedMediaSource"in window)e()})}seekToTimelineItem(t){}}'
            (assets/"player-abc.js").write_text(src)
            (assets/"index-def.js").write_text('import("./player-abc.js");')
            (root/"index.html").write_text('<script type="module" src="/BASE_PATH/assets/index-def.js"></script>')
            p.verify_native_history(root)
            p.version_native_assets(root)
            self.assertEqual((assets/"player-abc-av0147.js").read_text(),src)
            self.assertIn("./player-abc-av0147.js",(assets/"index-def-av0147.js").read_text())
            self.assertIn("index-def-av0147.js",(root/"index.html").read_text())
            self.assertFalse((assets/"player-abc.js").exists())
            p.verify_native_history(root)
