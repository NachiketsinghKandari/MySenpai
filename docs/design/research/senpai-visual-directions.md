# Senpai visual directions: the warm teacher companion

Status: research draft, 9 Dec 2026. Branch `design/foundation`.
Scope: **the form of the existing 72px companion only.** The job, the seven states, the mic
contract, and the one-appearance rule stay as they are in `senpai-mascot-spec.md` and
`senpai-mascot-themes.md`.
Authority: `docs/design/foundation-brief.md` (Marigold & Ink), `interface-craft`, and the
product-owner direction quoted in the brief. This note records evidence and recommends a direction;
it does not overrule the contract.

---

## 0. Decision in one line

**Build the Kokeshi Sensei:** a paper-skinned, ink-drawn kokeshi with round glasses, a jade haori
collar, a gold collar pin, a small book, and a seal base with a brick stamp face. Japanese in form,
Indian in material, classroom in job.

It keeps the current companion's one useful strength — a single high-contrast mark that reads at
72px and changes state without a second control — and replaces the cold ink body with a warm object
that looks like it belongs on a child's desk.

The three concepts are:

1. **Kokeshi Sensei** — the calm craft doll. Recommended.
2. **Daruma Senpai** — the roly-poly goal doll. Streak-native, culturally riskiest.
3. **Haori Sparrow** — the paper bird in a teacher's jacket. Cutest, least teacherly.

---

## 1. What the first attempt got wrong

The ink blob was not badly drawn. It was **under-specified as a character**. At 72px it had a face
and a state system, but no silhouette, no teacher cue, and no relationship to the desk.

| Problem | What the child sees | Consequence | Fix |
|---|---|---|---|
| Generic silhouette | A drop, a stone, a bean | It cannot be named from the black shape alone | Give it a foot, a head shape, and a pair of glasses |
| 90% ink | A heavy dark mass | It reads cold, especially on warm paper | Paper/wood body; ink becomes the outline and features, not the fill |
| No teacher cue | A pet or a mascot | It does not answer "senpai" | Glasses, a collar, a book, a seal |
| No object relationship | Something floating | It does not belong to the classroom | It stands on a seal base, on the notebook, at the child's eye level |
| Only Indian cue is the tilak | A religious mark doing brand work | It carries the wrong kind of specificity | Move the Indian cue into the material: paper, marigold, brick stamp |

The current blob also has real strengths worth keeping: one-colour legibility, a face that survives
small sizes, a clear seven-state contract, and no second control. The new direction should not throw
those away. It should change the **body**, not the job.

### 1.1 The contract conflict, stated plainly

The stitch global says "no green, no owl or mascot"; the foundation brief says "no blobs, or
decorative illustration." `docs/design/research/mascot-mechanics.md` already recorded the exception:
the companion is allowed as a **functional mic control**, not a decorative character. That exception
is still the right frame.

This report pushes one step further than the current blob: it proposes a **recognisable object with
a face**, not an abstract mark. That is a real scope increase. The honest options are:

| Option | What changes | Verdict |
|---|---|---|
| A. Keep the blob, warm the palette only | Nothing structural | Safe, but it does not answer "senpai-esque" |
| B. A warm object with a face, no limbs at 72px, no outfit, one prop | One named character exception | **Recommended** |
| C. A full character with limbs, outfits, reactions, multiple appearances | A new brand surface and a contract rewrite | Reject |

Option B is the boundary: a **desk object that is alive**, not a mascot that follows the child
around. Remove the face and the mic still works; add the face and the state is easier to read. If the
face starts carrying the interaction, it has become a toy.

---

## 2. What "senpai" means, and why it changes the design

"Senpai" (先輩) is not "sensei" (先生). A senpai is someone in the **same group** who started
earlier: an upperclassman, a senior in a club, a colleague with more time. A sensei is a teacher or
master. The kanji make the difference concrete: 先 means "ahead," 輩 means "companions in the same
row." A senpai is a companion who is ahead, not a superior who is above.

That is a better fit for this product than "sensei" would be:

- The child is the protagonist; the companion is a step ahead, not an authority at the front of the
  class.
- The tone is encouragement without praise inflation: "I have been here before" rather than "I will
  judge you."
- It avoids the wise-old-master and foreign-expert tropes. A senpai is close to the child in age and
  status, not a towering sage.

Design consequences:

- **Small and desk-sized.** It sits beside the notebook, not on a lectern.
- **Eye level with the child.** Not looking down.
- **Still and patient.** It waits while the child thinks; it does not perform.
- **One step ahead, not over.** It holds a book, not a pointer. It wears a collar, not a robe.
- **No anime cues.** In English, "senpai" carries heavy anime/manga baggage ("notice me, senpai").
  Avoid sparkly eyes, blush, cat ears, school uniforms, and honorific catchphrases. The kokeshi is
  the visual opposite of anime: small, quiet, crafted.

The copy stays plain English: "Tap to answer," "Listening," "Checking your answer…," "Marking what
landed," "Senpai is reading." No Japanese words in the UI beyond the product name.

---

## 3. Research findings

### 3.1 Daruma: the goal doll

**Shape.** A hollow papier-mâché figure, usually red, with a round body that includes the head and
torso, no arms or legs, and a weighted base. The shape represents Bodhidharma seated in meditation;
the weighted base returns it upright, which is the "fall seven times, get up eight" idea
(*nana korobi ya oki*). Takasaki, Gunma, is the main production centre.

**Face.** The traditional face is stern, almost fierce. The eyebrows are stylised cranes and the
moustache/beard a turtle, both longevity symbols. Most are sold with blank eyes. The buyer paints one
eye when setting a goal, and the other when the goal is achieved. This is *meire* or *kaigan*,
"opening the eyes." The belly often carries a kanji wish: 福 (luck), 必勝 (certain victory), or a
specific goal.

