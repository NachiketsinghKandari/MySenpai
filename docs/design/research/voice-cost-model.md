# Voice cost model — measured, priced, and what on-device actually removes

Status: research record, 13 Dec 2026. Companion to `docs/design/read-along-mode.md`.
All vendor prices fetched 13 Dec 2026 at ₹88/$; every figure links to its source below.

## 1. Rate-card reality check

The ledger (`api/app/core/session_cost.py`) bills three things: TTS by live character, STT by
second of audio sent, LLM by call. Its rates (`api/.env.example:134-137`) are:

| Line | Card | Actual today | Verdict |
|---|---|---|---|
| TTS | ₹2.00 / 1k chars | Sarvam Bulbul v4-flash ≈ **₹2.00** | correct |
| STT Sarvam | ₹0.49 / min | Sarvam PAYG **₹0.49** (Business ₹0.38) | correct |
| STT Deepgram | ₹0.68 / min | Nova-3 multilingual **₹0.51** (mono ₹0.42) | **stale, ~25% high** |
| LLM | ₹0.05 / call | plausible; not vendor-verified | keep |

Deepgram cut streaming prices in the last 24 months (multilingual $0.0092 → $0.0058, −37%;
English $0.0077 → $0.0048, −38%). The card still carries the old number, so any Deepgram session
in the ledger reports a higher cost than the invoice. Fix it when someone next touches settings.

## 2. TTS: cached, licensed, and effectively free per session

| Vendor | ₹/1M chars | hi-IN | mr-IN | Cache + re-serve |
|---|---:|---|---|---|
| **Sarvam Bulbul v4-flash** | **₹2,000** | yes | yes | **yes, output rights assigned perpetually** |
| Sarvam v3 | ₹3,000 | yes | yes | yes |
| OpenAI tts-1 | ₹1,320 | yes | yes | **service retired 6 Jan 2027** |
| Google Chirp 3 HD | ₹2,640 | yes | yes | terms unverified for standing storage |
| Google Neural2 | ₹1,408 | yes | yes | unverified |
| ElevenLabs Flash v2.5 | ₹3,520 | yes | **no** | yes on paid plan |
| Azure Neural | ₹1,320 | yes | yes | unverified |
| Polly Neural | ₹1,408 | yes | **no** | explicitly allowed |

- **Marginal TTS on a cache hit is exactly ₹0** — `session_cost.py` bills `tts_live_chars` only.
- **Compile cost of a chapter** (≈6,000 chars/language × 4 languages): **₹48** on Sarvam. ₹84 on
  ElevenLabs Flash, ₹63 on Chirp 3 HD.
- **Break-even:** at ₹149/student and a 30% contribution margin, ₹48 is **~1 student-month**.
- **10% miss rate** on a 6,000-char session: **₹1.20**.
- **Licensing is a real moat input:** Sarvam assigns output rights to us perpetually, including
  after we stop paying; Polly and Cartesia permit cache-and-replay. Azure and Google do not
  document it — switching TTS vendor could invalidate the entire clip library.

## 3. STT: the only metered line that moves

| Vendor / model | ₹/min | Code-mixed | Word timings in stream |
|---|---:|---|---|
| Sarvam Saaras v4 (Business) | **0.38** | **codemix mode, first-class** | no (segment offsets, final only) |
| Sarvam PAYG | 0.49 | yes | no |
| Deepgram Nova-3 mono | 0.42 | no | **yes** |
| AssemblyAI STT-3.7 realtime | 0.44 | partial | **yes** |
| **Deepgram Nova-3 multilingual** | **0.51** | en/hi/mr | **yes** |
| Azure standard realtime | 1.47 | hi/mr | yes |
| Google STT v2 | 1.41 | hi/mr (chirp) | **no** in streaming |
| OpenAI gpt-live-transcribe | 1.50 | hints | no |

Two facts that matter for read-along:

1. **Per-word highlighting needs Deepgram or AssemblyAI.** Sarvam returns segment offsets on the
   final only, so a Sarvam session can colour words as text arrives (what we do now) but cannot
   time-align them to the child's voice. You cannot have both **Sarvam codemix** and
   **word-timed highlighting** in one session.
2. **Google's "billed per 15 s" premise is stale** — v2 now bills per 1-second increment.

At 4,000 minutes/month (1,000 sessions × 4 min) the whole vendor choice is worth ~₹500/month
(Sarvam ₹1,520 vs Deepgram ₹2,040). **Pick on timings and Indic accuracy, not price.**

## 4. Per-session arithmetic

Baseline is the measured README session: **₹0.34, 0.11 ₹/min**, TTS ₹0 saved ₹0.42.

Read-along listening, at a child's 1.8 words/s plus ~10% restart overhead (effective 1.62 w/s):

| Chapter shape | Answer words (7 Qs) | Read-along minutes | @₹0.49 | @₹0.51 | Session total |
|---|---:|---:|---:|---:|---:|
| Seed as it stands (21 w) | 147 | 1.5 | ₹0.74 | ₹0.77 | **₹1.08** |
| Realistic Class 6–8 (60 w) | 420 | 4.3 | ₹2.12 | ₹2.20 | **₹2.46** |
| Long answers (120 w) | 840 | 8.6 | ₹4.23 | ₹4.40 | **₹4.57** |

