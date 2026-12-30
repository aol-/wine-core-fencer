# Wine Core Fencer (`wine-core-fencer`)

Latency-focused CPU affinity, CCD/L3 cache-complex topology auto-detection, compositor priority protection, and `SCHED_IDLE` batch/agent quarantine daemon for Wine / Proton games (e.g. `quakelive_steam`). Automatically inspects `/sys/devices/system/cpu` physical core + SMT + L3 cache-complex topology and live `/proc/interrupts` counters so you don't have to hand-tune CPU masks.

## What It Does (`v1.6.0`)

1. **Sysfs CCD / L3 cache-complex topology auto-detection (`v1.6.0`)**: Reads `/sys/devices/system/cpu/cpu*/cache/index*/{level,size,shared_cpu_list}` to identify single-CCD and multi-CCD topologies (e.g. AMD 3D V-Cache `9950X3D`/`7950X3D` with asymmetric 96 MB vs. 32 MB L3 domains). Pins the game's render thread, `wineserver`, and GL/Vulkan worker threads inside the largest-L3 / lowest-IRQ primary CCD so game threads share L3 with zero cross-CCD hops, while fencing `batch_cpus` and `ffmpeg-game-guard` onto secondary CCD cores.
2. **Dynamic `/proc/interrupts` IRQ avoidance**: Scores every physical core + SMT sibling pair against live GPU (`nvidia`/`amdgpu`), USB (`xhci_hcd`), NIC, and NVMe hardware interrupt counts, placing the game's main render/input thread (`TID == PID`) and `wineserver` on the quietest zero-IRQ physical cores rather than hardcoded CPU indices.
3. **Isolates Hyper-Threading siblings & worker cores**: Dedicates the primary worker core exclusively to the hottest secondary GL/Vulkan driver thread via `/proc/<pid>/task/<tid>/stat` and fences all non-game processes off game physical cores and SMT siblings.
4. **Display compositor & audio priority protection**: Boosts `Xwayland` / `gnome-shell` / `kwin_wayland` / `gamescope` to `--nice` (`-10`) during matches while preserving `pipewire` / `pipewire-pulse` / `wireplumber` priorities, and clamps negative-nice Electron/Chromium background tabs (`NI=-8`) back to `0` so browsers and IDE windows cannot preempt frame presentation or 1000Hz mouse input.
5. **IRQ-isolated `batch_cpus` & `SCHED_IDLE` agent/batch quarantine**: Sub-partitions background/secondary-CCD cores so GPU/USB/Audio IRQ cores stay untouched by heavy compute, quarantines batch encoders, compilers, and AI/CLI tool-runners (`language_server`, `ffmpeg`, `cargo`, etc.) plus their entire descendant process trees onto `batch_cpus` at `SCHED_IDLE`, `nice +19`, and `IOPRIO_CLASS_IDLE` via zero-fork in-process syscalls (`0.5s` poll), and cleanly restores full `all_cpus` workstation speed when the game exits.
6. **Live `--status [--json]` core-affinity table (`v1.6.0`)**: Read-only diagnostic view printing detected L3/CCD domains, active/idle state, and a live per-process affinity/policy/nice table (`PINNED`, `FENCED`, `DRIFT`, `IDLE`, `RESTRICTED`) across all tracked tiers.
7. **Mid-match `ffmpeg-game-guard` shim**: Optional zero-overhead `PATH` wrapper (`~/.local/bin/ffmpeg` & `ffprobe`) that passes straight through at full speed when idle, automatically targets secondary-CCD cores (via daemon state or standalone sysfs L3 fallback), caps `-threads 1` / `-filter_threads 1`, and serializes concurrent decode/encode jobs 1-at-a-time via an inherited `flock` (while letting lightweight `-c copy` remuxes bypass the queue) during an active match.

## Quick Start

```bash
install -Dm755 wine-core-fencer ~/.local/bin/wine-core-fencer
install -Dm755 ffmpeg-game-guard ~/.local/bin/ffmpeg-game-guard
ln -sf ~/.local/bin/ffmpeg-game-guard ~/.local/bin/ffmpeg
ln -sf ~/.local/bin/ffmpeg-game-guard ~/.local/bin/ffprobe

wine-core-fencer --print-layout --json
wine-core-fencer --status
install -Dm644 wine-core-fencer.service ~/.config/systemd/user/wine-core-fencer.service
systemctl --user daemon-reload && systemctl --user enable --now wine-core-fencer.service
```

Customize target game binary with `--game-comm <comm>` or explicit core masks (`--render-core`, `--wine-core`, `--worker-cores`, `--bg-cpus`, `--batch-cpus`), or run a single evaluation pass with `--once`.

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

GPL-3.0-or-later — [labs.yuup.com](https://labs.yuup.com)
