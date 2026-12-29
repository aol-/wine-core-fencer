# Wine Core Fencer (`wine-core-fencer`)

Latency-focused CPU affinity, compositor priority protection, and `SCHED_IDLE` batch/agent quarantine daemon for Wine / Proton games (e.g. `quakelive_steam`). Automatically inspects `/sys/devices/system/cpu` physical core + SMT topology and live `/proc/interrupts` counters so you don't have to hand-tune CPU masks.

## What It Does (`v1.5.0`)

1. **Dynamic `/proc/interrupts` IRQ avoidance**: Scores every physical core + SMT sibling pair against live GPU (`nvidia`/`amdgpu`), USB (`xhci_hcd`), NIC, and NVMe hardware interrupt counts, placing the game's main render/input thread (`TID == PID`) and `wineserver` on the quietest zero-IRQ physical cores rather than hardcoded CPU indices.
2. **Isolates Hyper-Threading siblings & worker cores**: Dedicates the primary worker core exclusively to the hottest secondary GL/Vulkan driver thread via `/proc/<pid>/task/<tid>/stat` and fences all non-game processes off game physical cores and SMT siblings.
3. **Display compositor & audio priority protection**: Boosts `Xwayland` / `gnome-shell` / `kwin_wayland` / `gamescope` to `--nice` (`-10`) during matches while preserving `pipewire` / `pipewire-pulse` / `wireplumber` priorities, and clamps negative-nice Electron/Chromium background tabs (`NI=-8`) back to `0` so browsers and IDE windows cannot preempt frame presentation or 1000Hz mouse input.
4. **IRQ-isolated `batch_cpus` & `SCHED_IDLE` agent/batch quarantine**: Sub-partitions background cores so GPU/USB/Audio IRQ cores stay untouched by heavy compute, quarantines batch encoders, compilers, and AI/CLI tool-runners (`language_server`, `ffmpeg`, `cargo`, etc.) plus their entire descendant process trees onto `batch_cpus` at `SCHED_IDLE`, `nice +19`, and `IOPRIO_CLASS_IDLE` via zero-fork in-process syscalls (`0.5s` poll), and cleanly restores full `all_cpus` workstation speed when the game exits.
5. **Mid-match `ffmpeg-game-guard` shim**: Optional zero-overhead `PATH` wrapper (`~/.local/bin/ffmpeg` & `ffprobe`) that passes straight through at full speed when idle, and automatically caps `-threads 1` / `-filter_threads 1` and serializes concurrent decode/encode jobs 1-at-a-time via an inherited `flock` (while letting lightweight `-c copy` remuxes bypass the queue) during an active match.

## Quick Start

```bash
install -Dm755 wine-core-fencer ~/.local/bin/wine-core-fencer
install -Dm755 ffmpeg-game-guard ~/.local/bin/ffmpeg-game-guard
ln -sf ~/.local/bin/ffmpeg-game-guard ~/.local/bin/ffmpeg
ln -sf ~/.local/bin/ffmpeg-game-guard ~/.local/bin/ffprobe

wine-core-fencer --print-layout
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
