from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import SessionLocal
from .models import Assignment, Chapter, Classroom, Enrollment, Question, Subject, User
from .security import hash_password

DEMO_PASSWORD = "mysenpai123"


def _chunks(*items: tuple) -> list[dict]:
    """Build recall chunks.

    Each item is `(label, accepts)`, optionally `(label, accepts, spoken, cue)`.
    `spoken` is the short noun phrase used in Senpai's sentences ("water"), and
    `cue` is the one question that prompts the child towards that point.
    """
    chunks: list[dict] = []
    for item in items:
        chunk: dict = {"label": item[0], "accepts": item[1]}
        if len(item) > 2 and item[2]:
            chunk["spoken"] = item[2]
        if len(item) > 3 and item[3]:
            chunk["cue"] = item[3]
        chunks.append(chunk)
    return chunks


QUESTIONS: list[dict] = [
    {
        "id": "q-photosynthesis",
        "number": 1,
        "kind": "recall",
        "prompt": "What is photosynthesis?",
        "prompt_hi": "प्रकाश संश्लेषण क्या है?",
        "prompt_hinglish": "Photosynthesis kya hota hai?",
        "hint": "Think of a leaf as a kitchen. What goes in, and what comes out?",
        "hint_hi": "पत्ती को एक रसोई की तरह सोचो। अंदर क्या जाता है और बाहर क्या निकलता है?",
        "hint_hinglish": "Patte ko ek rasoi ki tarah socho. Andar kya jaata hai aur bahar kya nikalta hai?",
        "expected_answer": (
            "Photosynthesis is the process in which green plants use sunlight, carbon dioxide "
            "and water to make food, and release oxygen."
        ),
        "recall_chunks": _chunks(
            (
                "plants make their own food",
                ["plants make food", "make their own food", "khaana banate", "food banate"],
                "plants making their own food",
                "What do plants make for themselves?",
            ),
            (
                "uses sunlight",
                ["sunlight", "sun light", "suraj ki roshni", "dhoop", "roshni"],
                "sunlight",
                "What do plants catch from the sun?",
            ),
            (
                "takes in carbon dioxide",
                ["carbon dioxide", "co2", "carbon di oxide", "carbon dioxide gas"],
                "carbon dioxide",
                "Which gas goes into the leaf?",
            ),
            (
                "takes in water",
                ["water", "paani", "jal"],
                "water",
                "What comes up from the roots?",
            ),
            (
                "makes glucose or food",
                ["glucose", "food", "khaana", "starch", "sugar"],
                "glucose",
                "What sugar do the leaves make?",
            ),
            (
                "releases oxygen",
                ["oxygen", "o2", "oxygen gas"],
                "oxygen",
                "Which gas comes out of the leaf?",
            ),
        ),
        "key_points": ["food-making", "sunlight", "carbon dioxide", "water", "oxygen release"],
        "traps": [
            {
                "wrong_claim": "Plants get their food from the soil.",
                "accepts": ["plants get food from soil", "food from soil", "mitti se khaana"],
                "correction": (
                    "Plants make food in their leaves. The soil gives water and minerals, "
                    "not ready-made food."
                ),
            }
        ],
        "follow_up": "Which gas does the plant release while making food?",
    },
    {
        "id": "q-chlorophyll",
        "number": 2,
        "kind": "recall",
        "prompt": "What is chlorophyll and why is it important?",
        "prompt_hi": "क्लोरोफिल क्या है और यह क्यों ज़रूरी है?",
        "prompt_hinglish": "Chlorophyll kya hai aur kyun zaroori hai?",
        "hint": "It is the green colour inside the leaf. What does that green colour catch?",
        "hint_hi": "यह पत्ती के अंदर की हरी रंगत है। वह हरी रंगत क्या पकड़ती है?",
        "hint_hinglish": "Ye patte ke andar ki hari rangat hai. Wo hari rangat kya pakadti hai?",
        "expected_answer": (
            "Chlorophyll is the green pigment found in chloroplasts. It traps sunlight so the "
            "plant can make food."
        ),
        "recall_chunks": _chunks(
            (
                "green pigment",
                ["green pigment", "green colour", "green color", "hara rang", "hari rangat"],
                "the green pigment",
                "What colour is it inside the leaf?",
            ),
            (
                "found in chloroplasts",
                ["chloroplast", "chloroplasts", "patte ke andar"],
                "chloroplasts",
                "Where inside the leaf does it sit?",
            ),
            (
                "traps sunlight",
                ["traps sunlight", "absorbs sunlight", "catch sunlight", "suraj ki roshni pakadta"],
                "sunlight",
                "What does the green colour catch?",
            ),
            (
                "helps make food",
                ["make food", "food banane", "photosynthesis"],
                "food",
                "What does that trapped light make?",
            ),
        ),
        "key_points": ["green pigment", "chloroplasts", "traps sunlight", "food-making"],
        "traps": [
            {
                "wrong_claim": "Chlorophyll is the plant's food.",
                "accepts": ["chlorophyll is food", "chlorophyll plant ka khaana"],
                "correction": (
                    "Chlorophyll is not food. It is the green pigment that traps sunlight; "
                    "the leaf uses that light to make food."
                ),
            }
        ],
        "follow_up": "Where inside the leaf is chlorophyll found?",
    },
    {
        "id": "q-stomata",
        "number": 3,
        "kind": "recall",
        "prompt": "What are stomata and why are they important?",
        "prompt_hi": "रंध्र (स्टोमेटा) क्या हैं और ये क्यों ज़रूरी हैं?",
        "prompt_hinglish": "Stomata kya hote hain aur kyun zaroori hain?",
        "hint": "Think of tiny mouths on the surface of a leaf. What passes through them?",
        "hint_hi": "पत्ती की सतह पर छोटे-छोटे मुँह सोचो। उनसे क्या आता-जाता है?",
        "hint_hinglish": "Patte ki surface par chhote-chhote mooh socho. Unse kya aata-jaata hai?",
        "expected_answer": (
            "Stomata are tiny pores on leaves. They allow gas exchange: carbon dioxide goes in, "
            "oxygen goes out, and water vapour is released."
        ),
        "recall_chunks": _chunks(
            (
                "tiny pores on leaves",
                ["tiny pores", "pores", "chhote chhed", "stoma", "stomata"],
                "the tiny pores",
                "What are the small openings on the leaf?",
            ),
            (
                "gas exchange",
                ["gas exchange", "gases exchange", "gas"],
                "gas exchange",
                "What passes in and out of them?",
            ),
            (
                "carbon dioxide in",
                ["carbon dioxide in", "co2 in", "carbon dioxide enters"],
                "carbon dioxide going in",
                "Which gas goes in?",
            ),
            (
                "oxygen out",
                ["oxygen out", "oxygen leaves", "oxygen release"],
                "oxygen going out",
                "Which gas goes out?",
            ),
            (
                "releases water vapour",
                ["water vapour", "water vapor", "transpiration"],
                "water vapour",
                "What else leaves the leaf as vapour?",
            ),
        ),
        "key_points": ["tiny pores", "gas exchange", "carbon dioxide in", "oxygen out", "water vapour"],
        "traps": [
            {
                "wrong_claim": "Stomata are roots that absorb water from the soil.",
                "accepts": ["stomata are roots", "stomata roots absorb water", "stomata jad hain"],
                "correction": (
                    "Stomata are not roots. They are tiny pores on leaves. Roots absorb water; "
                    "stomata handle gas exchange."
                ),
            }
        ],
        "follow_up": "Why might a plant close its stomata on a hot day?",
    },
    {
        "id": "q-leaves-factory",
        "number": 4,
        "kind": "recall",
        "prompt": "Why are leaves called the food factory of a plant?",
        "prompt_hi": "पत्तियों को पौधे की रसोई क्यों कहा जाता है?",
        "prompt_hinglish": "Patton ko plant ki rasoi kyun kehte hain?",
        "hint": "Where is the food made, and where does it go after that?",
        "hint_hi": "भोजन कहाँ बनता है और उसके बाद कहाँ जाता है?",
        "hint_hinglish": "Khaana kahan banta hai aur uske baad kahan jaata hai?",
        "expected_answer": (
            "Leaves make food using sunlight, carbon dioxide and water. The food is sent to stems, "
            "roots and other parts, and some is stored."
        ),
        "recall_chunks": _chunks(
            (
                "leaves make food",
                ["leaves make food", "patte khaana banate", "food is made in leaves"],
                "food made in the leaves",
                "Where does the plant make its food?",
            ),
            (
                "uses sunlight, carbon dioxide and water",
                ["sunlight", "carbon dioxide", "water"],
                "the three ingredients",
                "What three things go into the leaf?",
            ),
            (
                "food goes to stems and roots",
                ["stems", "roots", "other parts", "tana", "jadein"],
                "food moving to stems and roots",
                "Where does the food travel next?",
            ),
            (
                "some food is stored",
                ["stored", "store", "saved", "bhandar"],
                "stored food",
                "What happens to food the leaf does not use?",
            ),
        ),
        "key_points": ["food-making", "sunlight + CO2 + water", "distribution", "storage"],
        "traps": [
            {
                "wrong_claim": "Leaves only store food; the plant takes food from the soil.",
                "accepts": ["leaves only store food", "plants take food from soil"],
                "correction": (
                    "Leaves make food, send it to other plant parts, and store only some of it."
                ),
            }
        ],
        "follow_up": "What happens to the food that the leaf does not use immediately?",
    },
    {
        "id": "q-insectivorous",
        "number": 5,
        "kind": "recall",
        "prompt": "How do insectivorous plants get nutrients? Give an example.",
        "prompt_hi": "कीटभक्षी पौधे पोषण कैसे प्राप्त करते हैं? एक उदाहरण दीजिए।",
        "prompt_hinglish": "Insectivorous plants nutrients kaise lete hain? Ek example do.",
        "hint": "These plants still make food. The insects give them something else. What?",
        "hint_hi": "ये पौधे भोजन बनाते हैं। कीड़े उन्हें कुछ और देते हैं। क्या?",
        "hint_hinglish": "Ye paudhe khaana banate hain. Keede unhe kuch aur dete hain. Kya?",
        "expected_answer": (
            "Insectivorous plants trap insects, digest them and absorb nitrogen. They still make "
            "their own food by photosynthesis. Examples are the pitcher plant and Venus flytrap."
        ),
        "recall_chunks": _chunks(
            (
                "trap insects",
                ["trap insects", "catch insects", "keede pakadte", "keede phansate"],
                "trapping insects",
                "What do these plants catch?",
            ),
            (
                "digest them",
                ["digest", "digest them", "pachate"],
                "digesting them",
                "What do they do after catching?",
            ),
            (
                "absorb nitrogen",
                ["nitrogen", "absorb nitrogen", "nitrogen lete"],
                "nitrogen",
                "Which nutrient do the insects give?",
            ),
            (
                "still make food by photosynthesis",
                ["make their own food", "photosynthesis", "khaana banate"],
                "making their own food",
                "Do they still make food on their own?",
            ),
            (
                "example pitcher plant or Venus flytrap",
                ["pitcher plant", "venus flytrap", "ghatpatra"],
                "an example",
                "Name one such plant.",
            ),
        ),
        "key_points": ["trap insects", "digest", "nitrogen", "still photosynthesise", "example"],
        "traps": [
            {
                "wrong_claim": "Insectivorous plants eat insects for energy instead of making food.",
                "accepts": ["eat insects for energy", "insects for energy"],
                "correction": (
                    "They trap insects for nitrogen, not energy. They still make their own food "
                    "by photosynthesis."
                ),
            }
        ],
        "follow_up": "Why does a pitcher plant still need leaves that can make food?",
    },
    {
        "id": "q-symbiosis",
        "number": 6,
        "kind": "recall",
        "prompt": "What is symbiosis? Give an example.",
        "prompt_hi": "सहजीवन (सिम्बायोसिस) क्या है? एक उदाहरण दीजिए।",
        "prompt_hinglish": "Symbiosis kya hai? Ek example do.",
        "hint": "Two living things live together. Is only one helped, or both?",
        "hint_hi": "दो जीव साथ रहते हैं। क्या सिर्फ एक को फायदा होता है या दोनों को?",
        "hint_hinglish": "Do jeev saath rehte hain. Kya sirf ek ko fayda hota hai ya dono ko?",
        "expected_answer": (
            "Symbiosis is when two organisms live together and both benefit. Examples are lichen "
            "(algae and fungus) and Rhizobium bacteria in legume roots."
        ),
        "recall_chunks": _chunks(
            (
                "two organisms live together",
                ["two organisms", "live together", "saath rehte", "ek saath"],
                "living together",
                "What are the two partners doing?",
            ),
            (
                "both benefit",
                ["both benefit", "both get benefit", "dono ko fayda", "help each other"],
                "both getting a benefit",
                "Do both partners gain?",
            ),
            (
                "example lichen",
                ["lichen", "algae and fungus"],
                "an example like lichen",
                "Name one pair that lives this way.",
            ),
            (
                "example Rhizobium in legume roots",
                ["rhizobium", "legume", "pulses", "dal"],
                "Rhizobium in the roots",
                "Which bacterium lives in dal roots?",
            ),
        ),
        "key_points": ["two organisms", "both benefit", "lichen or Rhizobium example"],
        "traps": [
            {
                "wrong_claim": "In symbiosis, one organism benefits and the other is harmed.",
                "accepts": ["one benefits and the other is harmed", "one gets benefit other harmed"],
                "correction": (
                    "When one is harmed, that is parasitism. In symbiosis, both living things benefit."
                ),
            }
        ],
        "follow_up": "What does the fungus give the algae in a lichen?",
    },
]