**Colours.** Red is the traditional colour (protection, good fortune). Other colours are recent and
their meanings vary by maker: pink for love, yellow/gold for money, green for health or will, blue
for study or sports, black for business, purple for longevity, white for a fresh start. The colour
meanings are not canonical; the ritual is the constant.

**Why it fits a learning streak.** It is almost too good: a goal object that records a commitment,
sits in sight, and rewards completion by "opening" the second eye. The roly-poly base is a physical
metaphor for resilience. It is a better fit for a streak than for a teacher.

**Why it is risky as the mascot.**

- **Religious origin.** Daruma is Bodhidharma, a Zen patriarch. The doll is also a secular goal
  charm, but the figure is not a neutral cute object. Using it as a brand companion can trivialise a
  living religious reference.
- **The one-eye state.** A permanently one-eyed mascot reads as broken, winking, or injured. The
  ritual only works if the default is both eyes open and the one-eye state is a temporary goal state.
  That is more state logic than a 72px mic control should carry.
- **The stern face.** The traditional face is deliberately fierce. Softening it enough for a calm
  children's product makes it a generic red blob; keeping the face makes it un-warm.
- **The colour collision.** Brick `#B3402E` is both the traditional daruma red and the product's
  error/recording colour. A brick-bodied mascot can read as an error state.
- **The limb problem.** No arms means no book, no brush, no gesture without adding stub limbs that
  break the folk form.
- **The competition.** The streak already has a hero object. A second round, goal-shaped character
  competes with it.

**Verdict.** Use the daruma as a **streak-state motif** (a small roly-poly mark, a one-eye progress
indicator, a "goal set / goal met" animation), not as the companion. If the team wants a daruma
character, it should be a separate, opt-in sticker or celebration asset, not the mic.

