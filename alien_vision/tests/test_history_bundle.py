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
            self.assertEqual((assets/"player-abc-av0149.js").read_text(),src)
            self.assertIn("./player-abc-av0149.js",(assets/"index-def-av0149.js").read_text())
            self.assertIn("index-def-av0149.js",(root/"index.html").read_text())
            self.assertFalse((assets/"player-abc.js").exists())
            p.verify_native_history(root)


    def test_manual_history_pinned_anchors(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);assets=root/"assets";assets.mkdir()
            c=assets/"controller.js"
            c.write_text('class C{play(){this.playerController.play()}seekToTimestamp(t,p=!1){if(t<this.timeRange.after)return;let n=calc(t);if(n===void 0)return;n!=0&&(this.playerController.currentTime=n,p?this.waitAndPlay():this.playerController.pause())}waitAndPlay(){return new Promise(e=>{if("ManagedMediaSource"in window)e()})}seekToTimelineItem(t){}}')
            dyn=assets/"dynamic.js"
            dyn.write_text('function D(){setTimer(setTimeout(()=>setLoad(!0),1e3));v.current.autoplay=!s;setTimer(setTimeout(()=>setLoad(!0),1e3));c.seekToTimestamp(t,!0)}')
            h=assets/"hls.js"
            h.write_text('function H(){let a={maxBufferLength:10,maxBufferSize:2e7,startPosition:b.startPosition};const [is,set]=r.useState(!0),[m,sm]=u("hlsPlayerMuted",!0);return jsx("video",{preload:"auto",autoPlay:!0}),jsx(C,{isPlaying:is,show:visible&&(hover||open)})}')
            other=assets/"motion.js";other.write_text('function motion(){return jsx("video",{autoPlay:!0})}')
            p.patch_manual_history(root)
            self.assertIn("this.playerController.pause();p=false",c.read_text())
            self.assertIn("||n!=0",c.read_text())
            self.assertIn("autoplay=!(",dyn.read_text())
            self.assertIn('setLoad(!(',dyn.read_text())
            self.assertIn('autoPlay:!(',h.read_text())
            self.assertIn('maxBufferLength:10,maxBufferSize:2e7',h.read_text())
            self.assertIn('&&!is',h.read_text())
            self.assertEqual(other.read_text(),'function motion(){return jsx("video",{autoPlay:!0})}')
            import subprocess
            for file in (c,dyn,h):
                subprocess.run(["node","--check",str(file)],check=True)

    def test_manual_history_missing_anchor_leaves_original(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);assets=root/"assets";assets.mkdir()
            f=assets/"motion.js";s='const video={autoPlay:true};';f.write_text(s)
            with self.assertRaises(RuntimeError):p.patch_manual_history(root)
            self.assertEqual(f.read_text(),s)
