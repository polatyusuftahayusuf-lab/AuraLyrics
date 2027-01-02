"""Tauri pipe checks, independent of Spotify and the current desktop session."""
from io import BytesIO, StringIO
import json
import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace

import auralyrics_v10 as app


class ServiceTests(unittest.TestCase):
    def test_pipe_preserves_multiline_turkish(self):
        payload = {'title': 'Şehir\nYıldız', 'cover': 'a' * 50000, 'lines': [{'text': 'Gözlerinde'}]}
        bridge = app.StateBridge(app.AudioBeatMonitor(), {})
        bridge.window = app.ServicePipe()
        with patch.object(app.sys, 'stdout', StringIO()) as output:
            bridge._send('updateState', payload)
        lines = output.getvalue().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0]), ['updateState', payload])

    def test_preview_handles_bad_request_and_restores(self):
        stream = SimpleNamespace(buffer=BytesIO(b'bad json\n["unknown", []]\n["desktop_active",[true]]\n["desktop_active",[false]]\n["set_global_offset",[0.4]]\n'))
        with patch.object(app.sys,'argv',['AuraMedia.exe','--service','0','--preview']), \
             patch.object(app.sys,'stdin',stream), patch.object(app,'log'), \
             patch.object(app,'load_settings',return_value={}), patch.object(app,'save_settings') as save, \
             patch.object(app,'set_keep_awake') as awake, patch.object(app.StateBridge,'start_threads') as start:
            app.serve()
        start.assert_called_once_with(True)
        self.assertEqual(save.call_args.args[0]['globalOffset'],0.4)
        awake.assert_called_with(False)

    @unittest.skipUnless(app.IS_WIN,'Windows hotkey')
    def test_short_hotkey_uses_message_in_desktop_mode(self):
        bridge = app.StateBridge(app.AudioBeatMonitor(), {})
        bridge.desktop_active = True
        user = Mock()
        user.GetAsyncKeyState.return_value=0
        user.RegisterHotKey.return_value=1
        user.PeekMessageW.return_value=1
        with patch.object(app.ctypes.windll,'user32',user), \
             patch.object(bridge,'_send',side_effect=lambda *_:setattr(bridge,'running',False)) as send:
            bridge._hotkey_loop()
        send.assert_called_once_with('setClickThroughState',False)
        self.assertFalse(bridge.desktop_active)
        user.UnregisterHotKey.assert_called_once_with(None,11)
