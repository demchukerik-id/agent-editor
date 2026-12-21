"""Unit tests for agent-voice. Run: python3 tests/test_agent_voice.py  (touches only a temp folder)."""
import importlib.machinery, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, time, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="agent-voice-test-")
os.environ.update(AGENT_VOICE_STATE=os.path.join(TMP, "state"), AGENT_VOICE_CFG=os.path.join(TMP, "voices.json"),
                  AGENT_VOICE_PINS=os.path.join(TMP, "pins"), AGENT_VOICE_KEYFILE=os.path.join(TMP, "key.env"))
loader = importlib.machinery.SourceFileLoader("av", os.path.join(ROOT, "bin", "agent-voice"))
spec = importlib.util.spec_from_loader("av", loader)
av = importlib.util.module_from_spec(spec)
loader.exec_module(av)


def pin(sid, name, pane):
    os.makedirs(av.PINS, exist_ok=True)
    json.dump({"name": name, "pane": pane}, open(os.path.join(av.PINS, sid + ".json"), "w"))


def run_hook(kind, payload, pane=""):
    out = io.StringIO()
    with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(payload))), mock.patch.object(sys, "stdout", out), \
            mock.patch.dict(os.environ, {"TMUX_PANE": pane}), mock.patch.object(av, "start_worker"):
        av.hook(kind)
    return out.getvalue()


