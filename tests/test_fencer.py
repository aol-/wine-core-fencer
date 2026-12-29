import importlib.machinery
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


wcf = _load_module("wine_core_fencer_mod", REPO_ROOT / "wine-core-fencer")
guard = _load_module("ffmpeg_game_guard_mod", REPO_ROOT / "ffmpeg-game-guard")


SYNTHETIC_9800X3D_SIBLINGS = [
    "0,8",
    "1,9",
    "2,10",
    "3,11",
    "4,12",
    "5,13",
    "6,14",
    "7,15",
]

SYNTHETIC_9800X3D_INTERRUPTS = """\
            CPU0       CPU1       CPU2       CPU3       CPU4       CPU5       CPU6       CPU7       CPU8       CPU9       CPU10      CPU11      CPU12      CPU13      CPU14      CPU15
  73:          0          0          0          0          0          0          0          0          0          0          0          0          0    6381304          0          0  IR-PCI-MSIX-0000:7a:00.4    0-edge      xhci_hcd
  97:    9312527          0          0          0          0          0          0          0          0          0          0          0          0          0          0          0  IR-PCI-MSIX-0000:14:00.0    0-edge      xhci_hcd
 106:          0          0   63771297          0          0          0          0          0          0          0          0          0          0          0          0          0  IR-PCI-MSI-0000:01:00.0     0-edge      nvidia
 130:          0     595549          0     510482         16         19     727479     528476     751516          0     696810          0    1410774    1437137          0          0  IR-PCI-MSIX-0000:02:00.0    1-edge      nvme0q1
 170:          0          0          0          0          0          0          0          0          0          0       3722          0          0          0          0          0  IR-PCI-MSI-0000:7a:00.6     0-edge      snd_hda_intel:card1
 171:          0          0          0          0          0          0          0          0          0          0          0          0   89826346          0          0          0  IR-PCI-MSIX-0000:0e:00.0    0-edge      enp14s0
"""


class TestCpuLayout(unittest.TestCase):
    def test_9800x3d_layout_and_batch_cpus(self):
        layout = wcf.detect_cpu_layout(
            thread_siblings=SYNTHETIC_9800X3D_SIBLINGS,
            interrupts_text=SYNTHETIC_9800X3D_INTERRUPTS,
        )
        self.assertEqual(layout["render_core"], "3")
        self.assertEqual(layout["wine_core"], "7")
        self.assertEqual(layout["worker_cores"], "1,6")
        self.assertEqual(layout["bg_cpus"], "0,2,4-5,8,10,12-13")
        self.assertEqual(layout["batch_cpus"], "4-5")
        self.assertEqual(layout["all_cpus"], "0-15")

    def test_4core_smt_fallback(self):
        sibs = ["0,4", "1,5", "2,6", "3,7"]
        irqs = """\
            CPU0  CPU1  CPU2  CPU3  CPU4  CPU5  CPU6  CPU7
  10:       5000     0     0     0     0     0     0     0  IR-PCI-MSI nvidia
  11:          0  2000     0     0     0     0     0     0  IR-PCI-MSI xhci_hcd
"""
        layout = wcf.detect_cpu_layout(thread_siblings=sibs, interrupts_text=irqs)
        self.assertEqual(layout["render_core"], "2")
        self.assertEqual(layout["wine_core"], "3")
        self.assertEqual(layout["worker_cores"], "1")
        # On 4-core CPUs (<6 cores), worker SMT sibling is not isolated; bg covers core0 & core1
        self.assertEqual(layout["bg_cpus"], "0-1,4-5")
        # Batch selects quietest sibling of the lower-IRQ bg core (core1 -> CPU 5)
        self.assertEqual(layout["batch_cpus"], "5")
        self.assertEqual(layout["all_cpus"], "0-7")

    def test_6core_smt_layout(self):
        sibs = ["0,6", "1,7", "2,8", "3,9", "4,10", "5,11"]
        irqs = """\
            CPU0  CPU1  CPU2  CPU3  CPU4  CPU5  CPU6  CPU7  CPU8  CPU9  CPU10 CPU11
  10:       9000     0     0     0     0     0     0     0     0     0     0     0  IR-PCI-MSI nvidia
  11:          0  5000     0     0     0     0     0     0     0     0     0     0  IR-PCI-MSI xhci_hcd
  12:          0     0  3000     0     0     0     0     0     0     0     0     0  IR-PCI-MSI enp14s0
"""
        layout = wcf.detect_cpu_layout(thread_siblings=sibs, interrupts_text=irqs)
        self.assertEqual(layout["render_core"], "3")
        self.assertEqual(layout["wine_core"], "4")
        self.assertEqual(layout["worker_cores"], "5")
        self.assertEqual(layout["bg_cpus"], "0-2,6-8")
        # Core2 has 0 GPU/USB IRQs (only NIC on CPU 2), quietest sibling is CPU 8
        self.assertEqual(layout["batch_cpus"], "8")
        self.assertEqual(layout["all_cpus"], "0-11")