# A Hindi-medium chapter. The prompts, answers and recognition chunks are all
# Devanagari because a "hi" session runs Sarvam's HI_IN model, which returns
# Devanagari; Roman chunks would never match it.
HINDI_QUESTIONS: list[dict] = [
    {
        "id": "q-hindi-sangya-definition",
        "number": 1,
        "kind": "recall",
        "prompt": "What is a noun?",
        "prompt_hi": "संज्ञा किसे कहते हैं?",
        "prompt_hinglish": "Sangya kise kehte hain?",
        "hint": "Think of a name: a person, a place, a thing, or a feeling.",
        "hint_hi": "किसी व्यक्ति, स्थान, वस्तु या भाव के नाम के बारे में सोचो।",
        "hint_hinglish": "Kisi vyakti, jagah, cheez ya bhaav ke naam ke baare mein socho.",
        "expected_answer": (
            "संज्ञा वह शब्द है जो किसी व्यक्ति, स्थान, वस्तु या भाव का नाम बताता है।"
        ),
        "recall_chunks": _chunks(
            (
                "नाम बताने वाला शब्द",
                ["नाम बताता है", "नाम बताने वाला", "नाम बताती है", "naam batata hai"],
                "नाम बताने वाला शब्द",
                "संज्ञा किस चीज़ का नाम बताती है?",
            ),
            (
                "व्यक्ति स्थान वस्तु या भाव",
                [
                    "व्यक्ति स्थान वस्तु भाव",
                    "व्यक्ति स्थान और वस्तु",
                    "व्यक्ति जगह चीज़ भाव",
                ],
                "व्यक्ति, स्थान, वस्तु या भाव",
                "संज्ञा किन-किन का नाम बताती है?",
            ),
        ),
        "key_points": ["संज्ञा की परिभाषा", "नाम बताने वाला शब्द", "व्यक्ति स्थान वस्तु भाव"],
        "traps": [
            {
                "wrong_claim": "संज्ञा काम बताती है।",
                "accepts": ["काम बताती है", "क्रिया बताती है"],
                "correction": "काम बताने वाले शब्द क्रिया कहलाते हैं। संज्ञा नाम बताती है।",
            }
        ],
        "follow_up": "अपने आस-पास की किसी एक चीज़ का नाम बताओ।",
    },
    {
        "id": "q-hindi-vyaktivachak",
        "number": 2,
        "kind": "recall",
        "prompt": "What is a proper noun? Give one example.",
        "prompt_hi": "व्यक्तिवाचक संज्ञा क्या है? एक उदाहरण दीजिए।",
        "prompt_hinglish": "Vyaktivachak sangya kya hai? Ek udaharan dijiye.",
        "hint": "Think of one particular person or place, not the whole group.",
        "hint_hi": "किसी एक खास व्यक्ति या जगह के नाम के बारे में सोचो, पूरे समूह के नहीं।",
        "hint_hinglish": "Kisi ek khaas vyakti ya jagah ke naam ke baare mein socho.",
        "expected_answer": (
            "किसी एक विशेष व्यक्ति, स्थान या वस्तु के नाम को व्यक्तिवाचक संज्ञा कहते हैं; "
            "जैसे राम, दिल्ली या ताजमहल।"
        ),
        "recall_chunks": _chunks(
            (
                "एक विशेष का नाम",
                ["एक विशेष का नाम", "विशेष व्यक्ति का नाम", "खास नाम", "vishesh naam"],
                "एक विशेष का नाम",
                "व्यक्तिवाचक संज्ञा किसका नाम बताती है?",
            ),
            (
                "उदाहरण राम दिल्ली ताजमहल",
                ["राम", "दिल्ली", "ताजमहल", "राम और दिल्ली"],
                "राम, दिल्ली या ताजमहल",
                "एक व्यक्तिवाचक नाम बताओ।",
            ),
        ),
        "key_points": ["विशेष नाम", "एक व्यक्ति या स्थान", "उदाहरण"],
        "traps": [
            {
                "wrong_claim": "पूरे वर्ग का नाम व्यक्तिवाचक संज्ञा है।",
                "accepts": ["पूरे वर्ग का नाम", "पूरे समूह का नाम"],
                "correction": (
                    "पूरे वर्ग का नाम जातिवाचक संज्ञा होता है; व्यक्तिवाचक एक विशेष का नाम है।"
                ),
            }
        ],
        "follow_up": "तुम्हारे शहर का नाम कौन-सी संज्ञा है?",
    },
    {
        "id": "q-hindi-jativachak",
        "number": 3,
        "kind": "recall",
        "prompt": "What is a common noun? Give two examples.",
        "prompt_hi": "जातिवाचक संज्ञा क्या है? दो उदाहरण दीजिए।",
        "prompt_hinglish": "Jativachak sangya kya hai? Do udaharan dijiye.",
        "hint": "It names the whole group: any boy, any river, any city.",
        "hint_hi": "यह पूरे समूह का नाम बताती है: कोई भी लड़का, कोई भी नदी, कोई भी शहर।",
        "hint_hinglish": "Ye poore samuh ka naam batati hai: koi bhi ladka, nadi ya shehar.",
        "expected_answer": (
            "जो शब्द किसी पूरे वर्ग का नाम बताए, वह जातिवाचक संज्ञा है; "
            "जैसे लड़का, नदी और शहर।"
        ),
        "recall_chunks": _chunks(
            (
                "पूरे वर्ग का नाम",
                ["पूरे वर्ग का नाम", "पूरे समूह का नाम", "सबका नाम", "poore varg ka naam"],
                "पूरे वर्ग का नाम",
                "जातिवाचक संज्ञा किसका नाम बताती है?",
            ),
            (
                "उदाहरण लड़का नदी शहर",
                ["लड़का", "नदी", "शहर", "ladka", "nadi", "shehar"],
                "लड़का, नदी या शहर",
                "एक जातिवाचक नाम बताओ।",
            ),
        ),
        "key_points": ["पूरा वर्ग", "सामान्य नाम", "उदाहरण"],
        "traps": [
            {
                "wrong_claim": "जातिवाचक संज्ञा एक खास व्यक्ति का नाम है।",
                "accepts": ["एक खास व्यक्ति का नाम", "विशेष व्यक्ति का नाम"],
                "correction": "एक खास व्यक्ति का नाम व्यक्तिवाचक होता है; जातिवाचक पूरे वर्ग का नाम है।",
            }
        ],
        "follow_up": "“नदी” व्यक्तिवाचक है या जातिवाचक?",
    },
    {
        "id": "q-hindi-bhaavvachak",
        "number": 4,
        "kind": "recall",
        "prompt": "Which kind of noun is “sweetness” (मिठास), and which is “Delhi” (दिल्ली)?",
        "prompt_hi": "“मिठास” और “दिल्ली” कौन-सी संज्ञाएँ हैं?",
        "prompt_hinglish": "“Mithaas” aur “Delhi” kaun-si sangya hain?",
        "hint": "One is a feeling you cannot touch; the other is one particular city.",
        "hint_hi": "एक भाव है जिसे छू नहीं सकते; दूसरा एक खास शहर है।",
        "hint_hinglish": "Ek bhaav hai jise chhoo nahi sakte; doosra ek khaas shehar hai.",
        "expected_answer": "मिठास भाववाचक संज्ञा है और दिल्ली व्यक्तिवाचक संज्ञा है।",
        "recall_chunks": _chunks(
            (
                "मिठास भाववाचक",
                ["मिठास भाववाचक", "मिठास भाववाचक है", "मिठास भाव है"],
                "मिठास भाववाचक संज्ञा",
                "मिठास किस तरह का भाव है?",
            ),
            (
                "दिल्ली व्यक्तिवाचक",
                ["दिल्ली व्यक्तिवाचक", "दिल्ली व्यक्तिवाचक है", "दिल्ली एक शहर है"],
                "दिल्ली व्यक्तिवाचक संज्ञा",
                "दिल्ली किस तरह का नाम है?",
            ),
        ),
        "key_points": ["भाववाचक", "व्यक्तिवाचक", "भाव और विशेष नाम"],
        "traps": [
            {
                "wrong_claim": "मिठास व्यक्तिवाचक संज्ञा है।",
                "accepts": ["मिठास व्यक्तिवाचक", "मिठास खास नाम है"],
                "correction": "मिठास एक भाव है, इसलिए भाववाचक संज्ञा है; दिल्ली व्यक्तिवाचक है।",
            }
        ],
        "follow_up": "“सुंदरता” कौन-सी संज्ञा है?",
    },
]


