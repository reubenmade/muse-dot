import asyncio
import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from test_voice_call import FRAME_BYTES, Output, VoiceCall, admit, chunk, connected, line, next_event, source


def _run(events, seconds=1.5):
    async def scenario():
        async with connected(register_device=False) as (session, vm, unused):
            call = VoiceCall(session, device_id="gadget-synthetic", idle_timeout=0.2)
            task = asyncio.create_task(call.run(source(b"\0" * FRAME_BYTES), Output()))
            media, start = await admit(vm)
            async def noise():
                while events:
                    await chunk(vm, media, line({"type": "input_audio_buffer.speech_started"}))
                    await asyncio.sleep(0.1)
            n = asyncio.create_task(noise())
            async def drain():
                while True: await next_event(vm)
            t0 = asyncio.get_running_loop().time()
            d = asyncio.create_task(drain())
            while not call.reason and asyncio.get_running_loop().time() - t0 < seconds:
                await asyncio.sleep(0.02)
            out = call.reason, round(asyncio.get_running_loop().time() - t0, 2)
            for t in (n, d, task): t.cancel()
            await asyncio.gather(n, d, task, return_exceptions=True)
            return out
    return asyncio.run(scenario())


def test_quiet(): r = _run(False); print("quiet:", r); assert r[0] == "idle_timeout"
def test_noise(): r = _run(True); print("speech_started every 0.1 s, no turns:", r); assert r[0] == "idle_timeout"
