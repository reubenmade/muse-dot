Title: Success report: Echo Dot 3 with clock (doebrite), NS65751/8888N

v1.0.4 worked on an Echo Dot 3 with clock.

- **Device:** `doebrite`, board `doebrite-pvt`
- **Fire OS:** NS65751/8888N in the active slot (B), NS6575/8349N in slot A
- **LK:** `6f7225e-20230406_233331`
- **Host:** Ubuntu, Linux 6.8, x86-64
- **Wiring:** D+ to TM5, D- to TM4, GND to TM1, 5V left off, power from its own adapter

What I ran:

1. Mode 0 backup: all 18 partitions, hashes matched.
2. `--root-adb --block-ota`, on slot B. Root ADB came up after the restart.
3. Later, my own boot image in slot A using `doebrite_bootchain.wrap_boot_image`, then switched the active slot. It starts by itself after a power cut.

From root, the ring (`0-003f/frame`) and the clock (`0-0030/frame`, plus `brightness`) both work through sysfs.

One thing to know: `crumpet-flash.sh system_a` accepts only SquashFS, so a UBIFS system image has to be written with `ubiupdatevol`. It stops before writing anything.
