"""Tells the computer's own sound (a video, music) apart from the user at the microphone.
Windows reports how loud the speakers play (a level, not the sound itself: nothing is recorded). While they play, this
learns how loud that arrives at the microphone (nothing with headphones); only what is clearly louder counts as the user.
The "PC sound" button on the bar, or "ignore / listen to the computer sound", is something else: may Jarvis listen to
what the computer plays when he is asked about it (listen.py)? Kept in the file pc-sound."""
import collections, os, threading, time

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pc-sound")
CLEARLY = 2.5            # times louder at the microphone than the computer's sound usually arrives
FIRST = 6000.0           # microphone loudness per level before anything is learned: loud speakers near the microphone
levels = collections.deque([0.0] * 12, maxlen=12)      # the last 0.5 s: sound reaches the microphone a little later
ratios = collections.deque(maxlen=250)                 # 20 s of "computer plays": loudness at the microphone per level


def heard():
    """Is Jarvis allowed to hear the computer's sound? Default: no."""
    try:
        return open(FILE).read().strip() == "on"
    except OSError:
        return False


def allow(on):
    with open(FILE, "w") as f:
        f.write("on" if on else "off")


def level():
    return max(levels)


def learn(loud, lev):
    if lev > 0.01:
        ratios.append(loud / lev)


def echo(lev):
    """Louder than this at the microphone is not the computer. 0 when it plays nothing."""
    if lev <= 0.01:
        return 0.0
    usual = sorted(ratios)[len(ratios) * 2 // 5] if len(ratios) >= 25 else FIRST   # below the middle: the user's own voice is in there too
    return lev * usual * CLEARLY


def watch():
    """Reads the speakers' level 25 times a second. The default speakers can change, so look for them again."""
    import comtypes
    from comtypes import CLSCTX_ALL
    from pycaw.api.endpointvolume import IAudioMeterInformation
    from pycaw.utils import AudioUtilities
    comtypes.CoInitialize()
    while True:
        try:
            meter = AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(0, 1).Activate(
                IAudioMeterInformation._iid_, CLSCTX_ALL, None).QueryInterface(IAudioMeterInformation)
            for _ in range(125):
                levels.append(meter.GetPeakValue())
                time.sleep(0.04)
        except Exception:  # noqa: BLE001 - no speakers for a moment
            levels.append(0.0)
            time.sleep(2)


def start():
    threading.Thread(target=watch, daemon=True).start()
