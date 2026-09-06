# voice-flow vs Wispr Flow — Competitive Notes

Dated from deep-research into Wispr Flow (Aug 2026): $361M raised, $2B valuation, ~90% gross
margins, 4.6M monthly visits, 270 Fortune 500 users. We are a local, free, Windows-only
dictation app with correction memory. These notes turn that research into positioning,
product, and distribution decisions for voice-flow.

## 1. Positioning — lean into the opposite

Wispr Flow is cloud-first and proved itself **privacy-vulnerable** (2025 incident: audio +
screenshots uploaded without disclosure, a reporter got banned, CTO apology, Privacy Mode added
later). Its monetization also requires cloud.

voice-flow's defensible wedge:
- **100% local**: recording, transcription (LocalWhisperBackend), and corrections never leave
  the PC. No account, no cloud, nothing to leak.
- **Free forever**. No $12–15/mo, no 2000-word activation walls.
- **Owner-controlled**: the user owns the app, the model weight, the correction file.

Every marketing copy note should lead with these three. Let Wispr sell speed; we sell
**privacy + ownership + price**, the exact axis on which they got burned publicly.

## 2. What Wispr gets right that we already have or should copy

- **Correction memory = Wispr's flywheel, already built.** Wispr's loop is: capture real
  speech → improve models → better dictation. We do the per-user version with
  `voice_flow/memory.py`: remember correct → apply to all future dictation. This is the #1
  differentiating feature and it is *already shipping*. Market it explicitly
  ("the app gets better the more you use it"). Add a count in the tray (done) and surface
  "N corrections learned" somewhere the user sees it.
- **Quiet capture-then-apply is the right UX.** Wispr's user flows made "dictate, then it
  appears at cursor with formatting" the standard. voice-flow matches this: hold `right_ctrl`
  → speak → paste into active field. Keep it one-hotkey and dead-simple.
- **Formatting/punctuation polish is the perceived-quality bar** (Wispr's headline is clean
  prose, not raw words). We already have `voice_flow/polish.py` — make punctuation,
  capitalization, and command-word handling (new line, delete word, select all) feel
  exceptional. This is where dictation feels "magic" vs "good transcription."

## 3. Feature gaps to close (in priority order)

1. **Command vocabulary** — newline/undo/backspace/period/next-line. Cheap to do locally
   (regex over transcribed text, before paste) and closes most of the perceived gap.
2. **Startup reliability** — launch-on-boot, auto-config, and resilience on machine power
   changes (sleep/wake). Wispr is a click-in and go; a hotkey app lives or dies on
   persistence.
3. **Low-latency feedback** — audible/visual cue the moment recording starts/stops.
4. **Mobile** — out of scope for now; desktop is the beachhead. Note it as a future
   defensive gap, not a current priority.
5. **VC++/onnxruntime** — the one technical weakness we have is VAD being disabled because
   VC++ redist was never installed (admin-only). If VAD worked, "only transcribe when I'm
   actually speaking" would be another polish point and a nicer demo. This is the single
   pending install on the machine, not a product decision.

## 4. Distribution — what to adopt, what to skip

Wispr's growth engine: **creator affiliate codes + referral loop** (friend gets 30-day Pro
trial; referrer gets 1 free month; activation = 2000 words dictated or upgrade) + heavy paid
search. 29.6% organic / 19.6% paid — it is a paid-for distribution.

Adopt (free/low-cost equivalents):
- A **referral-style hook that costs us nothing**: "used this? share your best tip / the
  correction that changed your workflow." Word-of-mouth around a surprising save.
- **The 2000-words insight**: get the user past their first few corrections, because that's
  when the memory feature visibly "learns" someone and sticks.
- Publish the "local + private" angle in creator-friendly short clips (Wispr's own
  opposite: this is the argument THAT DOES NOT REQUIRE ad spend).

Skip:
- Paid search / paid creator codes at this stage — no budget, and our moat is
  cost/free, not ARPU.
- FAQ / help-center SEO is worth 1 page max, not a strategy.
- Do not mirror enterprise tiers or "Fortune 500" framing — that story is for
  cloud-moat businesses.

## 5. Competitive risks to watch

- **Google Rambler** (Gemini dictation in Gboard, May 2026) + Google AI Edge Eloquent and
  friends (Willow, Superwhisper, Monologue, Handy, Typeless) — platform bundlers can give
  dictation away free. Their weaknesses: **cloud processing** (privacy), **generic models**
  (no correction memory), **Windows coverage** (Rambler is Android-first). voice-flow's
  answer to bundlers is exactly #1: local + private + self-improving on *your* words.
- **Privacy as a regulator/customer conversation**: If Wispr's incident ever gets picked up
  again, we are the counter-example. Keep a one-line "we are local, here is the proof" note
  and the memory file location, ready to answer in one sentence.
- **Wispr pricing downward** to defend against free/local players — not a near-term threat;
  their cost structure is cloud GPUs.

## 6. Summary of decisions

| Topic | Decision |
|---|---|
| Positioning | Local + private + free + self-improving. Lead the privacy axis, Wispr's weak spot. |
| Feature priority | Command vocabulary → launch-on-boot reliability → recording cues. |
| VAD/onnxruntime | Install VC++ redist once (admin) to re-enable VAD = one polished demo. |
| Distribution | Free word-of-mouth + "watch it learn" moments. No paid spend. |
| Watchlist | Google bundling moves (Rambler); Wispr pricing downswing; privacy press. |
| Out of scope | Mobile, cloud sync, enterprise tiers, creator affiliate program. |

Bottom line: we don't compete with Wispr Flow on brand or capital. We compete on the one
axis it demonstrably failed on, with a feature (correction memory) it offers as a cloud
subscription and we offer as a free local file.