class T(unittest.TestCase):
    def setUp(self):
        for p in (av.CFG, av.LOG, os.path.join(av.STATE, "mute")):
            if os.path.exists(p):
                os.remove(p)
        av.clear_queue("test")
        open(av.KEYFILE, "w").write("ELEVENLABS_API_KEY=test\n")

    def test_voice_line_wins(self):
        self.assertEqual(av.spoken_text("Long reply.\n\nMore.\nVOICE: Done, all tests pass."), "Done, all tests pass.")

    def test_fallback_last_paragraph_three_sentences(self):
        t = av.spoken_text("Intro.\n\nOne. Two. Three. Four.")
        self.assertEqual(t, "One. Two. Three.")

    def test_clean_strips_paths_urls_keys_code(self):
        t = av.clean("Saved /home/demch/x/y.py and C:\\Users\\demch\\a.txt, see https://x.io/a `rm -rf` sk-abcdefghijklmnop1234 ok")
        for bad in ("/home", "C:\\", "https", "rm -rf", "sk-"):
            self.assertNotIn(bad, t)
        self.assertTrue(t.endswith("ok"))

    def test_voice_dash_is_silent(self):
        self.assertEqual(av.spoken_text("Relayed it to Snapper.\nVOICE: -"), "")
        pin("s1", "Gordon", "%1")
        run_hook("stop", {"session_id": "s1", "last_assistant_message": "Done.\nVOICE: -"})
        self.assertEqual(av.jobs(), [])

    def test_list_fallback_reads_cleanly(self):
        t = av.spoken_text("Both done.\n\n- Pin: set to Kit.\n- Notes: created the file")
        self.assertEqual(t, "Pin: set to Kit. Notes: created the file")

    def test_reference_codes_and_ids_removed(self):
        t = av.clean("F7 is fixed (O2), pane %24 and order #103347 checked, S1-S7 recorded.")
        for bad in ("F7", "O2", "%24", "103347", "S1", "S7", "()"):
            self.assertNotIn(bad, t)
        self.assertIn("is fixed", t)

    def test_style_preset_added_to_rule(self):
        pin("s1", "Gordon", "%1")
        cfg = av.load_cfg(); cfg["styles"]["Gordon"] = "jarvis"; av.save_cfg(cfg)
        self.assertIn("British AI butler", run_hook("prompt", {"session_id": "s1"}))

    def test_lead_silence_joins_cleanly(self):
        clip = os.path.join(TMP, "clip.mp3")
        open(clip, "wb").write(b"ID3\x04\x00\x00\x00\x00\x00\x02ab" + b"\xff\xfbAUDIO")    # 2-byte ID3 tag
        av.with_lead(clip, b"SIL")
        self.assertEqual(open(clip, "rb").read(), b"SIL\xff\xfbAUDIO")

    def test_repeat_phrases(self):
        for yes in ("repeat", "can you repeat it", "could you say that again please", "repeat that please", "again",
                    "say it again", "come again", "sorry can you repeat"):
            self.assertTrue(av.is_repeat(yes), yes)
        for no in ("repeat the build with the new flags", "say hello to doc hudson", "can you fix it",
                   "what did you change", "run it again with the fix"):
            self.assertFalse(av.is_repeat(no), no)

    def test_bare_repeat_prompt_replays_and_blocks(self):
        pin("s1", "Gordon", "%1")
        os.makedirs(av.LAST, exist_ok=True)
        open(os.path.join(av.LAST, "Gordon.mp3"), "wb").write(b"x")
        out = run_hook("prompt", {"session_id": "s1", "prompt": "Repeat that."})
        self.assertEqual(json.loads(out)["decision"], "block")
        self.assertTrue(av.jobs()[0][1].get("repeat"))
        av.clear_queue("test")
        self.assertIn("VOICE:", run_hook("prompt", {"session_id": "s1", "prompt": "repeat the build please now"}))

    def test_say_as(self):
        self.assertIn("M M H", av.clean("MMH orders"))

    def test_volume_set_list_and_default(self):
        import io, contextlib
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            av.main(["volume", "Doc", "Hudson", "40"])
            av.main(["volume"])
            av.main(["volume", "Doc", "Hudson", "100"])   # 100 is the default, so it is dropped
        self.assertEqual(out.getvalue().splitlines(), ["Doc Hudson: volume 40", '{"Doc Hudson": 0.4}', "Doc Hudson: volume 100"])
        self.assertEqual(av.load_cfg()["volume"], {})
        with self.assertRaises(SystemExit):
            av.main(["volume", "Kit", "150"])

    def test_new_agent_gets_unused_pool_voice(self):
        cfg = av.load_cfg()
        v = av.voice_for("Kit", cfg, live={})
        self.assertNotIn(v, [cfg["agents"][a] for a in ("Gordon", "Doc Hudson")])
        self.assertNotEqual(v, av.voice_for("Mira", av.load_cfg(), live={}))
        self.assertEqual(av.voice_for("Kit", av.load_cfg(), live={}), v)          # kept under its name

    def test_unnamed_session_silent(self):
        run_hook("stop", {"session_id": "nobody", "last_assistant_message": "VOICE: hi"})
        self.assertEqual(av.jobs(), [])

    def test_bare_pin_speaks_under_tab_name_and_keeps_voice_when_named(self):
        os.makedirs(av.PINS, exist_ok=True)
        json.dump({"name": "", "tmux": "claude-pane-379", "pane": "%379"}, open(os.path.join(av.PINS, "b1.json"), "w"))
        with mock.patch.object(av, "tmux_session", lambda p: ""):          # no live tmux: the saved name is used
            run_hook("stop", {"session_id": "b1", "last_assistant_message": "VOICE: hello"})
        (fn, job), = av.jobs()
        self.assertEqual(job["agent"], "claude-pane-379")
        av.clear_queue("test")
        with mock.patch.object(av, "tmux_session", lambda p: "Renamed tab"):   # tab renamed: live name, same voice
            run_hook("stop", {"session_id": "b1", "last_assistant_message": "VOICE: renamed"})
        (fn, job2), = av.jobs()
        self.assertEqual((job2["agent"], job2["voice"]), ("Renamed tab", job["voice"]))
        av.clear_queue("test")
        json.dump({"name": "Kit", "tmux": "claude-pane-379", "pane": "%379"}, open(os.path.join(av.PINS, "b1.json"), "w"))
        run_hook("stop", {"session_id": "b1", "last_assistant_message": "VOICE: named now"})
        (fn, job3), = av.jobs()
        self.assertEqual((job3["agent"], job3["voice"]), ("Kit", job["voice"]))
        self.assertNotIn("Renamed tab", av.load_cfg()["agents"])

    def test_pin_turned_off_still_speaks_under_tab(self):
        os.makedirs(av.PINS, exist_ok=True)
        json.dump({"off": True}, open(os.path.join(av.PINS, "o1.json"), "w"))
        with mock.patch.object(av, "tmux_session", lambda p: "claude-pane-500" if p == "%500" else ""):
            run_hook("stop", {"session_id": "o1", "last_assistant_message": "VOICE: hi"}, pane="%500")
        self.assertEqual(av.jobs()[0][1]["agent"], "claude-pane-500")

    def test_unpinned_agent_pane_gets_rule_on_first_prompt(self):
        out = run_hook("prompt", {"session_id": "brand-new", "prompt": "kickoff"}, pane="%59")
        self.assertIn("VOICE:", out)
        self.assertEqual(run_hook("prompt", {"session_id": "brand-new"}), "")      # not in a tmux pane: nothing
        self.assertEqual(av.jobs(), [])

    def test_no_key_silent(self):
        os.remove(av.KEYFILE)
        pin("s1", "Gordon", "%1")
        run_hook("stop", {"session_id": "s1", "last_assistant_message": "VOICE: hi"})
        self.assertEqual(av.jobs(), [])

    def test_stop_queues_with_agent_voice(self):
        pin("s1", "Gordon", "%1")
        run_hook("stop", {"session_id": "s1", "last_assistant_message": "x\nVOICE: Built it."})
        (fn, job), = av.jobs()
        self.assertEqual((job["agent"], job["voice"], job["text"]), ("Gordon", "onwK4e9ZLuTAKqWW03F9", "Built it."))

    def test_two_chats_one_name_share_voice_and_last_is_speaker(self):
        pin("old", "Guts", "%1"); pin("new", "Guts", "%2")
        run_hook("prompt", {"session_id": "old", "prompt": "hi"})
        run_hook("prompt", {"session_id": "new", "prompt": "hi"})
        cfg = av.load_cfg()
        self.assertEqual((cfg["sessions"]["old"], cfg["sessions"]["new"], cfg["speaker"]["Guts"]), ("Guts", "Guts", "new"))
        self.assertEqual(len([k for k in cfg["agents"] if k == "Guts"]), 1)

    def test_exec_run_in_named_pane_silent(self):
        pin("s2", "Doc Hudson", "%20")             # a codex exec / claude -p started inside Hudson's pane
        run_hook("stop", {"session_id": "exec-xyz", "last_assistant_message": "VOICE: ok"}, pane="%20")
        self.assertEqual(av.jobs(), [])

    def test_subagent_payload_silent(self):
        pin("s1", "Gordon", "%1")
        run_hook("stop", {"session_id": "s1", "agent_id": "a1", "last_assistant_message": "VOICE: x"})
        self.assertEqual(run_hook("prompt", {"session_id": "s1", "agent_id": "a1"}), "")
        self.assertEqual(av.jobs(), [])

    def test_codex_task_complete_fallback(self):
        p = os.path.join(TMP, "rollout2.jsonl")
        with open(p, "w") as f:
            f.write(json.dumps({"type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": "VOICE: done"}}) + "\n")
        self.assertEqual(av.spoken_text(av.last_reply({"transcript_path": p})), "done")

    def test_prompt_drops_stale_clip_and_injects_rule(self):
        pin("s1", "Gordon", "%1")
        run_hook("stop", {"session_id": "s1", "last_assistant_message": "VOICE: old"})
        out = run_hook("prompt", {"session_id": "s1", "prompt": "next"})
        self.assertEqual(av.jobs(), [])
        self.assertIn("VOICE:", out)

    def test_user_prompt_ends_pause_but_agent_message_does_not(self):
        """2026-11-25: a click on the voice bars paused every voice for 7 hours; the user's next prompt ends it.
        The pause file's place comes from the worker's cached Windows folder, with no process started."""
        os.makedirs(av.STATE, exist_ok=True)
        open(os.path.join(av.STATE, "windir"), "w").write("C:\\Users\\x\\AppData\\Local\\Temp\\agent-voice\n")
        removed, real = [], os.remove
        def fake_remove(path):
            if path.endswith("paused"):
                removed.append(path)
            else:
                real(path)
        pin("s1", "Gordon", "%1")
        with mock.patch.object(av.os, "remove", fake_remove), mock.patch.object(av.subprocess, "run", side_effect=AssertionError("no process")):
            run_hook("prompt", {"session_id": "s1", "prompt": "[tmux-bridge from:Kerr pane:%345 at:1:2] done"})
            run_hook("prompt", {"session_id": "s1", "prompt": "[remote-bridge from:mmh pane:%3] hi"})
            self.assertEqual(removed, [])
            run_hook("prompt", {"session_id": "s1", "prompt": "how is it going"})
        self.assertEqual(removed, ["/mnt/c/Users/x/AppData/Local/Temp/agent-voice/paused"])
        self.assertEqual([e["why"] for e in av.read_log() if e["ev"] == "unpaused"], ["prompt"])
        os.remove(os.path.join(av.STATE, "windir"))

    def test_off_agent_silent_and_no_rule(self):
        pin("s1", "Gordon", "%1")
        cfg = av.load_cfg(); cfg["off"] = ["Gordon"]; av.save_cfg(cfg)
        self.assertEqual(run_hook("prompt", {"session_id": "s1"}), "")
        run_hook("stop", {"session_id": "s1", "last_assistant_message": "VOICE: hi"})
        self.assertEqual(av.jobs(), [])

    def test_mute_blocks(self):
        pin("s1", "Gordon", "%1")
        open(os.path.join(av.STATE, "mute"), "w").write(str(time.time() + 60))
        run_hook("stop", {"session_id": "s1", "last_assistant_message": "VOICE: hi"})
        self.assertEqual(av.jobs(), [])

    def test_mute_expires(self):
        open(os.path.join(av.STATE, "mute"), "w").write(str(time.time() - 1))
        self.assertEqual(av.muted(), 0)

    def test_notify_priority_and_dedupe(self):
        pin("s1", "Doc Hudson", "%20")
        run_hook("notify", {"session_id": "s1", "notification_type": "permission_prompt"})
        run_hook("notify", {"session_id": "s1", "notification_type": "permission_prompt"})
        js = av.jobs()
        self.assertEqual(len(js), 1)
        self.assertTrue(js[0][0].startswith("8-"))                       # sorts before normal clips (9-)
        self.assertEqual(js[0][1]["text"], "Doc Hudson needs you.")

    def test_idle_notification_silent(self):
        pin("s1", "Doc Hudson", "%20")
        run_hook("notify", {"session_id": "s1", "notification_type": "idle_prompt"})
        self.assertEqual(av.jobs(), [])

    def test_reply_after_a_blocked_stop_is_spoken(self):
        pin("s1", "Gordon", "%1")              # proof-gate sent the turn back; the finished reply has stop_hook_active
        run_hook("stop", {"session_id": "s1", "stop_hook_active": True, "last_assistant_message": "VOICE: x"})
        self.assertEqual(len(av.jobs()), 1)

    def test_gate_blocked_reply_not_played(self):
        log = os.path.join(TMP, "gate.log")
        with mock.patch.object(av, "GATE_LOG", log):
            t = time.time() - 1
            open(log, "w").write(json.dumps({"at": int(t), "sid": "s1", "block": True, "mode": "block"}) + "\n"
                                 + json.dumps({"at": int(t), "sid": "s2", "block": True, "mode": "log"}) + "\n"
                                 + json.dumps({"at": int(t) - 30, "sid": "s3", "block": True, "mode": "block"}) + "\n")
            self.assertTrue(av.gate_blocked({"t": t, "session": "s1"}))
            self.assertFalse(av.gate_blocked({"t": t, "session": "s2"}))          # log-only mode never blocks
            self.assertFalse(av.gate_blocked({"t": t, "session": "s3"}))          # a block 30 s earlier, a new reply

    def test_name_prefix_with_four_agents(self):
        with mock.patch.object(av, "start_worker"):
            for a in ("A", "B", "C"):
                av.enqueue(a, "hi", "v")
            av.enqueue("D", "hello", "v")
        self.assertEqual([j for f, j in av.jobs() if j["agent"] == "D"][0]["text"], "D here. hello")

    def test_codex_rollout_fallback(self):
        p = os.path.join(TMP, "rollout.jsonl")
        with open(p, "w") as f:
            f.write(json.dumps({"type": "response_item", "payload": {"type": "message", "role": "assistant",
                                "content": [{"type": "output_text", "text": "Done.\nVOICE: Codex says hi."}]}}) + "\n")
        self.assertEqual(av.spoken_text(av.last_reply({"transcript_path": p})), "Codex says hi.")

    def test_log_trim(self):
        for i in range(2 * av.LOG_KEEP + 50):
            av.log("x", pad="y" * 300)
        self.assertLessEqual(len(open(av.LOG).readlines()), 2 * av.LOG_KEEP + 50)
        self.assertLess(os.path.getsize(av.LOG), 500_000)

    def test_worker_starts_without_user_systemd(self):
        """After a PC restart there may be no user bus; systemd-run then fails and no worker ever started."""
        rt = os.path.join(TMP, "run")
        os.makedirs(rt, exist_ok=True)
        for has_bus in (False, True):
            if has_bus:
                open(os.path.join(rt, "bus"), "w").close()
            with mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": rt}), \
                    mock.patch.object(av.shutil, "which", lambda c: "/usr/bin/" + c), \
                    mock.patch.object(av.subprocess, "Popen") as popen:
                av.start_worker()
            self.assertEqual(popen.call_args[0][0][0] == "systemd-run", has_bus)
            self.assertEqual(popen.call_args[0][0][-1], "worker")

    def test_pane_resolves_through_its_live_chat_and_same_names_keep_their_panes(self):
        """After a restart pane ids are reused: a closed chat's pin naming %9 must not claim the chat now in %9,
        and three live chats named Guts must each keep their pane (status showed one Guts on the wrong pane)."""
        pin("old-closed", "Codex", "%9")                     # closed before the restart, its pane id now reused
        pin("guts-1", "Guts", "%2")
        pin("guts-2", "Guts", "%5")
        pin("guts-3", "Guts", "%9")
        chats = {"%2": "guts-1", "%5": "guts-2", "%9": "guts-3"}
        with mock.patch.object(av, "pane_chats", lambda: chats):
            self.assertEqual(av.pin_for("", "%9")["name"], "Guts")
            live = av.live_agents()
        self.assertEqual(live, {"Guts": ["%2", "%5", "%9"]})
        for sid in ("old-closed", "guts-1", "guts-2", "guts-3"):
            os.remove(os.path.join(av.PINS, sid + ".json"))

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_quiet_clip_is_brought_to_video_loudness(self):
        """ElevenLabs clips came 5-11 dB under a video, so a voice at 40% was lost under a stream."""
        import subprocess
        clip = os.path.join(TMP, "quiet.mp3")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-t", "3", "-i", "sine=f=440", "-af", "volume=-9dB",
                        "-c:a", "libmp3lame", clip], check=True)
        av.normalize(clip)
        out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", clip, "-af", "ebur128", "-f", "null", "-"],
                             capture_output=True, text=True).stderr
        lufs = float(av.re.findall(r"I:\s+(-?[\d.]+) LUFS", out)[-1])
        self.assertAlmostEqual(lufs, av.TARGET_LUFS, delta=1.5)

    def test_volume_scale_keeps_40_percent_audible(self):
        self.assertEqual(av.play_level(1.0, 1.0), 1.0)
        self.assertEqual(av.play_level(0.0, 1.0), 0.0)
        self.assertGreaterEqual(av.play_level(0.4, 1.0), 0.6)               # about -4 dB, was 0.4 (-8 dB)

    def test_volume_change_is_logged_and_shown_in_status(self):
        cfg = av.load_cfg(); cfg["agents"]["Guts"] = "v"; av.save_cfg(cfg)
        out = io.StringIO()
        with mock.patch.object(sys, "stdout", out), mock.patch.object(av, "live_agents", lambda: {}):
            av.main(["volume", "Guts", "40"])
            av.main(["status"])
        ev = [e for e in av.read_log() if e["ev"] == "volume"][-1]
        self.assertEqual((ev["agent"], ev["level"], ev["was"]), ("Guts", 40, 100))
        self.assertIn("volume 40%", out.getvalue())
        with mock.patch.object(sys, "stdout", io.StringIO()):
            av.main(["volume", "Guts", "100"])

    def test_install_links_real_folder_when_run_through_the_link(self):
        """install.sh run as ~/agent-editor/tools/claude-code/agent-voice/install.sh made ~/agent-editor/tools/claude-code/agent-voice point at itself (plugin failed to load)."""
        import subprocess
        line = next(l for l in open(os.path.join(ROOT, "install.sh")) if l.startswith("here="))
        link = os.path.join(TMP, "agent-voice-link")
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(ROOT, link)
        script = line + f'ln -sfn "$here" "{link}"\n'
        subprocess.run(["bash", "-c", script, os.path.join(link, "install.sh")], check=True)
        self.assertEqual(os.path.realpath(link), os.path.realpath(ROOT))


