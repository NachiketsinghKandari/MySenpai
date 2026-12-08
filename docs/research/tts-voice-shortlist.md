# TTS voice shortlist

Last updated: 2026-12-07

This is the listening log for the Indian tutor voices. It is deliberately
separate from the provider cost matrix: a voice can pass the accent test and
still lose on word-mark support, price, or both. Keep the user's verdicts in
their own words and append new auditions rather than rewriting old ones.

The three lines used for every audition are at the bottom.

## Google Cloud TTS

### English (en-IN)

| Voice | Verdict | Native word marks | ₹/1M chars | Bank ₹ (3,917 chars) |
|---|---|---:|---:|---:|
| `en-IN-Chirp3-HD-Erinome` | shortlisted | No | 2,490 | 9.75 |
| `en-IN-Chirp3-HD-Kore` | shortlisted | No | 2,490 | 9.75 |
| `en-IN-Chirp3-HD-Laomedeia` | shortlisted | No | 2,490 | 9.75 |
| `en-IN-Chirp3-HD-Vindemiatrix` | shortlisted | No | 2,490 | 9.75 |
| `en-IN-Neural2-D` | barely passing | Yes | 1,328 | 5.20 |
| `en-IN-Wavenet-E` | barely passing | Yes | 332 | 1.30 |

### Hindi (hi-IN)

| Voice | Verdict | Native word marks | ₹/1M chars | Bank ₹ (1,291 chars) |
|---|---|---:|---:|---:|
| `hi-IN-Chirp3-HD-Achernar` | shortlisted | No | 2,490 | 3.21 |
| `hi-IN-Chirp3-HD-Aoede` | shortlisted | No | 2,490 | 3.21 |
| `hi-IN-Chirp3-HD-Despina` | shortlisted | No | 2,490 | 3.21 |
| `hi-IN-Chirp3-HD-Gacrux` | shortlisted | No | 2,490 | 3.21 |
| `hi-IN-Chirp3-HD-Kore` | shortlisted | No | 2,490 | 3.21 |
| `hi-IN-Chirp3-HD-Sulafat` | shortlisted | No | 2,490 | 3.21 |

### Marathi (mr-IN)

| Voice | Verdict | Native word marks | ₹/1M chars | Bank ₹ (1,136 chars) |
|---|---|---:|---:|---:|
| `mr-IN-Chirp3-HD-Aoede` | shortlisted | No | 2,490 | 2.83 |
| `mr-IN-Chirp3-HD-Autonoe` | shortlisted | No | 2,490 | 2.83 |
| `mr-IN-Chirp3-HD-Gacrux` | shortlisted | No | 2,490 | 2.83 |

There is no `mr-IN` Neural2 voice. Marathi timing-capable voices are limited to
Standard and WaveNet, which were not shortlisted.

## The timing trade-off

- **Chirp 3 HD:** `<mark>` is not in its supported SSML tag list; tags outside
  that list are ignored. These voices need the alignment pass (Deepgram,
  Sarvam Saaras, or local) to produce word marks.
- **Neural2 / WaveNet:** support `<mark>` via the v1beta1 API with
  `enableTimePointing: ["SSML_MARK"]`. Timepoints are start-only; the end of a
  word is the next mark's start, and the last word is clamped to the WAV
  duration.
- **Consequence:** the voices that pass quality for Hindi and Marathi are the
  ones that need the aligner. The voices that give free word marks are the ones
  that are only barely passing for English.

The canonical `WordMarks` envelope absorbs both paths, so this does not change
the client or the replay API — only the build pipeline and its cost.

## Cost snapshot (current bank: 6,344 chars)

Current Sarvam baseline: ₹12.69 TTS + ₹3.02 alignment = **₹15.71**.

