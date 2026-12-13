# Unit economics at real daily usage

Status: research record, 13 Dec 2026. Companion to `voice-cost-model.md`.
Question: if a student uses MySenpai **15–30 minutes a day, every day**, what does one student cost
per month, and what price survives it?

## Assumptions (each one stated, so it can be argued with)

Anchored on the measured production session (`README.md:79-82`):

> cost 0.34 INR (0.11 INR/min): tts 0.00 (saved 0.42), stt 0.28 for **34.2 s**, llm 0.05 over 1 call

That is a ~3.1-minute session in which the child spoke **34 s, or 18% of the time**. Everything
below scales from that:

| Input | Value | Why |
|---|---|---|
| Speech share, recitation only | **20%** | measured 18%, rounded up |
| Speech share, with read-along | **45%** | the child reads the model answer aloud, then answers |
| STT rate | ₹0.38 / ₹0.49 / ₹0.51 per minute | Sarvam Business / Sarvam PAYG / Deepgram multilingual |
| LLM | 1 call per 3 session minutes @ ₹0.05 | measured rate; read-along turns call it less |
| TTS | ₹3 per student-month | ₹48/chapter ÷ 4 languages ÷ 7-student class × 2 chapters, shared |
| Infra/storage/egress | ₹10 per student-month | estimate, not measured |

Only *speech* is billed; tutor audio is TTS cache. Silence costs nothing.

## Cost per active hour

| Mode | ₹ per active hour (Sarvam PAYG) |
|---|---:|
| Recitation only | **₹8.6** |
| With read-along | **₹16.0** |

A student doing 30 min/day is **15 hours a month** — so read-along at this usage is ₹226/month
before infra, against a ₹149 price.

## Monthly matrix (Sarvam PAYG ₹0.49, 30 days)

| Usage | Mode | STT | LLM | Total | @₹99 | @₹149 | @₹199 | @₹299 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 15 min/day | Recitation | ₹44 | ₹8 | **₹65** | +₹34 | +₹84 | +₹134 | +₹234 |
| 30 min/day | Recitation | ₹88 | ₹15 | **₹116** | −₹17 | +₹33 | +₹83 | +₹183 |
| 15 min/day | Read-along | ₹99 | ₹8 | **₹120** | −₹21 | +₹29 | +₹79 | +₹179 |
| 30 min/day | Read-along | ₹199 | ₹15 | **₹227** | −₹128 | **−₹78** | −₹28 | +₹72 |

Vendor choice moves each row by ~₹3–20/month — it is never the decision. **Usage is.**

At Sarvam Business (₹0.38): every row improves by ~₹20–45. The 30-min read-along row becomes
₹182, which is still under water at ₹149 but positive at ₹299.

## Break-even usage at ₹149

| Mode | At 70% gross margin | At 50% gross margin |
|---|---:|---:|
| Recitation only | **9 min/day** | 18 min/day |
| With read-along | **4.5 min/day** | 8.6 min/day |

Stated plainly: **₹149 buys about 10 hours a month of recitation, or about 4–5 hours of read-along**,
if you want a healthy margin. 30 min/day is 15 hours.

## The one thing that changes the answer

On-device STT on the read-along minutes (short, clean, single-language reads):

| Read-along, 30 min/day, Sarvam PAYG | Total/month | Margin at ₹149 |
|---|---:|---:|
| All cloud | ₹227 | **−₹78** |
| 40% of speech on-device | ₹147 | **+₹2** |
| 60% of speech on-device | ₹107 | **+₹42** |

That is the real argument for a native shell: not "cost goes to zero", but **it is what makes an
unlimited ₹149 plan survivable at 30 min/day.** On the PWA this lever does not exist.

## Cohort view

1,000 students at 30 min/day read-along, all cloud: **₹2.27 lakh/month ≈ ₹27 lakh/year** in STT and
LLM alone, against ₹1.49 lakh of revenue at ₹149. The plan does not close.

At 15 min/day recitation-only: ₹65k/month, ₹84k gross — workable.

## What this implies for pricing

1. **Do not sell "unlimited voice" at ₹149.** Sell minutes: ₹149 ≈ 10 voice-hours/month, ₹299 ≈
   25, ₹499+ for heavier. A per-minute cap is honest, easy to explain, and protects the unit
   economics without a fair-use clause nobody reads.
2. **Keep the ₹99 founding price for one month only.** At ₹99 the 15-min read-along row already
   loses money; it is a customer-acquisition cost, not a price.
3. **Meter per student, not per teacher.** The teacher plan is priced per student precisely because
   usage scales per child; a flat class price invites the 30-min power user to be subsidised by the
   quiet one.
4. **Show the meter in the teacher dashboard.** Minutes used per student this month, against the
   plan. It makes the cap feel like a feature (visibility) rather than a throttle.
5. **Read-along is the expensive feature, not the cheap one.** It roughly doubles speech share per
   session. Price it as part of a tier, never as a free add-on.

## What to put on a slide

- "A measured session costs ₹0.34. A 30-minute-a-day student costs ₹116–227 a month depending on
  whether they read aloud with the tutor."
- "Voice costs ₹8.6 per active hour for recitation, ₹16 with read-along."
- "On-device recognition on the read-along minutes removes ~₹80–120 a month at the top end — that
  is what makes a flat plan safe."
- Do **not** say "voice is nearly free". At 30 min/day it is the largest cost line in the business.
