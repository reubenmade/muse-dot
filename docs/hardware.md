# Echo Dot 3 with clock (`doebrite`): what we found

Everything here was seen on one unit on 2026-12-28 (board `doebrite-pvt`, Fire OS NS65751/8888N in the active slot) unless marked otherwise.

## Parts

| Part | Chip | Where |
|---|---|---|
| Light ring, 12 RGB | IS31FL3236 | i2c 0-003f |
| Clock | LP5036 | i2c 0-0030 |
| Light sensor | TSL2572 | i2c 0-0039 |
| Accelerometer | LIS2DW12 | i2c 0-0019 |
| Microphone ADCs, 4 mics | 2 x TLV320AIC3101 | i2c 0-0018, 0-001a |
| Speaker amplifier | TAS2770 | i2c 2-0044 |
| Wi-Fi and Bluetooth | MT7668 | SDIO |

About 232 MB of usable RAM, two cores online when measured, kernel 4.4.22+ (armv7). No clock chip, so the time is unknown after a power cut until the network answers.

## Clock and ring

Both take 36 bytes as hex in `/sys/bus/i2c/devices/<address>/frame`. The kernel scales the values, so they read back differently.

- Ring: 12 lights x R, G, B.
- Clock: each digit is seven bytes, segments a to g, starting at 2, 9, 18 and 25. The colon is 16 and 17. This matches techo5's Dot 4 clock map.
- Clock `brightness`: 12 bytes as hex.
- Write 0 to the ring's `boot_animation` first, or the start-up swirl keeps running.

## Buttons

Volume and Action: `event3`. Mute: `event1`, a hardware latch. Its state is in `/sys/devices/platform/gpio-privacy/state`. Muted microphones give digital silence.

## Kernel traps

- **A DL1 playback buffer of 36 KB or less panics the kernel.** `dot-pcm` sets the size exactly and refuses anything smaller. Speaker is `hw:0,6` at 96 kHz S16 stereo only.
- No SysV IPC, so ALSA's dmix and dsnoop can't work.
- Android network permissions: a program that isn't root needs group 3003 to open sockets.
- No devtmpfs: create the device nodes yourself.

## Storage

Raw NAND with UBI. Slots A and B are picked by a record in `misc`; the loader never falls back to the other slot. Each system volume is 538 blocks of 253,952 bytes. The installer's `crumpet-flash.sh` accepts only SquashFS for system volumes; `build/perm/write-a.sh` repeats its checks and writes UBIFS with `ubiupdatevol`.

A boot image for this board must go through the installer's `doebrite_bootchain.wrap_boot_image`.

`reboot` worked from a normal start. It did not come back from a system started from memory over fastboot, probably because that kernel command line turns the watchdog driver off (not confirmed).
