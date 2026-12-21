---
name: analyzing-video-before-prompting
description: "The six lenses for analysing a reference video, the sound checklist, and the ffmpeg measurements to run before writing any video prompt"
metadata: 
  node_type: memory
  type: reference
  originSessionId: 33a4efea-a945-4f67-bd1e-a59e14e77243
  modified: 2026-08-09T15:37:18.320Z
---

When Erik asks you to study a reference video and write a prompt from it,
describing what visibly happens is **not enough** and he will catch it. An agent
watched a clip at 2-second intervals, described every action correctly, and
still missed that the character had a superpower and that half the runtime was a
time freeze. The generation was worthless.

## Measure first — always

```bash
# scene cuts -> real shot boundaries
ffmpeg -i in.mp4 -vf "select='gt(scene,0.15)',showinfo" -f null - 2>&1 \
  | grep -oE "pts_time:[0-9.]+"

# motion per second -> finds freezes, held beats, peaks
ffmpeg -i in.mp4 -vf "fps=4,scale=160:90,tblend=all_mode=difference,\
signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-" -f null -
```

A collapse in the motion number is a freeze or held beat — **invisible frame by
frame**, because each individual frame looks normal. Run these on your own
output too, to prove a beat landed instead of claiming it.

## The six lenses

Assign one lens per agent, each watching the **whole** video. Do not slice by
time — that was tried and each agent saw a fragment while nobody saw the arc.

1. **Mechanism** — what is actually happening and *why*. The premise, the rule
   of the world, the trick. This is the lens that gets missed and it is the one
   that matters most. "She picks up the wig" and "she telekinetically lifts the
   wig inside frozen time" produce completely different films.
2. **Craft** — camera move per shot (named: push in, truck, tracking, static),
   lens and depth of field, lighting direction and quality, colour grade,
   atmospheric haze, depth structure, scale range.
3. **Subject** — characters and objects: appearance, wardrobe colours, age,
   posture, continuity across shots, what stays identical and what changes.
4. **Expressions** — faces and body language beat by beat. What each person
   feels and when it shifts. Comedy and emotion live here, and a prompt without
   it produces blank actors.
5. **Edit and rhythm** — what each cut *does*, why it lands where it does, shot
   durations, where the rhythm accelerates or holds, and what the still beats
   are for.
6. **Time-slicing** — sample densely (1 s or finer) and report the literal
   sequence, so nothing between the other lenses' attention is dropped.

## Sound — what to catch

Two different jobs, and neither tool does both:

**Timing is measured, never guessed.** Decode to raw PCM and window it yourself.
`astats reset=N` counts audio *frames*, not seconds — using it gave a wrong time
axis twice and the false conclusion "audio is flat, no silence" on a clip that
had a 2-second fade to −81 dB and a +59 dB slam.

```bash
ffmpeg -i in.mp4 -vn -ac 1 -ar 16000 -f s16le audio.raw
# then RMS over fixed 0.25s or 0.5s windows in python; flag jumps >=8dB,
# drops <=-8dB, and anything below -45dB as near-silent
```

**Identity comes from Fun-Audio-Chat** (isolated venv, transformers 4.52.3).
It hears structure and content accurately but **fabricates precision** — verified
on a synthetic test where it got tone/silence/tone right but the frequency and
durations wrong. Use it for *what*, never for *when*.

Checklist for the sound pass:
- every distinct effect and what physically makes it
- music: instruments, tempo, mood, when it enters, when it stops
- the mix: what is foreground vs background, loud vs quiet
- space: reverb, room size, stereo width
- **silence and dynamic swings, with exact measured timestamps**
- whether hits land *on* cuts — in one reference, three of five audio events
  fell within 0.1 s of an edit. Sound was driving the edit, not following it
- speech or vocal sounds

## Prompt-writing rules earned from failures

**Never write `[Shot N]` unless you want a cut.** H3 treats shot markers and
"the shot cuts to" as literal. One continuous take = one `[Shot 1]` with
timestamped beats inside and camera motion for framing changes.

**Over-specify anything supernatural or absent.** Models default to continuous
motion and to *showing something*. Name every frozen element, say "the entire
frame becomes a perfectly still photograph", name who is the only thing moving.
Even so, **H3 refuses true black frames** — it ignored a 2-second cut to black
twice. Do that in post.

**Describe optics, not contents.** Listing objects makes the model maximise all
of them: an over-stuffed forest, jellyfish cloned at identical scale. Specify
depth structure, haze falloff, scale range, and where detail concentrates.

**But restraint means concentrating detail, not deleting it.** Over-correcting
produced a colourless empty image. Bank rich colour at the edges, leave the
centre open.

See [[h3-video-generation]] for the pipeline and prompt format.
