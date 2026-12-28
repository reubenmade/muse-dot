# Upstream drafts

**Nothing here has been sent.** Each needs Reuben's OK first. Checked on 2026-12-28.

| Where | What | How sure | Files |
|---|---|---|---|
| muse-gadget-sdk | PR: an unset hostname shows as "(none)" in the app | Seen on the Dot; fix and test ready against `ec9b07c`. Needs Meta's CLA | `muse-gadget-sdk-hostname.*` |
| muse-gadget-sdk | Issue: background speech can hold a call open past `--idle-timeout` | Mechanism reproduced against `ec9b07c`; one 86 s real call fits it, but its events weren't logged | `muse-gadget-sdk-idle.md`, `-idle-repro.py` |
| echo-mt8167-installer | Report: `doebrite` on NS65751/8888N works, Linux host | Confirmed on one unit | `installer-doebrite-report.md` |
| techo5-dot | Hardware notes for `doebrite` | Confirmed on one unit; techo5 itself was never run on it | `../docs/hardware.md`, trimmed |
| bboe/firebreak #318, echo-dot-assist `MODELS.md` | Point to the installer report once it is public | Read their current text first | none yet |

Not worth sending: UBIFS refused by `crumpet-flash.sh` (deliberate check, our need was unusual), the PortAudio stand-in, and the restart hang after a memory boot (cause not confirmed).
