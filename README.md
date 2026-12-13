# Wine Core Fencer (`wine-core-fencer`)

Latency-focused CPU affinity & thread-fencing daemon for Wine / Proton games (e.g. `quakelive_steam`). Automatically inspects `/sys/devices/system/cpu` physical core and SMT/Hyper-Threading topology so you don't have to hand-tune CPU masks.

## What It Does

1. **Dynamic `/proc/interrupts` IRQ avoidance**: Scores every physical core + SMT sibling pair against live GPU (`nvidia`/`amdgpu`), USB (`xhci_hcd`), NIC, and NVMe hardware interrupt counts, placing the game's main render/input thread (`TID == PID`) and `wineserver` on the quietest zero-IRQ physical cores rather than hardcoded CPU indices.
2. **Isolates Hyper-Threading siblings & worker cores**: Fences background apps (`chrome`, `brave`, `steam`, `discord`, `pipewire`, `wireplumber`, `Xwayland`, `gnome-shell`, `ffmpeg`, `steam-extract`, etc.) onto remaining CPUs outside the physical cores + SMT siblings used by the game's render core, `wineserver`, and (on 6+ core CPUs) worker cores.
3. **Dedicated GL/Vulkan worker thread pinning**: On 8+ core CPUs with two worker cores, automatically detects the hottest secondary thread (e.g. NVIDIA `__GL_THREADED_OPTIMIZATIONS` or DXVK/Vulkan submission worker) via `/proc/<pid>/task/<tid>/stat` and dedicates the primary worker core exclusively to it, keeping auxiliary CEF/audio/IPC threads on the remaining worker core.
4. **Governor & priority**: Sets the `performance` CPU governor (via `gamemode/cpugovctl` if installed) and applies `-10` nice priority.

## Quick Start

```bash
install -Dm755 wine-core-fencer ~/.local/bin/wine-core-fencer
wine-core-fencer --print-layout
install -Dm644 wine-core-fencer.service ~/.config/systemd/user/wine-core-fencer.service
systemctl --user daemon-reload && systemctl --user enable --now wine-core-fencer.service
```

Customize target game binary with `--game-comm <comm>` or explicit core masks (`--render-core`, `--wine-core`, `--worker-cores`, `--bg-cpus`).

## License

GPL-3.0-or-later — [labs.yuup.com](https://yuup.com/labs)