def _upsert_questions(db: Session, chapter: Chapter, questions: list[dict]) -> None:
    """Write the seed questions for one chapter.

    Updating an existing row is what carries new cues and accepts into a
    database that was created before they were authored.
    """
    for data in questions:
        question = db.get(Question, data["id"])
        if question is None:
            question = Question(id=data["id"], chapter_id=chapter.id)
            db.add(question)
        question.chapter_id = chapter.id
        question.number = data["number"]
        question.kind = data["kind"]
        question.prompt = data["prompt"]
        question.prompt_hi = data.get("prompt_hi")
        question.prompt_hinglish = data.get("prompt_hinglish")
        question.hint = data["hint"]
        question.hint_hi = data.get("hint_hi")
        question.hint_hinglish = data.get("hint_hinglish")
        question.expected_answer = data["expected_answer"]
        question.recall_chunks = data["recall_chunks"]
        question.key_points = data["key_points"]
        question.traps = data["traps"]
        question.follow_up = data.get("follow_up")


def _subject(session: Session, subject_id: str, name: str, code: str, *, is_language: bool, order: int) -> Subject:
    subject = session.get(Subject, subject_id)
    if subject:
        return subject
    subject = Subject(
        id=subject_id,
        name=name,
        code=code,
        class_level="Class 7",
        is_language=is_language,
        configurable=True,
        sort_order=order,
    )
    session.add(subject)
    return subject


