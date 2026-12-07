import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.machinery import SourceFileLoader
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "image/rootfs"
sys.path.insert(0, str(ROOT / "usr/lib/vela"))
import midnight_core as m


class Tools(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name).resolve() / "home"
        self.home.mkdir()
        self.settings = {}
        self.box = m.Toolbox(self.home, confirm=lambda q: False, run=self.fake)

    def tearDown(self):
        self.tmp.cleanup()

    def fake(self, cmd, **kw):
        out = ""
        if cmd[:2] == ["gsettings", "get"]:
            out = self.settings.get(cmd[3], "'old'")
        elif cmd[:2] == ["gsettings", "set"]:
            self.settings[cmd[3]] = cmd[4]
        else:
            raise AssertionError(f"unexpected command {cmd}")
        return subprocess.CompletedProcess(cmd, 0, out, "")

    def call(self, tool, **args):
        return self.box.call(tool, args)

    def test_write_and_undo(self):
        self.call("write_file", path="a.txt", content="one")
        self.call("write_file", path="a.txt", content="two")
        self.call("undo")
        self.assertEqual((self.home / "a.txt").read_text(), "one")
        self.call("undo")
        self.assertFalse((self.home / "a.txt").exists())

    def test_cannot_leave_home(self):
        os.symlink(self.tmp.name, self.home / "out")
        for p in ("/etc/passwd", "../x", "out/x"):
            self.assertTrue(self.call("write_file", path=p, content="x").startswith("refused"), p)

    def test_secrets_unreadable(self):
        (self.home / ".ssh").mkdir()
        (self.home / ".ssh/id").write_text("secret")
        os.symlink(self.home / ".ssh/id", self.home / "innocent")
        for p in (".ssh/id", "innocent"):
            self.assertTrue(self.call("read_file", path=p).startswith("refused"), p)

    def test_autorun_files_need_yes(self):
        for p in (".bashrc", ".config/autostart/x.desktop", "bin/ls"):
            self.assertTrue(self.call("write_file", path=p, content="x").startswith("refused"), p)
        self.box.confirm = lambda q: True
        self.assertTrue(self.call("write_file", path=".bashrc", content="x").startswith("wrote"))

    def test_move_into_hidden_needs_yes(self):
        (self.home / "x").write_text("x")
        self.assertTrue(self.call("move", source="x", destination=".bashrc").startswith("refused"))

    def test_trash_and_undo(self):
        (self.home / "n.txt").write_text("keep")
        self.assertTrue(self.call("trash", path="n.txt").startswith("moved to Trash"))
        self.assertFalse((self.home / "n.txt").exists())
        self.assertTrue(self.call("undo").startswith("undone"))
        self.assertEqual((self.home / "n.txt").read_text(), "keep")

    def test_folders_holding_secrets_cannot_be_moved(self):
        (self.home / ".local/share/keyrings").mkdir(parents=True)
        self.box.confirm = lambda q: True
        self.assertTrue(self.call("move", source=".local", destination="x").startswith("refused"))

    def test_home_cannot_be_trashed(self):
        self.assertTrue(self.call("trash", path=".").startswith("refused"))

    def test_settings(self):
        self.call("set_setting", schema="org.gnome.desktop.interface", key="color-scheme", value="'dark'")
        self.call("undo")
        self.assertEqual(self.settings["color-scheme"], "'old'")
        r = self.call("set_setting", schema="org.gnome.desktop.screensaver", key="lock-enabled", value="false")
        self.assertTrue(r.startswith("refused"))

    def test_system_actions_need_yes_and_valid_names(self):
        self.assertTrue(self.call("system_action", action="update_system").startswith("refused"))
        self.box.confirm = lambda q: True
        r = self.call("system_action", action="restart_service", name="--force.service")
        self.assertTrue(r.startswith("refused"))

    def test_bad_calls_do_not_crash(self):
        self.assertTrue(self.box.call("run_shell", {}).startswith("refused"))
        self.assertTrue(self.box.call("read_file", "{not json").startswith("error"))
        self.assertTrue(self.box.call("read_file", {"nope": 1}).startswith("error"))

    def test_long_files_are_not_silently_replaced(self):
        (self.home / "big.txt").write_text("x" * (m.MAX_READ + 1))
        self.assertIn("cut off", self.call("read_file", path="big.txt"))
        self.assertTrue(self.call("write_file", path="big.txt", content="y").startswith("refused"))

    def test_history_stays_small(self):
        h = [{"role": "system", "content": "s"}]
        for i in range(30):
            h += [{"role": "user", "content": f"q{i}"}, {"role": "assistant", "content": "a" * 2000}]
        h += [{"role": "user", "content": "now"}, {"role": "tool", "content": "z" * 40000}]
        m.trim(h)
        self.assertLessEqual(len(json.dumps(h)), m.MAX_HISTORY)
        self.assertEqual(h[0]["role"], "system")
        self.assertIn("now", [x["content"] for x in h])

    def test_chat_runs_tool_then_replies(self):
        replies = [
            {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "type": "function", "function": {
                "name": "write_file", "arguments": json.dumps({"path": "hi.txt", "content": "hi"})}}]},
            {"role": "assistant", "content": "Done."}]

        class Fake(BaseHTTPRequestHandler):
            def do_POST(handler):
                handler.rfile.read(int(handler.headers["Content-Length"]))
                body = json.dumps({"choices": [{"message": replies.pop(0)}]}).encode()
                handler.send_response(200)
                handler.end_headers()
                handler.wfile.write(body)

            def log_message(handler, *a):
                pass

        server = HTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            reply = m.chat([], self.box, base=f"http://127.0.0.1:{server.server_port}")
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(reply, "Done.")
        self.assertEqual((self.home / "hi.txt").read_text(), "hi")


class Nightwatch(unittest.TestCase):
    def test_fix_library(self):
        loader = SourceFileLoader("nw", str(ROOT / "usr/bin/nightwatch"))
        nw = importlib.util.module_from_spec(importlib.util.spec_from_loader("nw", loader))
        loader.exec_module(nw)
        self.assertEqual(nw.fixes("", [], [], False), [])
        titles = [t for t, _ in nw.fixes("my wifi died", ["a.service"], [], True)]
        self.assertEqual(len(titles), 4)


class AppInstaller(unittest.TestCase):
    def run_installer(self, broken):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "flatpak").write_text(
                '#!/bin/sh\n[ "$1" = info ] && exit 1\nfor a; do last=$a; done\n'
                f'echo "$last" >> "{d}/log"\n[ "$last" = "{broken}" ] && exit 1\nexit 0\n')
            (d / "flatpak").chmod(0o755)
            (d / "list").write_text("a.b.One\na.b.Two\na.b.Three\n")
            env = dict(os.environ, PATH=f"{d}:{os.environ['PATH']}",
                       VELA_APPS_LIST=str(d / "list"), VELA_STATE_DIR=str(d / "state"))
            r = subprocess.run(["bash", str(ROOT / "usr/bin/vela-apps"), "install"], env=env, capture_output=True)
            return r.returncode, (d / "log").read_text().split(), (d / "state/apps-done").exists()

    def test_one_failure_does_not_stop_the_rest(self):
        self.assertEqual(self.run_installer("a.b.Two"), (1, ["a.b.One", "a.b.Two", "a.b.Three"], False))

    def test_success_is_recorded(self):
        self.assertEqual(self.run_installer("none")[::2], (0, True))


if __name__ == "__main__":
    unittest.main()
