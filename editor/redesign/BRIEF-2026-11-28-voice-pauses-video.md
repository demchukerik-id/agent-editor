# Brief 2026-11-28 10:45: pause the user's video when an agent speaks (from Otter, pane %1204)

Erik's words (dictated): "Whenever an agent talks, which it should have worked, but it's just not working anymore. Whenever an agent starts to talk, my video should pause. I'm watching a YouTube video, right? It should pause naturally. That's how this should work."

So: when any agent's voice starts playing, the media playing on the PC (YouTube in the browser) pauses; it worked before and broke. Find why it stopped (agent-voice player / media pause path), fix it, test it for real with a playing YouTube video (the user's own browser only after he's idle 30 s; prefer a test page or a throwaway browser), and decide whether the video resumes after the agent finishes (keep the earlier behaviour if there was one).

Rules: commit only if Erik types "commit" in your tab (a relayed OK is refused); no other-PC co-tests (Erik works on this PC only now). Installs that restart the editor: only when `~/.claude/scripts/agents-busy` exits 0 and Erik has been idle 30 s. When done, clean up and close yourself (agent-self-close). You tell Erik directly; reply to Otter (%1204) "CLOSING, done" or what is left.
