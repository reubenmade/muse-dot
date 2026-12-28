Title: linux: don't register an unset hostname as the gadget's name

On a Linux system that never sets a hostname, `socket.gethostname()` returns `(none)`. The service registers that as `display_name`, so the Muse app lists the gadget as "(none)". I hit this on a minimal Alpine image.

This uses the model name ("Linux gadget") when the hostname is empty or `(none)`. Any real hostname is unchanged. Added a test.
