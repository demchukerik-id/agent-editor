import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
import detectors as dt  # noqa: E402

EXT = "fcoeoabgfenejglbffodgkkbkcdhcgfn"


def side(tab, frame=None):
    out = [{"id": f"P{tab}", "url": f"chrome-extension://{EXT}/sidepanel.html?tabId={tab}"}]
    if frame:
        out.append({"id": f"F{tab}", "parentId": f"P{tab}", "url": frame})
    return out


def test_prompt_needs_two_pushes_and_five_seconds():
    d = dt.Detectors()
    assert d.on_push([{"tab_id": 1, "group_title": "🔔katana"}], 0.0) == []
    assert d.on_push([{"tab_id": 1, "group_title": "🔔katana"}], 3.0) == []   # 2 pushes, 3 s
    assert d.on_push([{"tab_id": 1, "group_title": "🔔katana"}], 6.0) == [("prompt", 1, "")]
    assert d.on_push([{"tab_id": 1, "group_title": "🔔katana"}], 9.0) == []   # once


def test_prompt_answered_fast_gives_nothing_and_new_prompt_fires_again():
    d = dt.Detectors()
    d.on_push([{"tab_id": 1, "group_title": "🔔k"}], 0.0)
    d.on_push([{"tab_id": 1, "group_title": "⌛k"}], 3.0)                     # the user answered
    assert d.on_push([{"tab_id": 1, "group_title": "🔔k"}], 6.0) == []        # clock restarts
    assert d.on_push([{"tab_id": 1, "group_title": "🔔k"}], 11.0) == [("prompt", 1, "")]
    d.on_push([{"tab_id": 1, "group_title": "✅k"}], 14.0)
    d.on_push([{"tab_id": 1, "group_title": "🔔k"}], 17.0)
    assert d.on_push([{"tab_id": 1, "group_title": "🔔k"}], 22.0) == [("prompt", 1, "")]


def test_prompt_tab_missing_from_a_push_keeps_state():
    d = dt.Detectors()
    d.on_push([{"tab_id": 1, "group_title": "🔔k"}], 0.0)
    d.on_push([{"tab_id": 2, "group_title": "other"}], 3.0)  # other profile's push
    assert d.on_push([{"tab_id": 1, "group_title": "🔔k"}], 6.0) == [("prompt", 1, "")]


def test_frames_to_check_waits_and_reads_once():
    d = dt.Detectors()
    t = side(5)
    assert d.frames_to_check(t, EXT, 0.0) == []
    assert d.frames_to_check(t, EXT, 4.0) == []
    got = d.frames_to_check(t, EXT, 5.0)
    assert [x["id"] for x in got] == ["P5"]
    assert d.frames_to_check(t, EXT, 6.0) == []                      # not again soon
    assert [x["id"] for x in d.frames_to_check(t, EXT, 65.0)] == ["P5"]  # re-read after a minute


def test_framed_panel_never_checked():
    d = dt.Detectors()
    t = side(5, "https://claude.ai/cic/new?surface=cic_sidepanel")
    for now in (0.0, 10.0, 100.0):
        assert d.frames_to_check(t, EXT, now) == []


def test_signed_out_one_popup_for_all_panels_then_again_after_recovery():
    d = dt.Detectors()
    for now in (0.0, 5.0):
        got = d.frames_to_check(side(1) + side(2), EXT, now)
    assert len(got) == 2
    assert d.on_panel_text(1, "Log in\nYour session has expired\nSign in again to continue using Claude in Chrome.") \
        == [("signed_out", None, "")]
    assert d.on_panel_text(2, "Your session has expired") == []
    assert d.frames_to_check(side(1) + side(2), EXT, 200.0) == []   # signed-out tabs are not re-read
    # The user signs in: frames come back, state clears.
    d.frames_to_check(side(1, "https://claude.ai/cic/task/cse_1") + side(2, "https://claude.ai/cic/new"), EXT, 300.0)
    assert d.signed_out == set()
    for now in (400.0, 405.0):
        d.frames_to_check(side(1), EXT, now)
    assert d.on_panel_text(1, "Your session has expired") == [("signed_out", None, "")]


def test_not_signed_out_text():
    d = dt.Detectors()
    assert d.on_panel_text(1, "Loading…") == []
    assert d.on_panel_text(1, "") == []


def test_reply_login_phrases():
    m = dt.match_reply
    assert m("I can't sign in to Katana, I need you.") == [("login", "Katana")]
    assert m("Sorry. I cannot log into shopify.com right now.") == [("login", "shopify.com")]
    assert m("I can't sign in to Katana because the code expired.") == [("login", "Katana")]
    assert m("I can't log in to app.katanamrp.com.") == [("login", "app.katanamrp.com")]
    assert m("I couldn’t log in to my.site.com") == [("login", "my.site.com")]
    assert m("I can’t sign in to Google") == [("login", "Google")]
    assert m("I signed in to Katana and exported it.") == []
    assert m("I can't sign in.") == []


def test_reply_stopped_phrase():
    assert dt.match_reply("Done most of it.\nI stopped because I deleted 3 rows by mistake. Sorry.") \
        == [("stopped", "I deleted 3 rows by mistake")]
    long = "I stopped because " + "x" * 100
    (_, detail), = dt.match_reply(long)
    assert len(detail) == 60 and detail.endswith("…")
    assert dt.match_reply("I stopped the timer because it was done.") == []


def test_messages():
    assert dt.message("prompt", "katana-export") == ("katana-export is waiting for your OK.", False)
    assert dt.message("signed_out", "x") == ("Claude extension is signed out.", False)
    assert dt.message("login", "katana-export", "Katana") == ("katana-export needs you to sign in to Katana.", False)
    assert dt.message("stopped", "katana-export", "deleted 3 rows by mistake") \
        == ("katana-export stopped: deleted 3 rows by mistake.", True)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
