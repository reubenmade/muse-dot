# Credits

- `build/perm/init` and `build/overlay/usr/local/sbin/getprop` are derived from [echo-mt8167-installer](https://github.com/Devily0204/echo-mt8167-installer)'s recovery. That project had no overall licence file when we used it (v1.0.4), so those parts remain its author's and **no licence is granted for them here**. Both files say so at the top. If you are the author and want them changed or removed, please open an issue.
- `build/overlay/usr/local/sbin/dot-audio` uses mixer values from [techo5](https://github.com/HuskerMinion/techo5) (MIT, Copyright (c) 2026 TECHO5 contributors). `build/dotpcm/tune.h` follows the design of its `asp` package. `build/perm/mkboot.py` calls tools from techo5-dot and echo-mt8167-installer.
- `build/overlay/opt/muse/dot_voice.py` and `sounddevice.py` work with [muse-gadget-sdk](https://github.com/facebookincubator/muse-gadget-sdk) (Apache 2.0, Copyright (c) Meta Platforms, Inc. and affiliates), which is not included.