Sources: [daruma.jp](https://www.daruma.jp/about.html),
[Visit Gunma](https://www.visit-gunma.jp/en/discover/stories-and-guides/takasaki-daruma-gunma-icon),
[Nippon.com](https://www.nippon.com/en/guide-to-japan/cs00034),
[Smithsonian Folklife](http://festival.si.edu/storied-objects/daruma),
[Japan Forward](https://japan-forward.com/theres-more-to-the-daruma-than-meets-the-eye).

### 3.2 Kokeshi: the wooden doll

**Shape.** A traditional Tohoku folk doll: a spherical head on a cylindrical body, no arms or legs,
turned on a lathe from cherry, dogwood, or similar wood. The head and body are often separate pieces;
the Naruko style has a fitted neck that squeaks when turned. There are 11–12 recognised regional
styles, each with its own shape, hair, and body pattern.

**Hair and face.** The hair is painted, not carved: a cap with a centre part, a fringe, side locks,
or a bun depending on the style. The face is a few thin painted lines — single-lid eyes, tiny red
lips, a small nose — and the expression is famously calm, patient, almost contemplative. The paint is
applied in one confident stroke; overworking it smudges.

**Palette and material.** Bare or warm-toned wood, with red, black, and sometimes yellow painted
floral motifs on the body. The wax finish gives a soft sheen. The material is the point: it is a
craft object, not a plastic toy.

**Why it fits.** Kokeshi is the closest folk form to "a small, calm teacher who sits on the desk."
It is:

- **Crafted, not cartoonish.** The wood body gives warmth that an ink blob cannot.
- **Quiet.** The face is minimal and still; it does not demand attention.
- **Teacherly by proportion.** A large head and a vertical body read as a figure, not a pet.
- **Buildable.** A circle, a tapered cylinder, a hair cap, and two glasses rings. It survives 72px.
- **Culturally safer than the daruma.** It is primarily a secular folk craft today (with folkloric
  associations around children's health), not a religious icon. It is also clearly a *doll*, so a
  simplified version reads as an homage, not a counterfeit ritual object.

**Risks.** A simplified kokeshi can read as a souvenir, a chess pawn, or a girl doll. The hair and
collar have to do the teacher work; the body alone will not. And the form is specific to Tohoku
craft; call it "kokeshi-inspired," credit the tradition, and do not sell it as an authentic kokeshi.

Sources: [Highlighting Japan (Government of Japan)](https://www.gov-online.go.jp/eng/publicity/book/hlj/html/202203/202203_04_en.html),
[Nippon.com](https://www.nippon.com/en/guide-to-japan/gu900137/),
[Japan House London](https://www.japanhouselondon.uk/read-and-watch/kokeshi),
[Dolls Museum Kanazawa](https://www.dollsmuseum.jp/en/gallery/kokeshi-traditional-wooden-dolls).

### 3.3 Sensei archetypes: what reads teacherly without a costume

The request names five cues: round glasses, haori collar, topknot, brush, book. They are not equal.
Some are teacherly; some are costume.

| Cue | Read | Keep? | Why |
|---|---|---|---|
| **Round glasses** | Scholar, reader, slightly bookish | **Yes** | The cheapest, most portable teacher cue. Two rings and a bridge read at 32px. |
| **Haori collar** | Formal layering, a jacket over a garment | **Yes, as a V** | A single V-neck line suggests the garment without the kimono, obi, or sleeves. The full haori is a costume; the collar is a shape. |
| **Topknot** | Samurai, Edo-period, martial | **No** | It is not a teacher cue in modern Japan. It reads as a samurai costume and adds a historical/class signal the product does not want. |
| **Brush** | Calligraphy, ink, art teacher, master | **Optional** | Warm and Japanese, but it can read as a calligraphy master rather than a school teacher. Use it at 96px+, not as the 72px prop. |
| **Book** | Knowledge, study, a teacher's desk | **Yes** | Universal, warm, and legible as a simple shape. Better than a pointer or a ruler. |
| **Chalk** | Classroom, blackboard, Indian school | **Optional** | A strong Indian classroom cue, but it is small at 72px. Use it as a secondary prop or a perch detail. |
| **Pointer** | Lecturer, discipline | **No** | It reads as a stick or a wand, and it adds an authority gesture the senpai frame is trying to avoid. |
| **Red pen** | Marking, correction | **No, as a prop** | Brick is the error colour. A red pen in the mascot's hand would collide with the error state. |

Modern Japanese teachers wear business attire, not kimono. The hakama and haori are ceremonial or
formal, not everyday classroom dress. A mascot in full traditional dress would be wearing a
**ceremony costume**, not a teacher's uniform. The abstraction is the point: *the collar shape, the
glasses, the book.* Not the full garment.

Sources: [Japan Talk: hakama and sensei](https://www.japan-talk.com/jt/new/hakama),
[JIMMYESL: Japanese teacher dress code](https://jimmyesl.com/japanese-teacher-dress-code),
[Nippon.com: hakama](https://www.nippon.com/en/guide-to-japan/cs00071).

### 3.4 Cute mascot craft at 72px

The mascot-design literature converges on a small set of tests. They matter more than style.

| Test | What it means | What it forces here |
|---|---|---|
| **Silhouette** | Fill the character with solid black. Can you name it? | The base, head shape, hair, and glasses must carry identity without colour. |
| **Two facial elements** | At small sizes, only two features survive. Pick them. | Glasses + eyes. The mouth and brows are optional. |
| **Monochrome** | The mark must work in one ink colour. | Gold and jade are accents, never load-bearing. |
| **Head crop** | The head alone must work as a 32px avatar/favicon. | The glasses and hair must frame the face, not float on a body. |
| **Three sizes** | Test at 32, 72, and 200px. | Drop the book, collar, and mouth at 32px; add the brush at 120px. |
| **One line weight** | A mix of hairlines and heavy strokes reads as vector clip art. | One 2px ink stroke at 72px; no 0.75px detail. |
| **Limited palette** | 3–4 colours, one accent. | Paper, ink, jade, brick; gold as a 2px accent. |
| **One prop** | A second prop becomes noise. | Book at 72px; brush only at 96px+. |
| **One idle loop** | Constant motion reads as a loader, not a presence. | One 4s breath; blink every 5–7s; nothing else. |

Two lessons from the references are especially useful:

- **Miffy** proves that a thick, slightly hand-drawn outline, dot eyes, and a tiny mouth can carry
  enormous warmth with almost no detail. The line is not mechanical; it has a "heartbeat." The
  kokeshi should borrow that line quality, not Miffy's rabbit shape.
- **The mascot-as-logomark argument** says a separate "simplified small version" tends to drift into a
  cousin of the character. The small version should be the same character with fewer elements. That
  is why the glasses and hair must be the identity, not the book.

The recurring formula for warmth is **a low-saturation body with an ink line and one accent**: Miffy's
white body and black brush line; a kokeshi's wood body with black hair and a red flower; a paper
notebook with a red stamp. The current blob inverts the formula — an ink body with paper cut-outs —
which is exactly why it reads cold. The new character should be a warm body *drawn on*, not a dark
body *cut out*.

One direct precedent for the cue set is the **Kanji Sensei** avatar: a hand-drawn owl in a haori with
round glasses and a brush, generated from plain shapes and legible at avatar size. It proves the
combination works; it also shows why the owl is the crowded choice. The kokeshi takes the cues without
the owl.

At 72px, the practical numbers:

| Element | 72px target | 32px target |
|---|---|---|
| Character height | 58–60px in a 72px box | 28–30px in a 32px box |
| Ink stroke | 2px | 1.6–2px |
| Face width | 28–30px | 18–20px |
| Glasses lens | 7–8px | 5px |
| Eye dot | 2.5–3px | 2px |
| Minimum gap | 3px | 2px |
| Mouth | 4px line | Drop |
| Brows | 5px strokes | Drop or merge with frames |
| Prop | 10×8px book | Drop |

Sources: [Mascotti: mascot as logomark](https://mascotti.studio/blog/your-mascot-has-to-work-as-a-logomark-too),
[Cummings Design: brand mascot design](https://www.cummingsdesign.com/brand-mascot-design/),
[DesignExpert: mascot logo design](https://designexpert.ai/blog/mascot-logo-design/),
[SVGApp: simple geometric mascots](https://svgapp.ai/blog/simple-geometric-mascot-design),
[Miffy official: Dick Bruna's style](https://www.miffy.com/his-books),
[It's Nice That: Miffy](https://www.itsnicethat.com/features/dick-bruna-bruce-ingman-miffy-illustration-151020).

### 3.5 Cultural sensitivity: how to borrow a mentor, not a costume

The risk is not "using Japanese things." The risk is using them as **decoration without meaning**,
or turning a person into a costume. The test is simple: *is this a form with a reason, or a mood with
a prop?*

**Principles**

1. **Form, not costume.** A kokeshi proportion, a haori collar line, and a pair of round glasses are
   forms. A kimono, obi, geta, topknot, and katana are a costume. Use the first set; refuse the
   second.
2. **Material, not motif.** The Indian classroom is already in the product: paper, ink, chalk, slate,
   notebook, red pen, marigold, seal. Do not paste in mandalas, rangoli, auto-rickshaws, or "exotic
   India" to balance the Japanese cue. Let the material do the work.
3. **Peer, not master.** A senpai is close to the child, not a wise old master. No beard, no stern
   brow, no raised finger, no lectern. Small, desk-sized, eye level.
4. **No sacred symbols as decoration.** Daruma is Bodhidharma; torii is a Shinto boundary; a hanko is
   a personal seal. If you use one, use it with its meaning, not as a pattern. The daruma is the
   clearest example of a symbol that is too heavy for a cute mascot.
5. **No kanji as texture.** No random kanji, no "sensei" written on the body, no fake Japanese
   lettering. If a mark is needed, use the product's own seal or an abstract stamp. If kanji is
   genuinely needed, have a Japanese speaker write it and explain it.
6. **Do not mix costumes.** No kimono + saree, no samurai + turban, no "East meets West" fusion
   outfit. The blend is in the material and the form, not the wardrobe.
7. **Do not make the Indian context decorative either.** The classroom is the context, not the
   decoration. Names, languages, chapters, slates, notebooks, and teacher instructions carry it.
8. **Credit and consult.** If the character is closely modelled on kokeshi, say so in the design
   notes. Ask a Japanese illustrator/craftsperson to review the form, and an Indian teacher/child
   panel to review the classroom read. One review is not a permission slip, but it catches the
   obvious errors.

**What to avoid, specifically**

- Geisha, maiko, samurai, ninja, ronin, "Oriental" fonts, rising-sun/imperial flag imagery, torii
  gates, cherry-blossom confetti, and "Japan" as a mood.
- A human child or teacher in traditional dress. The moment the mascot is a person, the product has
  to answer "which Japanese person?" — and the detail collapses into stereotype at 72px.
- A tilak on a Japanese-inspired character unless it is a deliberate, consulted syncretism. A tilak
  is a lived religious/cultural mark for many Indians; it is not a neutral brand dot. The safer
  Indian cue is the material: paper, marigold, brick stamp, slate.
- The "wise old master" voice: fortune-cookie aphorisms, "young one," bowing, or broken English.
  The copy stays plain and modern.

**The Indian–Japanese bridge that is real, and the one that is not**

Japanese tradition often traces Bodhidharma to India (the historiography is uncertain; some accounts
place him in Central Asia). That is a genuine historical bridge, and it is tempting to use it to
justify a daruma mascot. Do not. A shared origin does not make a religious figure a brand toy. The
better bridge is **craft**: wood, paper, ink, a brush, a seal, a teacher's collar. Those are forms
both classroom cultures understand without a history lesson.

**The strongest blend** is therefore:

> **Japanese in form, Indian in material, classroom in job.**

A paper-and-wood kokeshi, drawn in ink, wearing a haori collar line and round glasses, holding a
book, standing on a seal with a brick stamp face. The paper is the child's notebook; the seal is the
teacher's stamp; the marigold is the action colour. Nothing is wearing a costume. The seal base is an
abstract stamp, not a hanko with a name or kanji: it means "marked/landed," not a personal signature.

Sources: [CNN: kimono and cultural appropriation](https://www.cnn.com/style/article/kimono-fashion-history-cultural-appropriation),
[Densho: my kimono is not your couture](https://densho.org/catalyst/my-kimono-is-not-your-couture),
[It's Nice That: "Broken Japanese"](https://www.itsnicethat.com/features/broken-japanese-opinion-part-three-creative-industry-240222),
[Real Japanese Gardens: torii as a design element](https://japanesegardens.jp/garden-element-the-torii-%E9%B3%A5%E5%B1%85),
[Senpai vs sensei](https://japaneserituals.com/senpai/).

---

## 4. Three concepts

All three use the requested palette:

| Role | Value | Notes |
|---|---|---|
| Paper | `#EFE5D2` | The character's body; in the foundation tokens this is `paper deep`, while the page ground is `#F6EFDF`. |
| Surface | `#FFFDF7` | Face, book pages, eye whites. |
| Ink | `#1C1B18` | Outline, hair, glasses, features. Never pure black. |
| Gold | `#F2B134` | One accent only: collar pin, page edge, or beak. |
| Jade | `#2F6B4F` | Collar, haori, progress. |
| Brick | `#B3402E` | Stamp face, recording/error. |
| Optional accent | **None recommended** | If forced, a muted chalk blue `#6F8B93` for a slate/book prop only, never the character. |

The palette is already enough. Adding a seventh hue would break the "one accent, one meaning" rule
and the foundation's "no new hue" constraint.

### 4.1 Concept 1 — Kokeshi Sensei (The Desk Senpai)

**One line.** A palm-sized kokeshi of paper and wood, with ink round glasses, a jade haori collar,
a gold collar pin, and a small book; it stands on a seal with a brick stamp face.

| Field | Specification |
|---|---|
| **Silhouette** | A 3:5 head-to-body doll: large round head (r 18 at 72px), tapered cylindrical body, no legs, square seal base (20×8). Hair is a solid ink cap with a centre part and two short side locks. Glasses are two ink rings (7–8px) that extend slightly past the face. A small book (10×8) sits against the lower right body; at 120px a 4px stub hand holds it, at 72px it can lean against the body. The black shape should read as "a post with a round head, two rings, and a square foot." |
| **Face** | Surface `#FFFDF7` oval inset 2px from the head. Two ink dot eyes (3px), set low and wide (10px apart). Two 5px ink brows above the frames, angled up 5° at the outer edge. A 4px ink smile (1.5px stroke) centred. No nose at 72px, no blush, no eyelashes, no teeth. The glasses sit *around* the eyes, not over them. |
| **Palette** | Body paper `#EFE5D2`; face surface `#FFFDF7`; hair, outline, frames, eyes, brows, mouth ink `#1C1B18`; collar jade `#2F6B4F`; seal base paper with a 3px brick stamp face `#B3402E`; one gold accent: a 3px collar pin at the V (`#F2B134`, gold on jade 3.3:1). The glasses bridge is ink, not gold. No new accent. The pin is on jade, not paper; gold as a line on paper is 1.86:1 and is never used alone. |
| **Prop** | A small book, leaned against the body at 72px and held by a stub hand at 120px. At 96px+ a brush can replace it, tucked behind the ear; at 72px the book is warmer and more legible. The prop is removable: the glasses + collar still say "teacher." |
| **Idle motion** | A 4s breath: scale 1 → 1.015 from the base; the book rises 1px; a 1px surface glint crosses the left lens at the top of the cycle. A 120ms blink every 5–7s. No bob, no float, no sway; the base stays planted. On state change, a 2px dip and settle (the stamp), 220ms. On completion, one stamp and a brick mark. |
| **Biggest risk** | It reads as a souvenir doll or a chess pawn, not a teacher. The glasses, collar, and book must do the teacher work; if the book is removed at 72px, the collar and glasses must carry it. It can also read as a girl doll because of the rounded hair and soft face; keep the hair short and the collar flat, and avoid ribbons, buns, and floral patterns. The hybrid is invented: call it "kokeshi-inspired," not authentic. |
| **Build notes** | ~18 SVG shapes; `viewBox="0 0 72 72"`; 60px tall; 2px ink stroke; 3px minimum gap. At 72px keep base, body, head, hair, glasses, eyes, collar, book; drop brows/mouth/pin if crowded. At 32px keep base, head, hair, glasses; drop body detail, book, collar, pin, brows, mouth. One-colour test: hair, glasses, and base still read in solid ink. |

**Why it works.** It is the only concept that is teacherly **by silhouette**, not by prop. The
glasses + hair + collar read before the book. The square base gives it a foot, a stamp, and a reason
to sit on the desk. The paper body is warm; the ink is the drawing, not the mass.

### 4.2 Concept 2 — Daruma Senpai (The Goal Doll)

**One line.** A softened daruma the size of a plum, brick-red with a paper face, one eye filled and
one waiting, a gold flame on its belly, and a brush in its stub arm.

| Field | Specification |
|---|---|
| **Silhouette** | An egg/pear 44×52, flat base 28, no neck, two 6px stub arms folded over the belly; the top of the head is slightly flattened. The most distinct silhouette of the three: a round, weighted, armless body. At 72px it reads as a roly-poly, not a blob, because of the flat base and folded arms. |
| **Face** | A surface `#FFFDF7` face patch, 28×24, rounded; the brick body is the frame. Two ink dot eyes (4px, 11px apart), one of which can become a 3px ring in the "goal set" state. Two soft 5px brow arcs (no crane/turtle detail at 72px). A 4px ink line mouth, slight smile. No beard or moustache (costume + noise). No blush. |
| **Palette** | Body brick `#B3402E`; face surface `#FFFDF7`; features ink `#1C1B18`; belly flame gold `#F2B134`; scarf/collar jade `#2F6B4F`. No new accent. The brick body collides with the product's error/recording colour; see risk. |
| **Prop** | A small brush in the right stub arm; the left arm rests on the belly. At 72px, a 3px ink/wood handle + 3px ink tip. The belly flame is the one gold element, not a diya; do not add a second gold prop. |
| **Idle motion** | A 2.8s rock: rotate 3° left, 3° right, settle. A blink every 5s. In the goal state, the hollow eye pulses once when set, then stays still. On completion, a small wobble and the second eye fills with gold. No spin, no bounce. Reduced motion: no rock; the eye state changes instantly. |
| **Biggest risk** | Cultural/religious: Daruma is Bodhidharma, a Zen patriarch; the doll is a goal charm, not a teacher. Using it as a cute companion risks trivialising a religious figure, and the one-eye ritual can read as a gimmick. Semantic: brick body + brick error role = confusion. Functional: no neck/limbs; the face is small; the stern traditional face fights "warm." Product: it competes with the streak and the seal as a second round hero object. |
| **Build notes** | ~16 SVG shapes. The one-eye state must be a state, never the default. The default must have both eyes filled. If the body stays brick, never put a brick ring or badge on it; use ink rings and shape changes. |

**Why it is not the recommendation.** It is the most *Japanese folk* and the most *streak-native*, but
it is not a teacher. It is a goal object with a face. The religious weight, the colour collision, and
the one-eye state logic make it a better motif than a mascot.

### 4.3 Concept 3 — Haori Sparrow (The Chalk Sparrow)

**One line.** A paper-colored house sparrow in a jade haori, round ink glasses, a gold beak, and a
stub of chalk under one wing; it perches on the corner of the notebook.

| Field | Specification |
|---|---|
| **Silhouette** | A round body 38×34, a head 22, a tail 14, two wing shapes. The haori is a jade V over the back with a 2px ink keyline. The tail is the distinctive silhouette feature: at 72px it reads as a bird, not a blob. Glasses are two 7px ink rings with an ink bridge (not gold). The beak is a 5px gold triangle below the glasses. Two 2px ink feet on a notebook edge; no legs/arms beyond the wings. |
| **Face** | Two ink dot eyes behind the glasses; no mouth (the beak is the mouth). Two 4px ink brows above the glasses, optional at 72px. One gold feature per face: the beak. If the glasses bridge is also gold, the face has two gold shapes competing; use ink for the bridge. No blush, no eyelashes. |
| **Palette** | Body paper `#EFE5D2`; belly surface `#FFFDF7`; features ink `#1C1B18`; haori jade `#2F6B4F`; beak gold `#F2B134`; book cover brick `#B3402E`. No new accent. The jade haori is the largest colour area after the paper body; the gold beak is the smallest. The chalk is surface-white, not gold: the beak is the only gold. |
| **Prop** | A stub of surface-white chalk with an ink keyline under the left wing, or a small brick book. The chalk is more classroom-native but may disappear at 72px; the book is the safer default at 72px, the chalk at 96px+. The perch is a 2px notebook edge, not a branch: it places the bird in the classroom, not a tree. |
| **Idle motion** | A 5s cycle: a 1px body bob, a 2° head tilt at the start of listening, a tail flick every 8s, a blink every 6s. No hop, no wing flap; the bird is calm, not cartoonish. On completion, a small head bob and a chalk mark; no flight. |
| **Biggest risk** | "Bird in a haori" is a known Japanese illustration trope and can read as a souvenir/costume, not a teacher. The glasses + book have to do the teacher work; the haori is the cultural cue. It is the cutest but least teacherly; it may read as a pet, not a senpai. The bird can drift into a generic cute mascot (Duolingo owl, Finch) and lose the calm-teacher distinction. At 72px, the beak + glasses + tail compete for the same small face; the face can get crowded. |
| **Build notes** | ~20 SVG shapes. The tail is load-bearing; do not remove it at 72px. At 32px, keep the head, glasses, beak, and tail; drop the haori detail and the book. |

**Why it is not the recommendation.** It is the warmest and the easiest to love, but it is a **pet**
before it is a **teacher**. The senpai idea is about a slightly older companion; a sparrow is a
sidekick. Keep it as a celebration sticker or a seasonal variant, not the core.

---

## 5. Comparison

Scores are design judgments (1–5), not measurements.

| Concept | Cute | Teacherly | Calm | Buildable at 72px | Cultural risk | Fit with product | Verdict |
|---|---|---|---|---|---|---|---|
| **1. Kokeshi Sensei** | 4 | **5** | **5** | **5** | Low–medium | **5** | **Recommend** |
| 2. Daruma Senpai | **5** | 2 | 3 | 4 | **High** | 3 | Streak motif only |
| 3. Haori Sparrow | **5** | 3 | 4 | 4 | Low–medium | 3 | Sticker / celebration |

The kokeshi wins on the two axes that matter most here: **teacherly** and **calm**. It is not the
cutest of the three, but "cute" is the easy part; a warm paper body and a small smile get most of the
way there. The daruma is cuter but not a teacher; the sparrow is cuter but a pet.

---

## 6. Recommendation: build the Kokeshi Sensei

**Concept 1, refined with the seal base (the "Seal Kokeshi").** Keep the current companion's job and
seven states; change the body from an ink blob to a paper/wood kokeshi with an ink contour. The
square seal base is the one new shape that makes it belong to this product rather than a souvenir: it
is the teacher's stamp, the product's existing mark, and the character's foot.

### 6.1 Why this is the best balance

- **Cute** without being childish: large head, small features, a book, a calm smile. No blush, no
  sparkles, no anime eyes.
- **Teacherly by silhouette**: glasses + hair + collar read before the prop. It is the concept that
  most clearly survives the "remove the book" test.
- **Calm**: a weighted, vertical object; the idle is a breath, not a bounce. It sits, it waits, it
  listens.
- **Buildable**: three core shapes (square base, tapered body, round head) + three identity marks
  (glasses, hair, collar); ~18 SVG shapes; works in one ink colour; the face drops to two elements at
  32px.
- **Culturally safer**: a secular folk craft, no religious figure, no one-eye ritual, no costume.
- **Product-native**: paper, ink, seal, stamp, classroom. It belongs on the desk, not in a souvenir
  shop.
- **Solves the cold-blob problem**: the body is warm paper/wood; the ink is the outline and features,
  not the mass.

### 6.2 What to keep from the current mascot

- The 72px mic-control job and the seven states.
- The one-appearance rule: no second character, no speech, no XP, no second celebration.
- The state ring/badge logic, if the new body uses it; the ring is the voice, not a button.
- The gold accent as identity, never as the action fill.
- The reduced-motion and accessibility contract: `aria-hidden` SVG, labelled button, 44px target,
  live-region state copy.

### 6.3 What to change

| Current | New |
|---|---|
| Ink blob body | Paper/wood kokeshi body with a 2px ink contour |
| Paper eye ovals on ink | Ink features on a surface face; glasses are the load-bearing feature |
| Pencil prop | Book at 72px; brush at 96px+ |
| No base | Seal base with a brick stamp face |
| Marigold tilak | Remove for the default; optional 3px gold dot only after testing |
| Breathe + blink + bob | Breathe + blink; no bob/float |
| Dark-on-light canonical | Paper body with ink contour; the focus variant becomes a paper body on ink (no inverse face) |

### 6.4 The state map

| State | Face | Prop / base | Ring | Motion |
|---|---|---|---|---|
| **Idle** | Eyes open, small smile | Book at rest | None | 4s breath; blink 5–7s |
| **Listening** | Eyes widen 1px; mouth small oval | Book lowers 1px | Brick | No bounce; 1.2s opacity pulse on the ring only |
| **Checking** | Pupils up; mouth flat | Three ink dots orbit the head | None | 2.6s orbit, outside the body |
| **Grading** | Eyes down; small smile | Jade tick draws on the book | None | Tick 180ms; no loop |
| **Speaking** | Mouth open; page line | Book page flutters 1px | Jade | Ring static; no pulse |
| **Mic off** | Closed arc eyes; flat mouth | Book closed; brick slash at the base | Brick | None |
| **Error** | Brows tilt; small frown | Broken brick ring | Brick | None; no shake |
| **Completion** | Eyes open; smile | Seal stamps once; brick mark | None | 240ms stamp, then still |

The state logic stays truthful: the tick appears only when a point has actually landed; the ring is
the reading voice, not a control; the base stamp is not a button.

### 6.5 The 72px build spec

| Part | Geometry at 72px | Notes |
|---|---|---|
| **Seal base** | Rounded rect 20×8 at (26,58), r 2 | Paper fill, 2px ink keyline, 3px brick bottom edge. The foot and the stamp pad. |
| **Body** | Tapered path from (24,42) to (48,42) to (44,58) to (28,58) | Paper fill, 2px ink contour. |
| **Collar** | Jade V from (30,42) to (36,48) to (42,42) | 2px ink keyline; one lapel overlaps the other by 1px. |
| **Collar pin** | 3px gold dot at (36,46) | Gold on jade 3.3:1; the only gold at 72px. Drop at 32px. |
| **Head** | Circle r 18 at (36,24) | Paper fill; surface face inset 2px. |
| **Hair** | Solid ink cap over the top half, centre part, two side locks to y 38 | The second identity shape after the glasses. |
| **Glasses** | Two r 7 circles at (28,26) and (44,26); 2px ink frames; 2px ink bridge | Ink frames and bridge; no gold on the glasses. |
| **Eyes** | Two r 2 ink dots at (28,27) and (44,27) | 3px gap from the frame at the closest point. |
| **Brows** | 5px ink strokes at (26,18) and (46,18), 5° up at the outer edge | Drop at 32px. |
| **Mouth** | 4px ink curve at (36,34), 1.5px | Drop at 32px. |
| **Book** | 10×8 rounded rect at (42,46), 2px ink outline, surface pages | Drop at 32px; optional at 72px if crowded. |
| **Hand** | 4px paper circle at (42,50), 1.5px ink | At 120px only; the 72px book leans against the body. |
| **Clear space** | 6px inside the 72px box | The character is 60px tall (y 6–66). |

At 32px: keep the base, head, hair, glasses, and eyes. Drop the body detail, book, collar, pin, brows,
and mouth. At 120px: add the brush option (replacing the book), the book page lines, and one 1px
paper-deep wood-grain line (not a texture).

### 6.6 Colour and contrast

Measured with WCAG relative luminance:

| Pair | Ratio | Use |
|---|---|---|
| Ink `#1C1B18` on paper `#EFE5D2` | 13.8:1 | Outline, hair, features |
| Ink on surface `#FFFDF7` | 16.9:1 | Face features |
| Jade `#2F6B4F` on paper | 5.5:1 | Collar, ring (text-safe) |
| Brick `#B3402E` on paper | 5.0:1 | Stamp pad, stamp mark |
| Gold `#F2B134` on ink | 9.1:1 | Accent on an ink ground |
| Gold on jade | 3.3:1 | Collar pin (non-text) |
| **Gold on paper** | **1.86:1** | **Never the only line** |
| Jade on ink | 2.74:1 | Needs a paper halo, or switch to paper |
| Brick on ink | 3.03:1 | Non-text only |

Rules:

- The body is paper; the silhouette is ink. A paper body without an ink contour disappears on the
  paper page (1.07:1). The outline is the character.
- Gold is one accent, not a line system. The glasses frames and bridge are ink; the collar pin is
  gold. On the book, use an ink rule, not a gold edge, at 72px.
- Brick is the stamp pad and the error/recording role. The base is mostly paper/ink with a 3px brick
  edge, not a solid brick block; the listening/error ring sits outside it, and the shape difference
  (ring vs square) plus the label carry the state.
- The jade collar is the only jade body area. Do not also make the book jade; that is two jade
  objects competing.
- One-colour test: fill the character with ink. The hair, glasses, collar V, and square base must
  still read. The gold pin is decorative; if it is the only thing that reads, the design has failed.

### 6.7 Motion

- One idle loop: 4s breath, 1.5% scale, origin bottom centre; blink 120ms every 5–7s.
- One state transition: 220ms ease-out; no spring, no bounce.
- Completion: one 240ms stamp; no confetti, no spin, no glow.
- `prefers-reduced-motion: reduce`: no breath, no blink, no orbit; the state geometry and labels
  remain.
- Do not animate the book or the glasses separately in idle. That reads as fidgeting.
- The book is a prop; it has no hit area and never opens a panel. The only target is the 44px mic
  button. The mascot is the mic control; the gold action is elsewhere. The mascot never becomes a
  second primary action.

### 6.8 What to test with children and teachers

1. **Silhouette test.** Show the solid black shape at 72px. Ask: "What is this?" Desired: a small
   teacher/doll/senpai. Undesired: a chess piece, a souvenir, a blob.
2. **Remove-the-book test.** Show the face and collar without the book. Does it still read teacherly?
   If not, the glasses/collar are too weak.
3. **Paper-page test.** Place it on `#F6EFDF` and `#EFE5D2`. Does the ink contour hold? Does the
   brick stamp face separate?
4. **32px test.** Do the glasses + hair + base read? If not, simplify.
5. **Child interview.** "Who is this? Is it a teacher, a senior student, a doll, a toy?" Desired: a
   senior/didi/teacher doll, not "a Japanese doll." Listen for "souvenir" and "costume."
6. **Teacher interview.** "Does this feel respectful? Does it feel like a costume? Would you put it on
   a report card?" The seal/stamp should help here.
7. **Daruma test (separate).** "Does this feel religious? Does the one eye feel like a wink or an
   error?" If yes, keep it as a motif, not the mascot.
8. **Tilak test.** Show the gold-dot variant and the no-dot variant to Indian children and teachers.
   Do not assume the tilak reads as inclusive; it may read as religious.

### 6.9 Open decisions

1. **Gold forehead dot or no dot?** Recommend no dot for the default; the gold collar pin carries the
   accent. If the character reads as too Japanese in testing, add a 3px gold dot above the brows as a
   quiet echo of the tilak — but only after consulting Indian teachers and children.
2. **Book held by a hand, or leaning against the body?** Recommend the lean at 72px (more
   kokeshi-pure, fewer shapes), the hand at 120px.
3. **Does the seal base stamp in the UI?** Recommend only a shape in the dock; the completion stamp
   is a separate DOM element, not the mascot's job.
4. **Is the character called "Senpai"?** Yes. The reading voice uses the same name. Do not introduce a second
   name or a Japanese personal name.
5. **Does the focus variant survive?** A paper body on ink works (13.8:1). The face stays ink on
   surface; do not invert the face. The focus variant is a placement, not a theme.

---

## 7. What to avoid

### The three that matter most

1. **Do not make the daruma the default mascot.** It is a religious figure with a one-eye goal
   ritual, its brick body collides with the error colour, and it is a goal object, not a teacher. Use
   it as a streak-state motif at most.
2. **Do not dress the character as a Japanese person.** No kimono, obi, geta, topknot, katana,
   geisha makeup, or kanji as decoration. A collar line, round glasses, and a book are enough; the
   full costume turns a mentor into a stereotype.
3. **Do not let it become a toy or a second tutor.** No speech, no XP, no celebration loop, no second
   appearance, no second primary action. It is the 72px mic control with a face, not a character that
   follows the child around.

### The craft traps

- A paper body without an ink contour: it disappears on the paper page (1.07:1).
- Gold as the only line on paper: 1.86:1. Use ink keylines; gold is an accent.
- A brick body (daruma) with a brick error ring: two meanings collide.
- Three gold elements on one 72px character: the pin, the book edge, and a third detail. Pick one.
- A topknot, a beard, or a pointer: samurai/master/authority cues, not senpai cues.
- A second prop: the book and the brush together become noise.
- An idle bob, float, or wiggle: it reads as a loader. One breath, one blink.
- A human character: at 72px it collapses into a stereotype, and it forces representation choices the
  product does not need to make.
- A generic "Japanese" mood: cherry blossoms, torii, rising sun, "Oriental" type. These are tourism,
  not teaching.

---

## 8. Sources

**Daruma**

- [What is a daruma doll? — daruma.jp](https://www.daruma.jp/about.html)
- [Takasaki Daruma — Visit Gunma](https://www.visit-gunma.jp/en/discover/stories-and-guides/takasaki-daruma-gunma-icon)
- [Daruma: Japan's Lucky Round Dolls — Nippon.com](https://www.nippon.com/en/guide-to-japan/cs00034)
- [Daruma — Smithsonian Folklife Festival](http://festival.si.edu/storied-objects/daruma)
- [There's More to the Daruma Than Meets the Eye — Japan Forward](https://japan-forward.com/theres-more-to-the-daruma-than-meets-the-eye)

**Kokeshi**

- [The Kokeshi Dolls of Tohoku — Highlighting Japan](https://www.gov-online.go.jp/eng/publicity/book/hlj/html/202203/202203_04_en.html)
- [Kokeshi Dolls Enjoy Surge of Renewed Interest — Nippon.com](https://www.nippon.com/en/guide-to-japan/gu900137/)
- [Kokeshi — Japan House London](https://www.japanhouselondon.uk/read-and-watch/kokeshi)
- [Kokeshi — Dolls Museum Kanazawa](https://www.dollsmuseum.jp/en/gallery/kokeshi-traditional-wooden-dolls)

**Sensei, dress, and the teacher archetype**

- [10 Reasons To Wear a Hakama — Japan Talk](https://www.japan-talk.com/jt/new/hakama)
- [Japanese Teacher Dress Code — JIMMYESL](https://jimmyesl.com/japanese-teacher-dress-code)
- [Hakama — Nippon.com](https://www.nippon.com/en/guide-to-japan/cs00071)

**Mascot craft and small-size legibility**

- [Your mascot has to work as a logomark too — Mascotti](https://mascotti.studio/blog/your-mascot-has-to-work-as-a-logomark-too)
- [Brand Mascot Design — Cummings Design](https://www.cummingsdesign.com/brand-mascot-design/)
- [Mascot Logo Design — DesignExpert](https://designexpert.ai/blog/mascot-logo-design/)
- [Simple Geometric Mascot Design for Apps — SVGApp](https://svgapp.ai/blog/simple-geometric-mascot-design)
- [Dick Bruna's books and style — Miffy official](https://www.miffy.com/his-books)
- [The everlasting charm of Miffy — It's Nice That](https://www.itsnicethat.com/features/dick-bruna-bruce-ingman-miffy-illustration-151020)
- [Kanji Sensei avatar: an owl in a haori with round glasses and a brush](https://kanjilibrary.com/avatar)

**Cultural sensitivity**

- [What the kimono tells us about cultural appropriation — CNN](https://www.cnn.com/style/article/kimono-fashion-history-cultural-appropriation)
- [My Kimono is Not Your Couture — Densho](https://densho.org/catalyst/my-kimono-is-not-your-couture)
- [Broken Japanese: why even a "respectful" homage can be problematic — It's Nice That](https://www.itsnicethat.com/features/broken-japanese-opinion-part-three-creative-industry-240222)
- [The Torii — Real Japanese Gardens](https://japanesegardens.jp/garden-element-the-torii-%E9%B3%A5%E5%B1%85)
- [Senpai vs sensei — Japanese Rituals](https://japaneserituals.com/senpai/)

**Product context**

- `docs/design/foundation-brief.md` — Marigold & Ink, the Indian classroom, no blobs/mascots.
- `docs/design/research/senpai-mascot-spec.md` — the current 72px ink blob, seven states, motion.
- `docs/design/research/senpai-mascot-themes.md` — the light/dark variants, contrast measurements.
- `docs/design/research/mascot-mechanics.md` — the functional-control boundary, the toy trap.

---

## Appendix A: The recommended character in one paragraph

A small kokeshi the height of a thumb: a paper-colored body with a 2px ink contour, a round head,
a short ink crop with a centre part, two round ink glasses, a gold collar pin, a jade haori collar, a
small book against its side, and a seal with a brick stamp face for a foot. It stands on the notebook
at the child's eye level. It breathes once every four seconds and blinks every five to seven. When
the child speaks, its eyes widen and a brick ring marks the live mic; when the answer is checked, its
pupils lift and three dots orbit; when a point lands, a jade tick draws on the book; when it reads
back, a jade ring marks the voice. It never speaks, never celebrates, never leaves the dock. It is a
stamp, a book, a pair of glasses, and a patient face: the smallest possible teacher.

## Appendix B: One-sentence rejections

- **Daruma as the mascot:** a sacred goal doll cannot be a neutral teacher, and its red is the error
  colour.
- **Haori sparrow as the mascot:** a bird in a jacket is a pet in a costume, not a senpai.
- **Human teacher:** at 72px, a person becomes a stereotype; at any size, it forces representation
  choices the product does not need.
- **Owl:** the most obvious teacher animal, already occupied by Duolingo and the wise-owl cliché.
- **Full kimono/hakama:** a ceremony costume, not a classroom teacher.
- **Topknot:** a samurai cue, not a teacher cue.
- **Kanji on the body:** decoration that invites misreading; use a seal, not a word.
- **A second mascot appearance:** the companion is the mic, not a brand ambassador.
