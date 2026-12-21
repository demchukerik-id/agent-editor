import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
from reply_format import structure_reply  # noqa: E402


def test_example_com_reply():
    raw = ('Used Claude in Chrome (2 actions)\n\nUsed Claude in Chrome (2 actions)\n\n'
           'The page title is "Example Domain".\n\n\nOpened example.com\n\nRan page script')
    out, ok = structure_reply(raw)
    assert ok
    assert out == ('Answer\nThe page title is "Example Domain".\n\n'
                   'Actions (2)\n1. Opened example.com\n2. Ran page script')


def test_repeated_actions_fold():
    raw = "Used Claude in Chrome (3 actions)\nDone.\nCaptured screenshot\nCaptured screenshot\nRan page script"
    out, _ = structure_reply(raw)
    assert "1. Captured screenshot x2" in out and "2. Ran page script" in out


def test_notice_passes_through():
    assert structure_reply("connected") == ("connected", False)
    assert structure_reply("closed") == ("closed", False)


def test_multiparagraph_answer_kept():
    raw = "Used Claude in Chrome (1 actions)\nPart 1.\n\nPart 2 has detail.\nRead page text"
    out, _ = structure_reply(raw)
    assert out.startswith("Answer\nPart 1.\n\nPart 2 has detail.")
    assert out.endswith("Actions (1)\n1. Read page text")


def test_icon_glyph_lines_between_actions():
    # Real scrape 2026-09-29: a private-use icon glyph sits on its own line
    # before each action.
    raw = ("Used Claude in Chrome (3 actions)\n\nUsed Claude in Chrome (3 actions)\nAnswer text.\n\n"
           "\nOpened example.com\n\nOpened iana.org\n\nRead page text")
    out, _ = structure_reply(raw)
    assert out == ("Answer\nAnswer text.\n\nActions (3)\n"
                   "1. Opened example.com\n2. Opened iana.org\n3. Read page text")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
