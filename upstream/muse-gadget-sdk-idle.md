Title: linux: voice-call never reaches --idle-timeout while speech_started events keep arriving

`VoiceCall._receive` sets `_activity` on every `input_audio_buffer.speech_started`, whether or not a turn or a reply follows. In a room with a television or other people talking, those events can keep arriving, so the idle timer never expires.

**Reproduction** (at `ec9b07c`, test attached, using the helpers in `tests/test_voice_call.py`): with `idle_timeout=0.2` and no turns or replies,

- no events: the call ends with `idle_timeout` after 0.21 s
- `speech_started` every 0.1 s: still open after 1.5 s, when the test stops

**On a device:** a `--live --wake-word --idle-timeout 20` call on a small speaker in a normal room stayed open for 86 s, with long gaps in Muse's replies, until I ended it by hand. I wasn't logging event types at the time, so I can't show that this was the cause.

**Possible fix:** let `speech_started` extend the window only up to a limit measured from the last reply audio or settled turn. I'm doing that in a wrapper (6 s after the last reply audio, never past 20 s because of speech alone). Happy to send a PR if you agree with the approach, or is the current behaviour intended?
