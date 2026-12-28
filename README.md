# Muse Dot

An Echo Dot 3 with clock (`doebrite`, MT8167) running Alpine Linux as its own [Muse gadget](https://github.com/facebookincubator/muse-gadget-sdk). No Amazon, no phone and no server in the loop.

- "Hey Muse" wake word on the device, live voice calls, and calls that end by themselves
- Timers and alarms that ring without Muse or the internet
- Tap the top while it rings: a timer stops, an alarm snoozes (motion sensor, read only while ringing)
- Clock, display queue and light ring that Muse can drive through 16 tools
- AirPlay speaker (classic AirPlay), volume buttons, hardware mute
- Starts by itself after a power cut

This unit was unlocked with [echo-mt8167-installer](https://github.com/Devily0204/echo-mt8167-installer) v1.0.4. **Unlocking and flashing can permanently brick a Dot.** This is one person's working device, not an installer.

## What is where

| Path | What |
|---|---|
| `build/overlay/` | Files laid over the Alpine root: our programs and config |
| `.../sbin/dot-panel` | Clock, ring, buttons; answers the tools |
| `.../lib/dot/dotcue.py` | Timers, alarms, display queue. Logic only, so it can be tested anywhere |
| `.../lib/dot/dottap.py` | Tap detection from the motion sensor |
| `.../opt/muse/dot_voice.py` | Wraps the SDK's voice call: ring states and hang-up rules |
| `.../opt/muse/sounddevice.py` | Stand-in for PortAudio |
| `.../sbin/dot-svc`, `etc/inittab` | Every service, restarted by BusyBox init |
| `build/dotpcm/dot-pcm.c` | Speaker mixer (voice, music, alarm sounds) and microphone reader |
| `build/dotpcm/tune.h` | Speaker tuning for music: filter, compressor and limiters |
| `build/mktuning.py` | Makes `tuning.bin` from the tuning in your own Dot's Fire OS backup. Without it music plays untuned |
| `build/mktools.py` | Writes the tool descriptions Muse reads |
| `build/perm/` | Initramfs with USB rescue, and the scripts that wrote slot A |
| `build/deploy.sh` | Copies changed programs to the Dot over Wi-Fi |
| `docs/hardware.md` | What we learned about the board |
| `upstream/` | Drafts for other projects. Nothing here has been sent |

## Everyday use

    python3 build/tests/test_dotcue.py && python3 build/tests/test_ending.py
    sh build/deploy.sh          # DOT=address if muse-dot.local doesn't resolve

`test_ending.py` and one check in `test_dotcue.py` need the SDK copied into `build/overlay/opt/muse/musegadget` (see below).

After changing `dot-pcm.c`, rebuild it with `build/dotpcm/mk.sh` in an `alpine:3.24` container and copy the result to `build/overlay/usr/local/sbin/`.

`build/tests/tunetest.c` and `mixtest.c` run the tuning and the music path without a sound card. Never write test audio to `/run/dot/music` while AirPlay is playing: the two streams get chopped together.

## Not in this repo

Add these to `build/overlay/` before building an image:

| File | From |
|---|---|
| `opt/muse/musegadget/` | muse-gadget-sdk `3611f2d`, `linux/src/musegadget` (keep our `data/guide.md`) |
| `usr/local/lib/libmuse_wakeword.so` | the same SDK, built by `build/mkww.sh` |
| `usr/local/sbin/dot-pcm` | `build/dotpcm/mk.sh` |
| `usr/local/sbin/{wpa_supplicant,wpa_cli,btbridge}` | techo5's crumpet build |
| `usr/local/sbin/adbd` | echo-mt8167-installer's recovery |
| `lib/dotmods/`, `lib/dotfw/` | Kernel modules and radio firmware: from techo5's crumpet build and your own Dot's backup |

Never commit the NAND backup, `tuning.bin` (Amazon's data), the Wi-Fi config, the SDK token or `pairing.json`. The pairing state **is** the gadget's identity, and whoever holds it can act as this device.

    git config core.hooksPath hooks   # once per clone: refuses secrets and binaries

## If it gets stuck

1. Three bad starts in a row bring up a root ADB rescue over USB.
2. Hold Action for 15 seconds while plugging in the power: fastboot, over the debug pads. From there the rescue can be started from memory, and `crumpet-bcb.sh activate b` goes back to Fire OS in slot B. The loader never changes slots by itself.

Keep the debug pad wires. They are the only way back in if both slots fail.

## Credits and licence

Two files are derived from [echo-mt8167-installer](https://github.com/Devily0204/echo-mt8167-installer), which had no overall licence when we used it (v1.0.4):

- `build/perm/init`: its setup and USB ADB code, with our own boot logic
- `build/overlay/usr/local/sbin/getprop`

Those parts remain their author's work, and no licence is granted for them here. Other credits are in [NOTICE.md](NOTICE.md). The rest of this repo has no licence chosen yet.

## Security

- USB on the debug pads gives root without a password. SSH takes one key only.
- Muse's commands run as the ordinary user `muse`, not root.
- Anyone on the home network can play to the AirPlay speaker.