class TestProcessClassification(unittest.TestCase):
    def test_tier_precedence_and_descendant_quarantine(self):
        procs = {
            1: wcf.ProcInfo(1, 0, "systemd", "/usr/lib/systemd/systemd"),
            100: wcf.ProcInfo(100, 1, "gnome-shell", "/usr/bin/gnome-shell"),
            101: wcf.ProcInfo(101, 100, "Xwayland", "/usr/bin/Xwayland :0"),
            102: wcf.ProcInfo(102, 1, "pipewire-pulse", "/usr/bin/pipewire-pulse"),
            200: wcf.ProcInfo(200, 1, "antigravity-app", "/opt/Antigravity/antigravity-app"),
            201: wcf.ProcInfo(201, 200, "language_server", "/opt/Antigravity/resources/bin/language_server"),
            202: wcf.ProcInfo(202, 201, "bash", "bash -c run_heavy_script"),
            203: wcf.ProcInfo(203, 202, "python3", "python3 heavy_worker.py"),
            204: wcf.ProcInfo(204, 202, "ffmpeg", "ffmpeg -y -v error -i clip.mp4 out.png"),
            300: wcf.ProcInfo(300, 1, "steam", "/home/user/.local/share/Steam/steam"),
            301: wcf.ProcInfo(301, 300, "wineserver", "wineserver"),
            302: wcf.ProcInfo(302, 300, "quakelive_steam", "quakelive_steam.exe"),
            400: wcf.ProcInfo(400, 1, "chrome", "/opt/google/chrome/chrome"),
        }
        children = {
            0: [1],
            1: [100, 102, 200, 300, 400],
            100: [101],
            200: [201],
            201: [202],
            202: [203, 204],
            300: [301, 302],
        }
        tiers = wcf.classify_processes(
            procs=procs,
            children_map=children,
            game_pid=302,
            ws_pid=301,
            compositor_comms={"gnome-shell", "Xwayland"},
            bg_regex=wcf.re.compile(wcf.DEFAULT_BG_PATTERN + "|antigravity|language_server", wcf.re.IGNORECASE),
            batch_regex=wcf.re.compile(wcf.DEFAULT_BATCH_PATTERN, wcf.re.IGNORECASE),
            agent_runner_regex=wcf.re.compile(wcf.DEFAULT_AGENT_RUNNER_PATTERN, wcf.re.IGNORECASE),
            self_pid=999,
        )
        # Game, wineserver, and ancestor steam (300) are protected from demotion
        self.assertIn(302, tiers["protected"])
        self.assertIn(301, tiers["protected"])
        self.assertIn(300, tiers["protected"])
        # Compositor and audio take Tier 2 precedence over --bg-pattern
        self.assertEqual(tiers["compositor"], {100, 101})
        self.assertEqual(tiers["audio"], {102})
        # language_server + bash + python3 + ffmpeg all quarantined in Tier 4 batch
        self.assertEqual(tiers["batch"], {201, 202, 203, 204})
        # antigravity-app UI and chrome stay in Tier 3 bg
        self.assertEqual(tiers["bg"], {200, 400})


class TestFfmpegGameGuard(unittest.TestCase):
    def test_rewrite_vod_reviewer_tile(self):
        args = [
            "-y", "-v", "error", "-i", "clip.mp4",
            "-vf", "fps=6/11.5,scale=426:240,tile=3x2",
            "-frames:v", "1", "/tmp/out.png",
        ]
        out = guard.rewrite_ffmpeg_args(args)
        self.assertEqual(
            out,
            [
                "-filter_threads", "1", "-filter_complex_threads", "1",
                "-y", "-v", "error", "-threads", "1", "-i", "clip.mp4",
                "-threads", "1", "-vf", "fps=6/11.5,scale=426:240,tile=3x2",
                "-frames:v", "1", "/tmp/out.png",
            ],
        )
        self.assertFalse(guard.is_stream_copy(args))

    def test_rewrite_multi_input_audio_video(self):
        args = ["-y", "-i", "v.mp4", "-i", "a.wav", "-c:v", "libx264", "out.mp4"]
        out = guard.rewrite_ffmpeg_args(args)
        self.assertEqual(
            out,
            [
                "-filter_threads", "1", "-filter_complex_threads", "1",
                "-y", "-threads", "1", "-i", "v.mp4",
                "-threads", "1", "-i", "a.wav",
                "-threads", "1", "-c:v", "libx264", "out.mp4",
            ],
        )

    def test_rewrite_bare_probe_no_trailing_threads(self):
        args = ["-i", "clip.mp4"]
        out = guard.rewrite_ffmpeg_args(args)
        self.assertEqual(
            out,
            ["-filter_threads", "1", "-filter_complex_threads", "1", "-threads", "1", "-i", "clip.mp4"],
        )

    def test_info_and_explicit_threads_untouched(self):
        self.assertEqual(guard.rewrite_ffmpeg_args(["-version"]), ["-version"])
        self.assertEqual(guard.rewrite_ffmpeg_args(["-encoders"]), ["-encoders"])
        explicit = ["-y", "-threads", "4", "-i", "clip.mp4", "out.mp4"]
        self.assertEqual(guard.rewrite_ffmpeg_args(explicit), explicit)

    def test_stream_copy_detection(self):
        copy_args = ["-y", "-loglevel", "error", "-i", "temp.mpd", "-c", "copy", "tmp.mp4"]
        self.assertTrue(guard.is_stream_copy(copy_args))
        filtered_copy = ["-y", "-i", "in.mp4", "-vf", "scale=1280:720", "-c:a", "copy", "out.mp4"]
        self.assertFalse(guard.is_stream_copy(filtered_copy))

    def test_detect_game_state_from_json(self):
        with tempfile.TemporaryDirectory() as td:
            sf = Path(td) / "wine-core-fencer.json"
            sf.write_text(
                json.dumps(
                    {
                        "active": True,
                        "game_comm": "quakelive_steam",
                        "game_pid": 4242,
                        "updated_at": 1000.0,
                        "layout": {"batch_cpus": "4-5"},
                    }
                ),
                encoding="utf-8",
            )
            active, cpus = guard.detect_game_state(state_file=sf, games_env="", now=1001.0)
            self.assertTrue(active)
            self.assertEqual(cpus, {4, 5})


if __name__ == "__main__":
    unittest.main()