def seed_demo_data() -> None:
    db = SessionLocal()
    try:
        teacher = db.get(User, "usr-meera")
        if not teacher:
            teacher = User(
                id="usr-meera",
                name="Meera Nair",
                email="meera@mysenpai.app",
                password_hash=hash_password(DEMO_PASSWORD),
                role="teacher",
                avatar_tone="amber",
            )
            db.add(teacher)

        student = db.get(User, "usr-aryan")
        if not student:
            student = User(
                id="usr-aryan",
                name="Aryan",
                email="aryan@mysenpai.app",
                password_hash=hash_password(DEMO_PASSWORD),
                role="student",
                avatar_tone="teal",
                class_level="Class 7",
                streak=3,
                xp=240,
            )
            db.add(student)
        db.flush()

        classroom = db.get(Classroom, "cls-7b")
        if not classroom:
            classroom = Classroom(
                id="cls-7b",
                name="Meera ma'am's class",
                class_level="Class 7",
                subject="Science",
                join_code="SUN-7B-24",
                teacher_id=teacher.id,
            )
            db.add(classroom)
        elif classroom.name == "7B Sunflowers":
            # Move the old school-style demo label to the tuition framing.
            classroom.name = "Meera ma'am's class"
        db.flush()

        enrollment = db.scalar(
            select(Enrollment).where(
                Enrollment.classroom_id == classroom.id,
                Enrollment.student_id == student.id,
            )
        )
        if not enrollment:
            db.add(Enrollment(id="enr-aryan-7b", classroom_id=classroom.id, student_id=student.id))

        subjects = [
            _subject(db, "sub-english-7", "English", "ENG", is_language=True, order=1),
            _subject(db, "sub-hindi-7", "Hindi", "HIN", is_language=True, order=2),
            _subject(db, "sub-marathi-7", "Third Language — Marathi", "MAR", is_language=True, order=3),
            _subject(db, "sub-maths-7", "Mathematics", "MAT", is_language=False, order=4),
            _subject(db, "sub-science-7", "Science", "SCI", is_language=False, order=5),
            _subject(db, "sub-social-7", "Social Science", "SST", is_language=False, order=6),
            _subject(db, "sub-computer-7", "Computer / IT", "CIT", is_language=False, order=7),
        ]
        db.flush()

        chapter = db.get(Chapter, "chp-nutrition")
        if not chapter:
            chapter = Chapter(
                id="chp-nutrition",
                subject_id="sub-science-7",
                class_level="Class 7",
                title="Nutrition in Plants",
                summary=(
                    "How plants make their own food, breathe through tiny leaf pores, and "
                    "sometimes team up with other living things."
                ),
                language="en",
                ncert_ref="Class 7 Science, Chapter 1",
                emoji="",
                published=True,
                sort_order=1,
            )
            db.add(chapter)
            db.flush()
        else:
            chapter.subject_id = "sub-science-7"
            chapter.language = chapter.language or "en"

        _upsert_questions(db, chapter, QUESTIONS)

        hindi_chapter = db.get(Chapter, "chp-hindi-sangya")
        if not hindi_chapter:
            hindi_chapter = Chapter(
                id="chp-hindi-sangya",
                subject_id="sub-hindi-7",
                class_level="Class 7",
                title="संज्ञा और उसके भेद",
                summary=(
                    "नाम बताने वाले शब्द संज्ञा कहलाते हैं। इस पाठ में संज्ञा के भेद "
                    "और उनके उदाहरण याद करेंगे।"
                ),
                language="hi",
                ncert_ref="Class 7 Hindi · व्याकरण",
                emoji="",
                published=True,
                sort_order=2,
            )
            db.add(hindi_chapter)
            db.flush()
        else:
            hindi_chapter.subject_id = "sub-hindi-7"
            hindi_chapter.language = "hi"
        _upsert_questions(db, hindi_chapter, HINDI_QUESTIONS)

        assignment = db.get(Assignment, "asg-nutrition-7b")
        if not assignment:
            db.add(
                Assignment(
                    id="asg-nutrition-7b",
                    classroom_id=classroom.id,
                    chapter_id=chapter.id,
                    title="Nutrition in Plants · recitation",
                    instructions=(
                        "Answer each question in your own words. Take your time; I will help you "
                        "build the answer if you get stuck."
                    ),
                    active=True,
                    due_at=datetime.now(timezone.utc) + timedelta(days=2),
                )
            )

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo_data()
    print("Seeded MySenpai demo data.")