| Mix | TTS ₹ | Alignment ₹ | Total ₹ | vs current |
|---|---:|---:|---:|---:|
| All Chirp 3 HD, current bank inside 1M free tier | 0.00 | 3.02 | **3.02** | −12.69 |
| All Chirp 3 HD, list price | 15.79 | 3.02 | **18.81** | +3.10 |
| WaveNet-E en + Chirp 3 HD hi/mr | 7.34 | 1.33 | **8.67** | −7.04 |
| Neural2-D en + Chirp 3 HD hi/mr | 11.24 | 1.33 | **12.57** | −3.14 |
| WaveNet-E en + Sarvam hi/mr | 6.15 | 1.33 | **7.48** | −8.23 |
| Neural2-D en + Sarvam hi/mr | 10.05 | 1.33 | **11.38** | −4.33 |
| Sarvam all | 12.69 | 3.02 | **15.71** | 0 |

At scale, the free tier stops mattering. For 1M lines (31.9M chars, measured
en/hi/mr split):

| Mix | 1M lines ₹ | vs current ₹78,978 |
|---|---:|---:|
| All Chirp 3 HD | 92,119 | +13,141 |
| WaveNet-E en + Chirp 3 HD hi/mr | 42,731 | −36,247 |
| Neural2-D en + Chirp 3 HD hi/mr | 62,340 | −16,638 |
| WaveNet-E en + Sarvam hi/mr | 36,753 | −42,225 |
| Sarvam all | 78,978 | 0 |

All-Chirp-3-HD crosses the current Sarvam price at roughly **159k lines per
month** because of the 1M-char free tier. Below that it is cheaper; above it,
it is more expensive.

The practical reading:

- The **cheap** Google path is WaveNet/Neural2, but that is the English you
  called barely passing.
- The **good** Google voices are Chirp 3 HD, but at ₹2,490/1M they are no
  cheaper than Sarvam once alignment is included.
- For Hindi and Marathi, Sarvam remains cheaper than Chirp 3 HD by about
  ₹0.56–₹0.63 per language on the bank. If Chirp 3 HD sounds clearly better,
  that is a small quality premium, not a cost saving.

## Current Sarvam baseline

| Language | Voice | TTS ₹ | Alignment ₹ | Total ₹ |
|---|---|---:|---:|---:|
| en | `ishita_enhi_companion` (`hi-IN`) | 7.83 | 1.69 | 9.52 |
| hi | `aparna_hi_customer` (`hi-IN`) | 2.58 | 0.69 | 3.27 |
| mr | `ishita_mr_conversational` (`mr-IN`) | 2.27 | 0.64 | 2.91 |

## Still to audition

- **Azure:** `en-IN-NeerjaNeural`, `hi-IN-SwaraNeural`, `mr-IN-AarohiNeural`.
  These are the cost-safe native voices and they return start + end via batch.
- **Cartesia:** Aarav, Kavita, Lavanya, Rahul (en-IN); Suresh, Anika (mr).
- **Smallest:** Meher, Rhea, Ahan (en/hi); Mrunal, Manasi, Ketaki, Tejaswini,
  Mandar, Tushar (mr). Marathi voices have no word events.
- **ElevenLabs:** Monika (en-IN), Devi/Sia (hi), Prajakta/Vinayak (mr,
  unverified nativity).
- **Polly:** Aditi (en-IN/hi), Kajal (neural en-IN/hi); no Marathi.

## Audition lines

English, Hinglish code-mix:

```text
Arre, decimals ko line up karo — point ke neeche point. Then add the numbers.
```

Hindi:

```text
आरव, दशमलव के बिंदु को ध्यान से देखो। तीन दशमलव पाँच और तीन दशमलव पाँच शून्य एक जैसे नहीं होते।
```

Marathi:

```text
आरव, दशांश चिन्हाकडे काळजीपूर्वक बघा. तीन दशांश पाच आणि तीन दशांश पाच शून्य सारखे नसतात.
```

Keep the same line and the same speed (test 1.0× and 1.2×) when comparing two
voices. Reject US/UK vowels in English, a wrong retroflex `ḍ`/`ṇ`, Marathi `ळ`
turning into `l`, clipped word endings, or Hinglish that sounds like two
speakers stitched together.
