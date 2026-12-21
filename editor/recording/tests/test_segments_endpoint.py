"""The dictation server's /segments endpoint, with a stand-in model (no GPU, nothing saved).
Run with the dictation venv's Windows python:  python.exe test_segments_endpoint.py <dictation server folder>"""
import json, os, sys, tempfile, threading, urllib.request
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()  # the module's BASE, logs and stores go to a temp folder
sys.path.insert(0, sys.argv[1])
import dictation_server as d


class Seg:
    def __init__(s, a, b, t, words=None): s.start, s.end, s.text, s.words = a, b, t, words


class W:
    def __init__(s, a, b, w): s.start, s.end, s.word = a, b, w


class Fake:
    def transcribe(self, audio, **kw):
        assert audio.dtype.name == "float32" and len(audio) == 32000 and kw["vad_filter"] and kw["word_timestamps"]
        two = [W(0.2, 0.5, " Look"), W(0.5, 0.9, " here."), W(5.0, 5.4, " Fix"), W(5.4, 6.0, " it.")]
        return iter([Seg(0.2, 6.0, " Look here. Fix it.", two), Seg(6.1, 6.5, "  ")]), None


d.whisper.model = Fake()
got = d.whisper.segments(b"\0\0" * 32000, 30.0)
assert got == [{"start": 30.2, "end": 30.9, "text": "Look here."}, {"start": 35.0, "end": 36.0, "text": "Fix it."}], got
srv = d.ThreadingHTTPServer(("127.0.0.1", 0), d.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = "http://127.0.0.1:%d/segments?offset=60" % srv.server_address[1]
got = json.loads(urllib.request.urlopen(urllib.request.Request(url, data=b"\0\0" * 32000)).read())
assert got["segments"][1] == {"start": 65.0, "end": 66.0, "text": "Fix it."}, got
assert not os.path.exists(os.path.join(d.STORE, "audio")) or not os.listdir(os.path.join(d.STORE, "audio")), "nothing saved"
srv.shutdown()
print("segments endpoint: 2 checks passed")