@unittest.skipUnless(shutil.which("powershell.exe") and shutil.which("ffmpeg"), "needs Windows PowerShell (WSL)")
class WindowsPlayer(unittest.TestCase):
    """The real Windows player, silent (volume 0), with a browser that never stops playing."""

    def test_playing_media_is_paused_for_the_voices_and_played_again_after(self):
        """2026-11-28: a playing video pauses when a clip starts (it used to hold the voice up to 20 s, then the voice
        talked over it) and plays again once the voices are done; back-to-back clips keep it paused."""
        import subprocess
        win = subprocess.run(["cmd.exe", "/c", "echo %TEMP%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
        win += "\\agent-voice-test"
        lin = subprocess.run(["wslpath", "-u", win], capture_output=True, text=True).stdout.strip()
        os.makedirs(lin, exist_ok=True)
        open(os.path.join(lin, "player.ps1"), "wb").write(open(os.path.join(ROOT, "win", "player.ps1"), "rb").read())
        open(os.path.join(lin, "clip.mp3"), "wb").write(av.lead_silence())
        env = dict(os.environ, AGENT_VOICE_FAKE_MEDIA="1", WSLENV="AGENT_VOICE_FAKE_MEDIA")
        clip = f"play {win}\\clip.mp3\t\t\t0.00\n"
        out = [l.strip() for l in subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", win + "\\player.ps1", win],
            input=clip + clip + "idle\nquit\n", capture_output=True, text=True, env=env, cwd="/mnt/c", timeout=120).stdout.split("\n")]  # a piped player can't read the test clip's length: 30 s each
        self.assertEqual(out.count("media-paused 1"), 1, out)           # paused once for both clips
        self.assertLess(out.index("media-paused 1"), next(i for i, l in enumerate(out) if l.startswith("started")), out)
        self.assertEqual(out.count("ended"), 2, out)
        self.assertEqual(out[-2:], ["media-resumed 1", ""], out)       # played again on idle, after the last clip
        self.assertFalse([l for l in out if l.startswith("held ")], out)  # the voice no longer waits for the video

    def test_worker_logs_the_media_lines(self):
        p = av.Player.__new__(av.Player)
        p.p = mock.Mock(); p.p.stdin = mock.Mock(); p.p.stdout = mock.Mock()
        p.buf = b"media-paused 2\nstarted 0.10\nended\n"
        with mock.patch.object(av, "log") as log:
            out = p.cmd("play x", agent="Lark")
        self.assertEqual(out, ["started 0.10", "ended"])
        log.assert_called_with("media-paused", agent="Lark", sessions=2)

    def test_pause_holds_until_resumed(self):
        """2026-11-19: the user's pause (a 'paused' file) holds every clip until it is removed, with no cap."""
        import subprocess, threading
        win = subprocess.run(["cmd.exe", "/c", "echo %TEMP%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
        win += "\\agent-voice-test"
        lin = subprocess.run(["wslpath", "-u", win], capture_output=True, text=True).stdout.strip()
        os.makedirs(lin, exist_ok=True)
        open(os.path.join(lin, "player.ps1"), "wb").write(open(os.path.join(ROOT, "win", "player.ps1"), "rb").read())
        open(os.path.join(lin, "clip.mp3"), "wb").write(av.lead_silence())
        flag = os.path.join(lin, "paused")
        open(flag, "w").close()
        # 2026-11-20: the clip's clock drives the voice bars: no sound while paused, playing once it runs, off at the end.
        clock = os.path.join(lin, "clock.json")
        if os.path.exists(clock):
            os.remove(clock)
        seen = []
        def look():
            seen.append(open(clock).read() if os.path.exists(clock) else "")
            os.remove(flag)
        threading.Timer(4, look).start()
        env = dict(os.environ, AGENT_VOICE_CLOCK=win + "\\clock.json", AGENT_VOICE_FAKE_MEDIA="1",   # never the user's video
                   WSLENV="AGENT_VOICE_CLOCK:AGENT_VOICE_FAKE_MEDIA")
        out = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", win + "\\player.ps1", win],
                             input=f"play {win}\\clip.mp3\t\t\t0.00\nquit\n", capture_output=True, text=True,
                             env=env, cwd="/mnt/c", timeout=60).stdout.split("\n")
        held = [float(l.split()[1]) for l in out if l.startswith("held ")]
        self.assertIn("ended", [l.strip() for l in out])
        self.assertTrue(held and held[0] >= 2, out)
        self.assertNotIn('"playing":true', seen[0])                            # held: the bars stay down
        end = json.load(open(clock))
        self.assertFalse(end["playing"])
        self.assertLess(abs(end["t0"] - time.time()), 30)                       # Windows and WSL share one clock


    def test_pause_left_on_gives_way_after_the_cap(self):
        """2026-11-25: a pause left on held every reply for 7 hours. Past the cap the clip plays and the pause is gone."""
        import subprocess
        win = subprocess.run(["cmd.exe", "/c", "echo %TEMP%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
        win += "\\agent-voice-test"
        lin = subprocess.run(["wslpath", "-u", win], capture_output=True, text=True).stdout.strip()
        os.makedirs(lin, exist_ok=True)
        open(os.path.join(lin, "player.ps1"), "wb").write(open(os.path.join(ROOT, "win", "player.ps1"), "rb").read())
        open(os.path.join(lin, "clip.mp3"), "wb").write(av.lead_silence())
        flag = os.path.join(lin, "paused")
        open(flag, "w").close()
        env = dict(os.environ, AGENT_VOICE_PAUSE_CAP="0.05", AGENT_VOICE_FAKE_MEDIA="1",      # 3 s; never the user's video
                   WSLENV="AGENT_VOICE_PAUSE_CAP:AGENT_VOICE_FAKE_MEDIA")
        out = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", win + "\\player.ps1", win],
                             input=f"play {win}\\clip.mp3\t\t\t0.00\nquit\n", capture_output=True, text=True,
                             env=env, cwd="/mnt/c", timeout=60).stdout.split("\n")
        out = [l.strip() for l in out]
        self.assertIn("holding paused", out)
        self.assertIn("ended", out)
        held = [float(l.split()[1]) for l in out if l.startswith("held ")]
        self.assertTrue(held and held[0] < 10, out)          # PowerShell's start-up uses part of the 3 s
        self.assertTrue(all(re.fullmatch(r"started \d+\.\d\d", l) for l in out if l.startswith("started")), out)
        self.assertFalse(os.path.exists(flag))


class PlayerSilence(unittest.TestCase):
    """2026-11-22: the Windows player vanished while the WSL relay kept its pipe open; the worker waited 3 days."""

    def test_silent_player_is_given_up_and_alive_lines_are_skipped(self):
        p = av.Player.__new__(av.Player)
        p.p = subprocess.Popen(["sh", "-c", "read l; echo alive; echo 'started 0.1'; sleep 30"],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
        p.buf = b""
        t = time.time()
        with mock.patch.object(av, "PLAYER_SILENT", 1):
            out = p.cmd("play x")
        self.assertEqual(out, ["started 0.1", "error player-silent"])
        self.assertLess(time.time() - t, 5)
        self.assertIsNotNone(p.p.wait(timeout=5))                              # killed, not left running


class WindowsPath(unittest.TestCase):
    def test_windows_programs_found_without_windows_path(self):
        """2026-11-25: a worker started with no /mnt/c folders on PATH crashed on 'powershell.exe' not found."""
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin:/bin"}):
            ps = av.win_exe("powershell.exe", "WindowsPowerShell/v1.0")
        self.assertTrue(os.path.isfile(ps) and ps.startswith("/mnt/c/"), ps)


class PlayerHolding(unittest.TestCase):
    def test_holding_line_is_logged_with_its_reason(self):
        if os.path.exists(av.LOG):
            os.remove(av.LOG)
        p = av.Player.__new__(av.Player)
        p.p = subprocess.Popen(["sh", "-c", "read l; echo 'holding paused'; echo 'started 0.1'; echo ended"],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
        p.buf = b""
        self.assertEqual(p.cmd("play x", "Gordon"), ["started 0.1", "ended"])
        self.assertEqual([(e["agent"], e["why"]) for e in av.read_log() if e["ev"] == "holding"], [("Gordon", "paused")])


class FakePlayer:
    played = []

    def __init__(self, lin, win):
        pass

    def cmd(self, line, agent="", follow=None):
        FakePlayer.played.append(line.split(" ", 1)[0] + " " + os.path.basename(line.split("\t")[0].replace("\\", "/")))
        return ["started 0.01", "ended"]

    def close(self):
        pass


class Worker(unittest.TestCase):
    """The worker loop with a fake Windows player and a fake ElevenLabs (no sound, no credit)."""

    def setUp(self):
        av.clear_queue("test")
        for p in (av.LOG, os.path.join(av.STATE, "mute")):
            if os.path.exists(p):
                os.remove(p)
        open(av.KEYFILE, "w").write("ELEVENLABS_API_KEY=test\n")
        self.win = os.path.join(TMP, "win")
        os.makedirs(self.win, exist_ok=True)
        FakePlayer.played = []

    def run_worker(self, synth):
        with mock.patch.object(av, "Player", FakePlayer), mock.patch.object(av, "synth", synth), \
                mock.patch.object(av, "win_dir", lambda: (self.win, "W:")), mock.patch.object(av, "IDLE_EXIT", 0.3), \
                mock.patch.object(av, "start_worker"):
            av.worker()

    def ok_synth(self, text, voice, key, cfg, path, before="", after=""):
        open(path, "wb").write(b"mp3")

    def test_failed_two_part_clip_falls_back_and_continues(self):
        def fail(*a, **k):
            time.sleep(0.1)                     # the play loop is already waiting when the failure lands (the crash case)
            raise OSError("HTTP Error 401")
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Gordon", "First sentence is here and it is quite long indeed. Second sentence follows it closely, as planned.", "v")
            av.enqueue("Doc Hudson", "Next agent.", "v")
        self.run_worker(fail)
        played = [e for e in av.read_log() if e["ev"] == "played"]
        self.assertEqual([e["agent"] for e in played], ["Gordon", "Doc Hudson"])   # no crash, queue not stranded
        self.assertEqual(played[0]["kind"], "say")
        self.assertEqual(os.listdir(self.win), [])                                # clips cleaned up

    def test_dead_player_is_replaced_for_the_next_clip(self):
        made = []
        class Dying(FakePlayer):
            def __init__(self, lin, win):
                made.append(self)
            def cmd(self, line, agent="", follow=None):
                return ["error player-silent"] if len(made) == 1 else ["started 0.01", "ended"]
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Gordon", "Short line.", "v")
            av.enqueue("Doc Hudson", "Next agent.", "v")
        with mock.patch.object(av, "Player", Dying), mock.patch.object(av, "synth", self.ok_synth), \
                mock.patch.object(av, "win_dir", lambda: (self.win, "W:")), mock.patch.object(av, "IDLE_EXIT", 0.3), \
                mock.patch.object(av, "start_worker"):
            av.worker()
        played = [e for e in av.read_log() if e["ev"] == "played"]
        self.assertEqual([(e["agent"], e["result"]) for e in played],
                         [("Gordon", "error player-silent"), ("Doc Hudson", "ended")])
        self.assertEqual(len(made), 2)

    def test_two_part_clip_plays_both_parts_in_order(self):
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Gordon", "First sentence is here and it is quite long indeed. Second sentence follows it closely, as planned.", "v")
        self.run_worker(self.ok_synth)
        self.assertEqual([p.split("-")[-1] for p in FakePlayer.played], ["0.mp3", "1.mp3"])
        self.assertEqual(os.listdir(self.win), [])

    def test_job_cleared_while_being_made_is_not_played(self):
        def slow(text, voice, key, cfg, path, before="", after=""):
            av.clear_queue("new-prompt")                                          # Erik's next prompt arrives
            open(path, "wb").write(b"mp3")
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Gordon", "Short line.", "v")
        self.run_worker(slow)
        self.assertEqual(FakePlayer.played, [])
        self.assertEqual(os.listdir(self.win), [])

    def test_reveal_tab_sent_once_with_first_part(self):
        cfg = av.load_cfg(); cfg["reveal_tabs"] = True; av.save_cfg(cfg)
        lines = []

        def cmd(self, line, agent="", follow=None):
            lines.append(line)
            return ["started 0.01", "ended"]
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Gordon", "First sentence is here and it is quite long indeed. Second sentence follows it closely, as planned.", "v", session="s1")
        with mock.patch.object(FakePlayer, "cmd", cmd), mock.patch.object(av, "tab_of", lambda s: "Gordon" if s == "s1" else ""):
            self.run_worker(self.ok_synth)
        cfg["reveal_tabs"] = False; av.save_cfg(cfg)
        self.assertEqual([l.split("\t")[1] for l in lines], ["Gordon", ""])

    def test_repeat_replays_last_clip_without_new_speech(self):
        made = []
        def count(text, voice, key, cfg, path, before="", after=""):
            made.append(text)
            open(path, "wb").write(b"\xff\xfbAUDIO")
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Gordon", "Short line.", "v")
        self.run_worker(count)
        self.assertTrue(av.last_clip("Gordon")[1].endswith("Gordon.mp3"))
        with mock.patch.object(av, "start_worker"):
            self.assertTrue(av.enqueue_repeat("Gordon"))
        self.run_worker(count)
        self.assertEqual(made, ["Short line."])                                 # the repeat made no new speech
        self.assertEqual(len(FakePlayer.played), 2)
        self.assertEqual(os.listdir(self.win), [])

    def test_word_starts_reach_the_player(self):
        lines = []

        def cmd(self, line, agent="", follow=None):
            lines.append(line)
            return ["started 0.01", "ended"]

        def synth(text, voice, key, cfg, path, before="", after=""):
            open(path, "wb").write(b"\xff\xfbAUDIO")
            return [0.0, 1.5]
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Gordon", "Short line. Another.", "v")
        with mock.patch.object(FakePlayer, "cmd", cmd), mock.patch.object(av, "lead_silence", lambda: b"SIL"):
            self.run_worker(synth)
        self.assertEqual(lines[0].split("\t")[2], "0.20,1.70")                # shifted by the 200 ms lead-in

    def test_speaking_file_while_playing_and_gone_after(self):
        seen = []
        prof = os.path.join(TMP, "Users", "x")
        win = os.path.join(prof, "AppData", "Local", "Temp", "agent-voice")
        os.makedirs(win, exist_ok=True)
        os.makedirs(os.path.join(prof, ".claude", "agent-files"), exist_ok=True)
        f = os.path.join(prof, ".claude", "agent-files", "agent-voice-speaking.json")

        def cmd(self, line, agent="", follow=None):
            seen.append(json.load(open(f)))
            seen.append(json.load(open(av.SPEAKING)))
            return ["started 0.01", "ended"]
        told = []
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Gordon", "Short line.", "v", session="s9")
        with mock.patch.object(FakePlayer, "cmd", cmd), mock.patch.object(av, "win_dir", lambda: (win, "W:")), \
                mock.patch.object(av, "Player", FakePlayer), mock.patch.object(av, "synth", self.ok_synth), \
                mock.patch.object(av, "IDLE_EXIT", 0.3), mock.patch.object(av, "start_worker"), \
                mock.patch.object(av, "signal_strips", lambda sid=None: told.append(sid)):
            av.worker()
        self.assertEqual((seen[0]["agent"], seen[0]["session"]), ("Gordon", "s9"))
        self.assertEqual(seen[1]["session"], "s9")                             # the header strip's copy (WSL side)
        self.assertFalse(os.path.exists(f))
        self.assertFalse(os.path.exists(av.SPEAKING))
        self.assertIn("s9", told)                                              # its strip was told at start and end
        self.assertGreaterEqual(told.count("s9"), 2)

    def test_signal_strips_reaches_only_that_chats_strip(self):
        """A stand-in strip process for chat s9 gets SIGUSR2; one for another chat does not."""
        import signal as sig
        # A Codex strip runs on its placeholder file, a link to the thread's own pin: the link is followed.
        link = os.path.join(TMP, "pending-7.json")
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(os.path.join(TMP, "s7.json"), link)
        script = "import signal,sys,time; signal.signal(signal.SIGURG, lambda *a: (print('got', flush=True), sys.exit(0))); print('ready', flush=True); time.sleep(5); print('none', flush=True)"
        procs = [subprocess.Popen([sys.executable, "-c", script, "strip.py", f], stdout=subprocess.PIPE, text=True)
                 for f in ("/x/s9.json", "/x/s8.json", link)]
        for p in procs:
            p.stdout.readline()
        av.signal_strips("s9")
        av.signal_strips("s7")
        self.assertEqual(procs[0].stdout.readline().strip(), "got")
        self.assertEqual(procs[2].stdout.readline().strip(), "got")
        procs[1].send_signal(sig.SIGTERM)
        self.assertNotEqual(procs[1].wait(timeout=5), 0)                       # still waiting: it was not signalled

    def test_header_animation_follows_holds(self):
        """The strip's file is gone while the player holds and back, with a fresh clock, when the sound resumes."""
        seen = []
        def cmd(self, line, agent="", follow=None):
            for r in ("holding paused", "resumed 1.00->0.80"):
                follow(r)
                seen.append(json.load(open(av.SPEAKING)) if os.path.exists(av.SPEAKING) else None)
            return ["started 0.01", "ended"]
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Gordon", "Short line.", "v", session="s9")
        with mock.patch.object(FakePlayer, "cmd", cmd), mock.patch.object(av, "signal_strips"):
            self.run_worker(self.ok_synth)
        self.assertIsNone(seen[0])
        self.assertEqual(seen[1]["session"], "s9")
        self.assertLess(abs(seen[1]["t"] - (time.time() - 0.8)), 5)

    def test_long_hold_with_thousands_comma_does_not_crash(self):
        """A clip held over 1000 s (video playing) came back as "held 1,064.0" and killed the worker; on 2026-11-25
        "started 2,432.89" after a long pause killed it again."""
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Gordon", "Short line.", "v")
        with mock.patch.object(FakePlayer, "cmd", lambda self, line, agent="", follow=None: ["started 2,432.89", "held 1,064.0", "ended"]):
            self.run_worker(self.ok_synth)
        played = [e for e in av.read_log() if e["ev"] == "played"]
        self.assertEqual([(e["agent"], e["held"], e["start"]) for e in played], [("Gordon", 1064.0, 2432.89)])

    def test_superseded_clip_is_not_made(self):
        made = []
        def count(text, voice, key, cfg, path, before="", after=""):
            made.append(text)
            open(path, "wb").write(b"mp3")
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Gordon", "Old line.", "v")
            av.enqueue("Gordon", "New line.", "v")
        self.run_worker(count)
        self.assertEqual(made, ["New line."])                                      # no credit spent on the stale one


class NoRepeat(unittest.TestCase):
    """Erik, 2026-12-19: a line another agent already said is not spoken again (Kestrel re-spoke Yew's status)."""
    def setUp(self):
        shutil.rmtree(av.STATE, ignore_errors=True)

    def queued(self):
        return sorted(os.listdir(av.QUEUE)) if os.path.isdir(av.QUEUE) else []

    def test_other_agents_line_is_skipped_distinct_line_spoken(self):
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Yew", "The speed test starts by itself after 30 seconds without input and takes about fifteen minutes.", "v1")
            av.enqueue("Kestrel", "The speed test starts by itself 30 seconds after you step away and takes about fifteen minutes.", "v2")
            self.assertEqual(len(self.queued()), 1)
            self.assertTrue(any(e.get("ev") == "repeat-skipped" and e.get("like") == "Yew" for e in av.read_log(20)))
            av.enqueue("Kestrel", "The browser window opacity fix is installed and checked on a fresh screenshot.", "v2")
            self.assertEqual(len(self.queued()), 2)

    def test_needs_you_and_own_lines_not_skipped(self):
        with mock.patch.object(av, "start_worker"):
            av.enqueue("Yew", "Yew needs you.", "v1", prio=1)
            av.enqueue("Kestrel", "Kestrel needs you.", "v2", prio=1)
            av.enqueue("Kestrel", "The dictation model now stays loaded for twelve hours.", "v2")
            av.enqueue("Kestrel", "The dictation model now stays loaded for twelve hours.", "v2")
            self.assertEqual(len(self.queued()), 4)


if __name__ == "__main__":
    unittest.main(verbosity=1)