Read-along adds **no TTS** (cache hit on the already-compiled answer) and **no LLM** (a literal
read is graded by alignment, not by the semantic fallback). It is purely listening time.

₹/min barely moves; ₹/session rises with the minutes. That is why the metric to watch is
₹/session at a stated chapter length, not ₹/min alone.

## 5. What on-device STT actually removes

Three numbers, deliberately separate:

| | Now | 12 months | 24 months |
|---|---:|---:|---:|
| Sessions that could run fully on-device (₹10–15k Android, school child) | 5–15% | 20–35% | 45–60% |
| **STT rupees removed** | **8–15%** | ~20% | 30–40% |

Reasons the rupee number lags the session number:

- **Adverse selection.** On-device absorbs short, clean, single-language minutes; cloud keeps the
  long, noisy, code-mixed ones. Move every 1-minute English read local out of a mix of 1-minute and
  5-minute sessions and you remove 17% of minutes, not 50%.
- **The web path gets nothing.** `SpeechRecognition.processLocally` is Chrome **desktop** only
  (Chrome 139+); no Chrome Android, no Safari. MySenpai ships as a PWA, so on-device is unavailable
  without a native shell (Capacitor/React Native).
- **Marathi has no on-device model** from Google or Apple; Hindi is beta. The only mr-IN path is
  running AI4Bharat IndicConformer (~190 MB, MIT) ourselves — a model project.
- **Cloud list prices are flat, not falling.** Google $0.024/min and AWS $0.024/min unchanged for
  9–10 years; AWS's streaming tier did cut −58% recently, Deepgram −38%, while AssemblyAI's
  realtime price *doubled*.

What on-device genuinely buys: **offline, latency, privacy** — all sellable in low-connectivity
schools. What it costs: a permanent dual path (endpointing, alignment, punctuation, language ID,
fallback, fragmentation), roughly an engineer-quarter up front and 15–20% of app engineering.

## 6. What we may put on a slide

**Safe:**
- "Every line the tutor can say is compiled once and cached; a repeat play costs **₹0**."
- "Our cache is licensed to re-serve — Sarvam assigns output rights to us perpetually."
- "A chapter compiles for **₹48** in four languages; one student-month amortises it."
- "Read-along adds only listening time — ₹0.7 on the seeded chapter, ₹2–2.5 on a normal one."
- "We remove **~15% of STT spend** with on-device recognition in year one, ~35% by 2028, and voice
  works offline on the phones our students own."

**Unsafe:**
- "STT cost goes to zero." False for a PWA, false for Marathi, and adverse selection means the
  rupees lag the sessions badly.
- "Cloud STT keeps getting cheaper." Flat for the incumbents; one competitor's price doubled.
- "We run entirely on-device." We do not; the only device-side path is browser STT, which is cloud.

## 7. Actions

1. Correct `STT_INR_PER_MINUTE_DEEPGRAM` 0.68 → 0.51 (and note the mono rate) when settings are next
   touched; the ledger currently overstates Deepgram sessions by ~25%.
2. Read-along: choose the STT per session deliberately — **Sarvam for Hinglish**, **Deepgram for
   word-timed highlighting**. Do not promise both.
3. If a jury asks about cost trajectory, lead with **offline and latency**, and quote the rupee
   reduction, not "zero".

## Sources

STT: [Sarvam](https://sarvam.ai/pricing) · [Deepgram](https://deepgram.com/pricing) ·
[AssemblyAI](https://www.assemblyai.com/pricing) · [Azure](https://azure.microsoft.com/en-us/pricing/details/cognitive-services/speech-services/) ·
[Google](https://cloud.google.com/speech-to-text/pricing) · [OpenAI](https://platform.openai.com/docs/pricing) ·
[AWS](https://aws.amazon.com/transcribe/pricing/)
TTS: [Sarvam](https://www.sarvam.ai/pricing) · [ElevenLabs](https://elevenlabs.io/pricing/api) ·
[Google](https://cloud.google.com/text-to-speech/pricing) · [Azure](https://azure.microsoft.com/en-us/pricing/details/speech) ·
[Polly](https://aws.amazon.com/polly/pricing/)
On-device: [Android SpeechRecognizer](https://developer.android.com/reference/android/speech/SpeechRecognizer) ·
[ML Kit GenAI speech](https://developers.google.com/ml-kit/genai/speech-recognition/android) ·
[Chrome 139](https://developer.chrome.com/release-notes/139) ·
[Apple SFSpeechRecognitionRequest](https://developer.apple.com/documentation/speech/sfspeechrecognitionrequest/requiresondevicerecognition) ·
[AI4Bharat IndicConformer](https://ai4bharat.iitm.ac.in/areas/model/ASR/IndicConformer/) ·
[Statcounter India](https://gs.statcounter.com/android-version-market-share/mobile/india)
