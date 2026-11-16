# Wine Core Fencer (`wine-core-fencer`)

Latency-focused CPU affinity & thread-fencing daemon for Wine / Proton games (e.g. `quakelive_steam`). Automatically inspects `/sys/devices/system/cpu` physical core and SMT/Hyper-Threading topology so you don't have to hand-tune CPU masks.

## What It Does

1. **Avoids Core 0 interrupts**: Reserves Physical Core 1 for `wineserver` and Physical Core 2 for the game's main render/input thread (`TID == PID`), leaving CPU 0 free for GPU and USB hardware interrupts.
2. **Isolates Hyper-Threading siblings**: Fences background apps (`chrome`, `brave`, `steam`, `discord`, `pipewire`, `wireplumber`, `Xwayland`, `gnome-shell`, etc.) onto remaining CPUs outside the physical cores + SMT siblings used by the game and `wineserver`.
3. **Worker thread spread**: Pins secondary game/CEF/audio threads onto separate cores.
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
