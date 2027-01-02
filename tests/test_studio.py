"""Offline regression tests for the Windows media to WebView bridge."""
import asyncio
from datetime import timedelta
import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import auralyrics_v10 as aura


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.bridge = aura.StateBridge(aura.AudioBeatMonitor(), {"globalOffset": 1.25})
        self.bridge.last_key = "A||B"
        self.bridge.title = "B"
        self.bridge.artist = "A"
        self.bridge.track_offsets["A||B"] = -0.25

    def push(self):
        def receive(js):
            self.bridge.running = False
            self.message = js

        self.bridge.running = True
        self.bridge.window = SimpleNamespace(evaluate_js=receive)
        with patch.object(aura.time, "sleep", side_effect=[None, AssertionError("missing push")]):
            self.bridge._push_loop()
        return self.message.split("updateState(")[1].removesuffix(");")

    def test_first_push_and_ready_without_lyrics(self):
        initial = json.loads(self.push())
        self.assertEqual(initial["lines"], [])
        self.assertEqual(initial["cover"], "")
        self.assertIsNone(initial["accent"])
        self.assertEqual(initial["lyricStatus"], "loading")
        self.bridge._lyrics_ready_key = "A||B"
        ready = json.loads(self.push())
        self.assertEqual(ready["lyricStatus"], "ready")
        self.assertEqual(ready["lines"], [])
        self.assertNotIn("cover", ready)
        self.assertNotIn("lines", json.loads(self.push()))

    def test_enhanced_lyrics_delivered_once(self):
        self.bridge.lyrics = aura.parse_lrc("[offset:-100]\n[00:01.00]<00:01.20>Bir <00:02.00>iki")
        self.bridge._lyrics_ready_key = "A||B"
        first = json.loads(self.push())["lines"][0]
        self.assertEqual(first["wtimes"], [1.1, 1.9])
        self.assertEqual(first["text"], "Bir iki")
        self.assertNotIn("lines", json.loads(self.push()))

    def test_seek_is_independent_of_lyric_offsets(self):
        self.bridge.clock_pos = 10
        self.bridge.duration = 11
        initial = json.loads(self.push())
        self.assertEqual(initial["pos"], 10)
        self.assertEqual(initial["trackOffset"], -.25)
        self.bridge.clock_pos = 13
        self.assertEqual(self.bridge._estimated_pos(), 11)

    def test_disconnect_clears_metadata_and_commands(self):
        self.bridge.cover_b64 = "old"
        self.bridge.queue_media_command("next")
        self.bridge._disconnect()
        self.bridge.queue_media_command("prev")
        self.assertFalse(self.bridge.cover_b64)
        self.assertFalse(self.bridge._cmd_queue)
        self.assertEqual({"disconnected": True}, json.loads(self.push()))
        self.assertFalse(self.bridge._disconnect_pending)

    @unittest.skipUnless(aura.IS_WIN, "Windows SMTC")
    def test_absolute_seek_and_relative_seek(self):
        from winrt.windows.media import control
        session = Mock(source_app_user_model_id="Spotify")
        session.try_change_playback_position_async = AsyncMock()
        session.try_get_media_properties_async = AsyncMock(return_value=SimpleNamespace(title="B", artist="A"))
        session.get_timeline_properties.return_value = SimpleNamespace(
            position=timedelta(seconds=10), end_time=timedelta(seconds=50), last_updated_time=None)
        manager = Mock()
        manager.get_current_session.return_value = session
        self.bridge.clock_pos = 10
        self.bridge.queue_media_command("seek", 80)
        self.bridge.queue_media_command("seek_delta", -15)

        async def stop(_):
            self.bridge.running = False

        with patch.object(control, "GlobalSystemMediaTransportControlsSessionManager") as fake, \
             patch.object(asyncio, "sleep", stop):
            fake.request_async = AsyncMock(return_value=manager)
            asyncio.run(self.bridge._smtc_async())
        self.assertEqual(self.bridge.player, "Spotify")
        self.assertEqual([c.args[0] for c in session.try_change_playback_position_async.await_args_list],
                         [500_000_000, 0])

    def test_settings_and_click_through_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "test.json"
            with patch.object(aura, "SETTINGS_PATH", target):
                aura.save_settings({"clickThrough": True, "mode": "light", "pinnedStyles": ["wall"]})
                result = aura.load_settings()
                self.assertFalse(result["clickThrough"])
                self.assertEqual(result["mode"], "light")
                self.assertEqual(result["pinnedStyles"], ["wall"])


if __name__ == "__main__":
    unittest.main()
