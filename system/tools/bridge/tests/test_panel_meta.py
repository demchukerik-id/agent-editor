import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
import panel_meta as pm  # noqa: E402

EXT = "fcoeoabgfenejglbffodgkkbkcdhcgfn"


def test_normalize_name():
    assert pm.normalize_name("Katana Export") == "katana-export"
    assert pm.normalize_name("  Shopify: orders/refunds (Oct) ") == "shopify-orders-refunds-oct"
    assert pm.normalize_name("x" * 40) == "x" * 30
    assert pm.normalize_name("a" * 29 + " b") == "a" * 29  # no trailing dash after the cut
    for bad in ("", "  ", "!!!", "⌛"):
        try:
            pm.normalize_name(bad)
            assert False, bad
        except ValueError:
            pass


def test_unique_name():
    assert pm.unique_name("a", set()) == "a"
    assert pm.unique_name("a", {"a"}) == "a-2"
    assert pm.unique_name("a", {"a", "a-2"}) == "a-3"
    long = "x" * 30
    got = pm.unique_name(long, {long})
    assert got == "x" * 28 + "-2" and len(got) == 30


def test_split_prefix():
    assert pm.split_prefix("⌛katana") == ("⌛", "katana")
    assert pm.split_prefix("🔔 katana") == ("🔔", "katana")
    assert pm.split_prefix("✅katana") == ("✅", "katana")
    assert pm.split_prefix("katana") == ("", "katana")
    assert pm.split_prefix("") == ("", "")


def test_pick_color_unused_first_in_palette_order():
    assert pm.pick_color([]) == "grey"
    assert pm.pick_color(["grey", "blue"]) == "red"


def test_pick_color_least_used_when_all_taken():
    live = list(pm.PALETTE) + ["grey", "blue", "red"]
    assert pm.pick_color(live) == "yellow"
    # Equal counts: the color we picked longest ago wins.
    assert pm.pick_color(list(pm.PALETTE), {"grey": 5.0, "blue": 1.0}) == "red"
    assert pm.pick_color(list(pm.PALETTE), {c: 9.0 for c in pm.PALETTE} | {"cyan": 1.0}) == "cyan"


def test_rename_needed():
    e = {"name": "katana"}
    assert pm.rename_needed(e, "Claude", 100.0) == "katana"
    assert pm.rename_needed(e, "⌛Claude", 100.0) == "⌛katana"
    assert pm.rename_needed(e, "⌛katana", 100.0) is None
    assert pm.rename_needed(e, "🔔katana", 100.0) is None
    e["renamed_at"] = 100.0
    assert pm.rename_needed(e, "Claude", 130.0) is None  # at most once a minute
    assert pm.rename_needed(e, "Claude", 161.0) == "katana"


def test_decide():
    e = {"opened_at": 0.0}
    d = lambda now, **kw: pm.decide(e, now, ttl=100, **({"tab_live": True, "title_prefix": "", "busy": False} | kw))  # noqa: E731
    assert d(50) == pm.KEEP
    assert d(50, tab_live=False) == pm.ORPHAN
    assert d(100) == pm.DELETE
    assert d(100, busy=True) == pm.BUSY
    assert d(100, title_prefix="⌛") == pm.BUSY
    assert d(100, title_prefix="✅") == pm.DELETE
    assert d(100, title_prefix="🔔") == pm.NOTIFY_PROMPT
    assert d(100, title_prefix="🔔", busy=True) == pm.NOTIFY_PROMPT   # waiting on a prompt is also in flight
    e["prompt_notified_at"] = 101
    assert d(200, title_prefix="🔔") == pm.HOLD_PROMPT
    e["prompt_dismissed"] = True
    assert d(200, title_prefix="🔔") == pm.DELETE
    assert d(200, title_prefix="🔔", busy=True) == pm.BUSY


def test_chat_ids():
    targets = [
        {"id": "P1", "url": f"chrome-extension://{EXT}/sidepanel.html?tabId=11"},
        {"id": "F1", "parentId": "P1", "url": "https://claude.ai/cic/task/cse_abc123?x=1"},
        {"id": "P2", "url": f"chrome-extension://{EXT}/sidepanel.html?tabId=22"},
        {"id": "F2", "parentId": "P2", "url": "https://claude.ai/cic/new?surface=cic_sidepanel"},
        {"id": "X", "parentId": "nope", "url": "https://claude.ai/cic/task/cse_zzz"},
    ]
    assert pm.chat_ids(targets, EXT) == {11: "cse_abc123"}


def test_store_roundtrip():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "sub" / "panel-meta.json"
        s = pm.MetaStore(path)
        s.put({"tab_id": 5, "name": "a", "opened_at": 1.0})
        s.update(5, chat_id="cse_1")
        s.update(6, chat_id="ignored")
        again = pm.MetaStore(path)
        assert again.get(5) == {"tab_id": 5, "name": "a", "opened_at": 1.0, "chat_id": "cse_1"}
        assert again.get("5") is again.get(5)
        assert again.names() == {"a"}
        assert again.pop(5)["name"] == "a" and pm.MetaStore(path).entries() == []
        path.write_text("{broken")
        assert pm.MetaStore(path).entries() == []


def test_same_panel():
    sp = pm.same_panel
    assert sp({}, "cse_a", "T1")                                   # nothing known yet
    assert sp({"chat_id": "cse_a"}, "cse_a", None)
    assert sp({"chat_id": "cse_a"}, None, None)                    # chat not shown right now
    assert not sp({"chat_id": "cse_a"}, "cse_b", None)
    assert not sp({"target_id": "T1"}, None, "T2")
    assert not sp({"orphan_since": 1, "chat_id": "cse_a"}, None, None)
    assert not sp({"orphan_since": 1}, "cse_a", None)              # identity never known
    assert sp({"orphan_since": 1, "chat_id": "cse_a"}, "cse_a", None)
    assert not sp({"browser_id": "B1"}, None, None, "B2")         # Chrome restarted
    assert sp({"browser_id": "B1"}, None, None, "B1")
    assert not sp({"panel_target": "P1"}, None, None, None, "P2")  # side panel reopened
    e = {"opened_at": 0.0, "chat_id": "cse_a"}
    assert pm.decide(e, 500, ttl=100, tab_live=True, title_prefix="", busy=False, live_chat="cse_b") == pm.ORPHAN


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
