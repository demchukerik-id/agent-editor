# Jev patch notes

Running log of what broke in real runs and what fixed it. Newest entry last.
Each entry: date, what happened, why, what to do instead. Keep it factual and
keep it short. The playbook in `chatgpt-image-creation.md` stays the
instruction manual; this file is the history behind it.

---

## 001 — 2026-09-20 — Multi-line prompts do not survive the ChatGPT composer

**Symptom.** `chatgpt-image-noref` stopped at step 1 with
`text did not land: field holds 'SCENE AND OFF-FRAME GEOGRAPHY\n\n\n\n\nCreate'`.

**Cause.** The prompt was written as a structured document with blank lines
between sections. Every blank line arrives in the ProseMirror composer as two
newlines, so the text the runner reads back never equals the text it typed and
the equality check aborts the run. Nothing was actually sent, but the composer
was left full of the mangled text and had to be cleared before retrying.

**Fix.** Flatten the prompt to ONE line before passing it as `prompt=`.
Collapse every paragraph to single spaces and mark section headers with a
trailing colon so the structure still reads:

```python
paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n", src) if p.strip()]
line  = " ".join(p + ":" if p in HEADERS else p for p in paras)
```

Keep the readable multi-line version as the file of record in the project and
generate the one-line version beside it. A 7,000 character single line is
accepted without complaint.

**Clearing a stuck composer** (CDP, in the run's tab):

```js
const ed = document.querySelector('#prompt-textarea,div[contenteditable="true"]');
ed.focus();
const r = document.createRange(); r.selectNodeContents(ed);
const s = getSelection(); s.removeAllRanges(); s.addRange(r);
document.execCommand('delete');
```

---

## 002 — 2026-09-20 — `chatgpt-open-chat` refuses a title that is slightly wrong

**Symptom.** `STOP at step 3: Jev could not identify 'Doc Threat Snarl Edit'
confidently.` Two looks, best score 0.56 against `none_of_these` at 0.57.

**Cause.** The real chat was titled "Dog Threat Snarl Edit". Jev declined
rather than guessing, which is the correct behaviour and worth keeping.

**Fix.** Do not retype a title from memory or from dictation. Read the
sidebar first and match exactly:

```js
[...document.querySelectorAll('#history a[href*="/c/"]')].map(a => a.innerText.trim())
```

The sidebar must already be expanded for those links to exist, so run this
after `chatgpt-open-chat` has opened it, or expand it first.

---

## 003 — 2026-09-20 — Three attached reference images blind the picker

**Symptom.** With three files attached, `chatgpt-image-ref` stopped at step 2
with `could not identify 'Chat with ChatGPT'`, and a following
`chatgpt-image-send-wait-save` stopped at step 1 with
`could not identify 'Send prompt'`. The tab was visible and healthy, the
composer existed, and the buttons were all present in the DOM:

```
["Expand","Add files and more","High","Start dictation","Send prompt",
 "Open image: User uploaded image","Remove file 1: ...", ... x3]
```

**Cause.** Each attachment adds an "Open image" button and a "Remove file N"
button to the composer form. Three attachments add six elements, which pushes
the real composer and the send button past the snapshot's 35-element cap.

**Fix.** Two attachments are safe. At three or more, drive the composer
directly and let Jev handle only the wait and the save:

```python
c.send_command("Runtime.evaluate", {"expression":
  """(()=>{document.querySelector('#prompt-textarea,div[contenteditable="true"]').focus();return 1})()"""})
c.send_command("Input.insertText", {"text": one_line_prompt})
c.send_command("Runtime.evaluate", {"expression":
  """(()=>{document.querySelector('form button[aria-label="Send prompt"]').click();return 1})()"""})
```

then `chatgpt-image-wait-save --attach <tab> --param out=...`.

**Watch out.** `chatgpt-image-wait-save` waits on `assistant_image_any`, so an
image already on the page satisfies it instantly and it saves the OLD image in
under a second. Record the md5 of the previous image and re-run the save until
the hash changes before trusting the file.

---

## 004 — 2026-09-20 — Standing rule from Erik: optimize without asking

When a finished run shows a defect that a better prompt would fix, run the
correction round immediately rather than reporting the defect and waiting.
Attach the flawed image as an extra reference, state in the prompt that
everything in it is correct except the one named fault, and describe the fix
as a positive instruction as well as an exclusion. Wording that worked for a
blown-out sun: name where the sun actually sits, say the foliage is dense
enough that no disc, ray or bright hole shows through, and state what the
brightest thing in the frame must be instead.

---

## 005 — 2026-09-20 — ChatGPT's own output filter rejects close face-contact prompts

**Symptom.** The run completed normally and Jev did everything right, but the
chat answered: *"We're so sorry, but the image we created may violate our
guardrails around nudity, sexuality, or erotic content. If you think we got it
wrong, please retry or edit your prompt."* No image was produced.

**Cause.** The prompt asked for an extreme close-up of a laughing face with a
dog's tongue on the skin, written with words the classifier reads as intimate:
"tongue extended flat against his skin", "wet and pink", "laughing
helplessly", "in contact with his skin, not merely close to it". A reference
photo of a face being licked at the same closeness was attached alongside it.
This is ChatGPT's filter, not a Jev failure, so no retry of the same text will
pass.

**Fix.** Rewrite rather than retry, and do all four:

1. Pull the framing back from extreme close-up to a close two-shot.
2. Name the relationship and the genre up front — "an ordinary happy moment
   between a young man and his puppy, the kind of snapshot a family keeps".
3. Replace the contact wording with plain behaviour: "nuzzling the side of his
   face", "her muzzle lowered to his cheekbone in a quick greeting". Drop
   "wet", "pink", "flat against his skin", "helplessly".
4. Drop any reference image showing that same contact, and state the subject
   is fully dressed.

Reworded that way the identical shot generated first time in 54 s.

## 2026-10-01 · ChatGPT renamed the composer
ChatGPT's message box aria-label changed from "Chat with ChatGPT" to "Ask ChatGPT". The type step's target
"Chat with ChatGPT" then scored 0.54 (gate 0.60) and the run stopped at step 1. Fix: the four image playbooks
now target "Ask ChatGPT (the message box, formerly Chat with ChatGPT)". Found on MMH-012, demchukerik@gmail.com profile.

## 2026-10-01 · ChatGPT dropped the #upload-photos id
The hidden image input no longer has id `upload-photos` (ids are now generated, e.g. `_r_104_`). `chatgpt-image-ref*` stopped at
step 1 with `file input '#upload-photos' not found`. Fix: selector `form input[type="file"][accept="image/*"]` (the image-only
input; another one accepts image/*,video/* and one accepts anything). Also: a brand-new tab can drop typed text while ChatGPT
boots (`text did not land`); attach to the same tab a few seconds later and it works.
