"""Does an install work, as far as that can be told without a microphone, a sign-in or anything on the screen? Used by setup.ps1."""
import os, subprocess, tkinter
import numpy as np
import where, pc, uia, web, places, listen, bar, pcsound                       # noqa: F401 - all parts load
import comtypes.client, pyaudiowpatch, pycaw.utils, sounddevice                 # noqa: F401
from scipy.signal import resample_poly                                          # noqa: F401
from openwakeword.model import Model

m = lambda n: os.path.join(where.HERE, "models", n)
score = Model(wakeword_models=[m("hey_jarvis_v0.1.onnx")], inference_framework="onnx", melspec_model_path=m("melspectrogram.onnx"),
              embedding_model_path=m("embedding_model.onnx")).predict(np.zeros(1280, np.int16))
assert len(score) == 1, "the wake word model does not load"
tkinter.Tcl()
comtypes.client.GetModule("UIAutomationCore.dll")
r = subprocess.run([os.path.join(where.HERE, "deskdive.exe"), "--version"], capture_output=True, creationflags=0x08000000, timeout=30)
assert r.returncode == 0, "deskdive.exe does not start"
r = subprocess.run(where.bash('test -x "$S/jarvis-agent.sh" && test -r "$S/where.json" && cd "$(jarvis folder)" && echo "ok $0"', "a b"), capture_output=True, creationflags=0x08000000, timeout=60)
assert r.stdout.decode().strip() == "ok a b", "the WSL side does not answer: %r" % (r.stdout + r.stderr)[-300:]
print("all parts load;", sounddevice.query_hostapis(0)["name"], "sound,", len(sounddevice.query_devices()), "devices")
