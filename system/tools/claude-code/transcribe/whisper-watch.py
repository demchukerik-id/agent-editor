#!/usr/bin/env python3
"""Watch folders for new recordings and transcribe them locally with faster-whisper.

For every new video/audio file whose size has stopped changing, writes
<name>.txt (timestamped lines) and <name>.srt next to it, then prints the
.txt path on stdout (one line per file) so a monitor can pick it up.
"""
import os, sys, time, glob, argparse, datetime

EXTS = (".mp4", ".mkv", ".mov", ".webm", ".m4a", ".mp3", ".wav")

def fmt(t):
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:04.1f}"

def srt_ts(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"

def transcribe(model, path):
    segs, info = model.transcribe(path, beam_size=5, vad_filter=True, language=None)
    base = os.path.splitext(path)[0]
    lines, srt = [], []
    for i, s in enumerate(segs, 1):
        text = s.text.strip()
        if not text:
            continue
        lines.append(f"[{fmt(s.start)} -> {fmt(s.end)}] {text}")
        srt.append(f"{i}\n{srt_ts(s.start)} --> {srt_ts(s.end)}\n{text}\n")
    header = f"# {os.path.basename(path)} | language={info.language} p={info.language_probability:.2f} | duration={info.duration:.1f}s | model=large-v3-turbo\n"
    with open(base + ".txt", "w", encoding="utf-8") as f:
        f.write(header + "\n".join(lines) + "\n")
    with open(base + ".srt", "w", encoding="utf-8") as f:
        f.write("\n".join(srt))
    return base + ".txt", len(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folders", nargs="*", default=["/mnt/c/Users/demch/Videos/Screen Recordings"])
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--compute", default="float16")
    ap.add_argument("--poll", type=float, default=3.0)
    ap.add_argument("--once", help="transcribe this one file and exit")
    a = ap.parse_args()
    if not a.folders:
        a.folders = ["/mnt/c/Users/demch/Videos/Screen Recordings"]

    from faster_whisper import WhisperModel
    t0 = time.time()
    model = WhisperModel(a.model, device=a.device, compute_type=a.compute)
    print(f"READY model={a.model} device={a.device} load={time.time()-t0:.1f}s folders={a.folders}", flush=True)

    if a.once:
        t1 = time.time(); out, n = transcribe(model, a.once)
        print(f"DONE {out} segments={n} took={time.time()-t1:.1f}s", flush=True)
        return

    sizes = {}
    while True:
        for folder in a.folders:
            for p in sorted(glob.glob(os.path.join(folder, "*"))):
                if not p.lower().endswith(EXTS) or os.path.exists(os.path.splitext(p)[0] + ".txt"):
                    continue
                try:
                    sz = os.path.getsize(p)
                except OSError:
                    continue
                if sizes.get(p) != sz or sz == 0:
                    sizes[p] = sz  # still being written, check again next poll
                    continue
                try:
                    t1 = time.time(); out, n = transcribe(model, p)
                    print(f"DONE {out} segments={n} took={time.time()-t1:.1f}s", flush=True)
                except Exception as e:
                    print(f"ERROR {p}: {e}", flush=True)
                    open(os.path.splitext(p)[0] + ".txt", "w").write(f"# ERROR {e}\n")
        time.sleep(a.poll)

if __name__ == "__main__":
    main()
