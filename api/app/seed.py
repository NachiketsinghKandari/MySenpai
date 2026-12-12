from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .database import SessionLocal
from .database_models import (
    Assignment,
    Chapter,
    Classroom,
    Enrollment,
    LearningSession,
    MaterialImage,
    Observation,
    Question,
    QuestionProgress,
    Subject,
    Turn,
    User,
)
from .auth_security import hash_password

DEMO_PASSWORD = "mysenpai123"

# Bump this when the authored prompt, hint, answer, points or cues change. The
# content sync updates seed-owned rows below this revision; teacher edits and
# uploaded chapters are never touched.
QUESTION_CONTENT_VERSION = 4


def _chunks(*items: tuple) -> list[dict]:
    """Build recall chunks.

    Each item is `(label, accepts)`, optionally
    `(label, accepts, spoken, cue, implied_by)`. `spoken` is the short noun
    phrase used in Senpai's sentences ("water"), `cue` is the one question that
    prompts the child towards that point, and `implied_by` lists points that
    already cover it ("gas exchange" is covered by both gas directions).
    """
    chunks: list[dict] = []
    for item in items:
        chunk: dict = {"label": item[0], "accepts": item[1]}
        if len(item) > 2 and item[2]:
            chunk["spoken"] = item[2]
        if len(item) > 3 and item[3]:
            chunk["cue"] = item[3]
        if len(item) > 4 and item[4]:
            chunk["implied_by"] = list(item[4])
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
            "and water to make their own food, which is glucose, and release oxygen."
        ),
        "recall_chunks": _chunks(
            (
                "plants make their own food",
                ["plants make food", "make their own food", "khaana banate", "food banate"],
                "make their own food",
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
        "key_points": [
            "food-making",
            "sunlight",
            "carbon dioxide",
            "water",
            "glucose",
            "oxygen release",
        ],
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
                "tiny pores",
                "What are the small openings on the leaf?",
            ),
            (
                "gas exchange",
                ["gas exchange", "gases exchange", "gas"],
                "gas exchange",
                "What passes in and out of them?",
                ["carbon dioxide in", "oxygen out"],
            ),
            (
                "carbon dioxide in",
                ["carbon dioxide in", "co2 in", "carbon dioxide enters"],
                "carbon dioxide goes in",
                "Which gas goes in?",
            ),
            (
                "oxygen out",
                ["oxygen out", "oxygen leaves", "oxygen release"],
                "oxygen goes out",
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
                "leaves make food",
                "Where does the plant make its food?",
            ),
            (
                "uses sunlight, carbon dioxide and water",
                ["sunlight", "carbon dioxide", "water"],
                "sunlight, carbon dioxide and water",
                "What three things go into the leaf?",
            ),
            (
                "food goes to stems and roots",
                ["stems", "roots", "other parts", "tana", "jadein"],
                "the food is sent to stems, roots and other parts",
                "Where does the food travel next?",
            ),
            (
                "some food is stored",
                ["stored", "store", "saved", "bhandar"],
                "some is stored",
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
                "plants trap insects",
                "What do these plants catch?",
            ),
            (
                "digest them",
                ["digest", "digest them", "pachate"],
                "digest them",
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
                "make their own food",
                "Do they still make food on their own?",
            ),
            (
                "example pitcher plant or Venus flytrap",
                ["pitcher plant", "venus flytrap", "ghatpatra"],
                "examples are the pitcher plant and Venus flytrap",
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
                "two organisms live together",
                "What are the two partners doing?",
            ),
            (
                "both benefit",
                ["both benefit", "both get benefit", "dono ko fayda", "help each other"],
                "both benefit",
                "Do both partners gain?",
            ),
            (
                "example lichen",
                ["lichen", "algae and fungus"],
                "examples are lichen",
                "Name one pair that lives this way.",
            ),
            (
                "example Rhizobium in legume roots",
                ["rhizobium", "legume", "pulses", "dal"],
                "Rhizobium bacteria in legume roots",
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


# A Hindi-medium prose chapter. The story is Premchand's "ईदगाह" (public
# domain); the questions are ours. Prompts, answers and recognition chunks are
# Devanagari because a "hi" session runs Sarvam's HI_IN model, which returns
# Devanagari.
HINDI_QUESTIONS: list[dict] = [
    {
        "id": "q-hindi-eidgah-characters",
        "number": 1,
        "kind": "recall",
        "prompt": "Who are the two main characters in the story “Eidgah”?",
        "prompt_hi": "ईदगाह कहानी के दो मुख्य पात्र कौन हैं?",
        "prompt_hinglish": "Eidgah kahani ke do mukhya patra kaun hain?",
        "hint": "One is a small boy; the other is the grandmother who raises him.",
        "hint_hi": "एक छोटा लड़का है; दूसरी वह दादी है जो उसे पालती है।",
        "hint_hinglish": "Ek chhota ladka hai; doosri woh dadi hai jo use paalti hai.",
        "expected_answer": "हामिद और उसकी दादी अमीना इस कहानी के मुख्य पात्र हैं।",
        "recall_chunks": _chunks(
            (
                "हामिद",
                ["हामिद", "हामिद है", "haamid"],
                "हामिद",
                "कहानी का बच्चा कौन है?",
            ),
            (
                "दादी अमीना",
                ["दादी अमीना", "अमीना", "दादी"],
                "दादी अमीना",
                "हामिद के साथ कौन रहती है?",
            ),
        ),
        "key_points": ["हामिद", "दादी अमीना", "मुख्य पात्र"],
        "traps": [],
        "follow_up": "हामिद की उम्र कितनी थी?",
    },
    {
        "id": "q-hindi-eidgah-chimta",
        "number": 2,
        "kind": "recall",
        "prompt": "What did Hamid buy at the fair, and why?",
        "prompt_hi": "हामिद ने मेले से क्या खरीदा और क्यों?",
        "prompt_hinglish": "Hamid ne mele se kya kharida aur kyun?",
        "hint": "It was not a toy. It was something his grandmother needed in the kitchen.",
        "hint_hi": "वह कोई खिलौना नहीं था। वह चीज़ दादी को रसोई में काम आती थी।",
        "hint_hinglish": "Woh koi khilona nahi tha. Woh cheez dadi ko rasoi mein kaam aati thi.",
        "expected_answer": (
            "हामिद ने मेले से चिमटा खरीदा क्योंकि दादी अमीना के हाथ रोटी बनाते समय जल जाते थे।"
        ),
        "recall_chunks": _chunks(
            (
                "चिमटा खरीदा",
                ["चिमटा", "चिमटा खरीदा", "chimta"],
                "चिमटा",
                "हामिद ने क्या खरीदा?",
            ),
            (
                "दादी के हाथ जलते थे",
                ["दादी के हाथ जलते", "हाथ जल जाते", "रोटी बनाते समय हाथ"],
                "रोटी बनाते समय जल जाते थे",
                "चिमटा क्यों खरीदा?",
            ),
        ),
        "key_points": ["चिमटा", "दादी के लिए", "हाथ जलना"],
        "traps": [
            {
                "wrong_claim": "हामिद ने अपने लिए खिलौना खरीदा।",
                "accepts": ["अपने लिए खिलौना", "हामिद ने खिलौना खरीदा"],
                "correction": (
                    "हामिद ने अपने लिए कुछ नहीं खरीदा; उसने दादी के लिए चिमटा खरीदा।"
                ),
            }
        ],
        "follow_up": "दादी ने चिमटा देखकर क्या कहा?",
    },
    {
        "id": "q-hindi-eidgah-friends",
        "number": 3,
        "kind": "recall",
        "prompt": "What do Hamid's friends buy at the fair?",
        "prompt_hi": "हामिद के साथी मेले में क्या खरीदते हैं?",
        "prompt_hinglish": "Hamid ke saathi mele mein kya kharidte hain?",
        "hint": "The other children spend their money on toys and sweets, not on need.",
        "hint_hi": "बाकी बच्चे अपने पैसे खेल-खिलौनों और मिठाई पर खर्च करते हैं।",
        "hint_hinglish": "Baaki bachche apne paise khilono aur mithai par kharch karte hain.",
        "expected_answer": "हामिद के साथी मेले से खिलौने और मिठाई खरीदते हैं।",
        "recall_chunks": _chunks(
            (
                "खिलौने",
                ["खिलौने", "खिलौना", "khilone"],
                "खिलौने",
                "साथी क्या खरीदते हैं?",
            ),
            (
                "मिठाई",
                ["मिठाई", "मिठाइयाँ", "mithai"],
                "मिठाई",
                "साथी और क्या खरीदते हैं?",
            ),
        ),
        "key_points": ["खिलौने", "मिठाई", "मेला"],
        "traps": [],
        "follow_up": "हामिद के पास पैसे क्यों कम थे?",
    },
    {
        "id": "q-hindi-eidgah-lesson",
        "number": 4,
        "kind": "recall",
        "prompt": "What does the story teach us?",
        "prompt_hi": "कहानी से हमें क्या सीख मिलती है?",
        "prompt_hinglish": "Kahani se humein kya seekh milti hai?",
        "hint": "Hamid thinks of his grandmother before himself.",
        "hint_hi": "हामिद अपने बारे में सोचने से पहले दादी के बारे में सोचता है।",
        "hint_hinglish": "Hamid apne baare mein sochne se pehle dadi ke baare mein sochta hai.",
        "expected_answer": (
            "कहानी सिखाती है कि हमें बड़ों का ख्याल रखना चाहिए और अपनों के लिए त्याग करना चाहिए।"
        ),
        "recall_chunks": _chunks(
            (
                "बड़ों का ख्याल",
                [
                    "बड़ों का ख्याल",
                    "बड़ों का खयाल",
                    "खयाल",
                    "दादी का ख्याल",
                    "अपनों का ख्याल",
                ],
                "बड़ों का ख्याल",
                "हामिद किसका ख्याल रखता है?",
            ),
            (
                "अपनों के लिए त्याग",
                ["त्याग", "कुर्बानी", "अपने लिए कुछ नहीं"],
                "अपनों के लिए त्याग",
                "हामिद क्या करता है?",
            ),
        ),
        "key_points": ["बड़ों का ख्याल", "त्याग", "अपनों के लिए प्यार"],
        "traps": [],
        "follow_up": "तुम अपनों के लिए क्या त्याग कर सकते हो?",
    },
]
# A Marathi prose chapter. The story is original; the questions are ours. A
# "mr" session runs Sarvam's MR_IN model, which returns Devanagari, so the
# recognition chunks are Devanagari too.
MARATHI_QUESTIONS: list[dict] = [
    {
        "id": "q-marathi-bhitra-name",
        "number": 1,
        "kind": "recall",
        "prompt": "What was the dog's name in the story?",
        "prompt_hi": "कहानी में कुत्ते का नाम क्या था?",
        "prompt_mr": "गोष्टीतील कुत्र्याचे नाव काय होते?",
        "hint": "It is a short, common name for a dog.",
        "hint_hi": "यह कुत्ते का छोटा और आम नाम है।",
        "hint_mr": "हे कुत्र्याचे छोटे आणि सोपे नाव आहे.",
        "expected_answer": "गोष्टीतील कुत्र्याचे नाव भुलू होते.",
        "recall_chunks": _chunks(
            (
                "कुत्र्याचे नाव भुलू",
                ["भुलू", "भूलू", "भुल", "नाव भुलू", "नाव भूलू", "bhulu"],
                "भुलू",
                "कुत्र्याला काय म्हणतात?",
            ),
        ),
        "key_points": ["भुलू", "कुत्र्याचे नाव"],
        "traps": [],
        "follow_up": "भुलू कुठे राहत होता?",
    },
    {
        "id": "q-marathi-bhitra-fear",
        "number": 2,
        "kind": "recall",
        "prompt": "What was Bhulu afraid of?",
        "prompt_hi": "भुलू को किस बात का डर था?",
        "prompt_mr": "भुलूला कशाची भीती वाटत होती?",
        "hint": "Two things: a loud sound and bad weather.",
        "hint_hi": "दो चीज़ें: तेज़ आवाज़ और खराब मौसम।",
        "hint_mr": "दोन गोष्टी: मोठा आवाज आणि वाईट हवामान.",
        "expected_answer": "भुलूला मोठ्या आवाजाची आणि वादळाची भीती वाटत होती.",
        "recall_chunks": _chunks(
            (
                "मोठ्या आवाजाची भीती",
                ["मोठ्या आवाजाची", "आवाजाची भीती", "मोठा आवाज"],
                "मोठ्या आवाजाची",
                "कोणत्या आवाजाची भीती?",
            ),
            (
                "वादळाची भीती",
                ["वादळ", "वादळाची भीती", "पाऊस"],
                "वादळ",
                "हवामान कसे होते?",
            ),
        ),
        "key_points": ["मोठा आवाज", "वादळ", "भीती"],
        "traps": [],
        "follow_up": "भुलू भीतीपुढे काय करायचा?",
    },
    {
        "id": "q-marathi-bhitra-rain",
        "number": 3,
        "kind": "recall",
        "prompt": "What did Bhulu do on the rainy night?",
        "prompt_hi": "बारिश की रात भुलू ने क्या किया?",
        "prompt_mr": "पावसाळी रात्री भुलूने काय केले?",
        "hint": "He stopped hiding and went towards the stream.",
        "hint_hi": "उसने छिपना छोड़ा और नाले की ओर दौड़ा।",
        "hint_mr": "त्याने लपणे सोडले आणि ओढ्याकडे धावले.",
        "expected_answer": (
            "पावसाळी रात्री भुलू ओढ्याकडे धावला आणि पाण्यात अडकलेल्या मुलांना सुरक्षित बाहेर काढले."
        ),
        "recall_chunks": _chunks(
            (
                "ओढ्याकडे धावला",
                ["ओढ्याकडे", "धावला", "पाण्याकडे गेला"],
                "ओढ्याकडे धावला",
                "भुलू कुठे गेला?",
            ),
            (
                "मुलांना वाचवले",
                ["मुलांना वाचवले", "मुलांना बाहेर काढले", "लहान मुलांना"],
                "मुलांना सुरक्षित बाहेर काढले",
                "भुलूने कुणाला मदत केली?",
            ),
        ),
        "key_points": ["ओढा", "पूर", "मुलांना वाचवणे"],
        "traps": [
            {
                "wrong_claim": "भुलू पळून गेला.",
                "accepts": ["पळून गेला", "लपून बसला"],
                "correction": "भुलू पळाला नाही; तो धावला आणि मुलांना वाचवले.",
            }
        ],
        "follow_up": "गावातील लोकांनी भुलूला काय दिले?",
    },
    {
        "id": "q-marathi-bhitra-lesson",
        "number": 4,
        "kind": "recall",
        "prompt": "What does the story teach us?",
        "prompt_hi": "कहानी से हमें क्या सीख मिलती है?",
        "prompt_mr": "गोष्टीतून काय शिकायला मिळते?",
        "hint": "Being afraid is not the same as being useless.",
        "hint_hi": "डरना और बेकार होना एक बात नहीं है।",
        "hint_mr": "भिणे आणि निरुपयोगी असणे वेगळे आहे.",
        "expected_answer": (
            "भीती असली तरी योग्य वेळी धाडस दाखवावे आणि दुसऱ्यांना मदत करावी."
        ),
        "recall_chunks": _chunks(
            (
                "भीती असली तरी धाडस",
                ["भीती असली तरी", "धाडस", "हिंमत"],
                "योग्य वेळी धाडस दाखवावे",
                "भीती असताना काय करावे?",
            ),
            (
                "दुसऱ्यांना मदत",
                ["दुसऱ्यांना मदत", "मदत करावी", "मदत"],
                "दुसऱ्यांना मदत",
                "कुणाला मदत करावी?",
            ),
        ),
        "key_points": ["धाडस", "मदत", "भीतीवर मात"],
        "traps": [],
        "follow_up": "तुम्ही भीतीवर मात कशी कराल?",
    },
]


def _canonicalize_indic_questions(questions: list[dict], language: str) -> None:
    """Make the canonical prompt/hint fields the chapter-language text.

    The API and the voice loop read ``prompt``/``hint``. For a Hindi or Marathi
    chapter those must be Devanagari, not the English authoring copy. The
    language-specific duplicates stay populated for clients that ask for them
    explicitly.
    """
    for question in questions:
        prompt = question.get(f"prompt_{language}")
        if prompt:
            question["prompt"] = prompt
        hint = question.get(f"hint_{language}")
        if hint:
            question["hint"] = hint


_canonicalize_indic_questions(HINDI_QUESTIONS, "hi")
_canonicalize_indic_questions(MARATHI_QUESTIONS, "mr")


def _apply_question_fields(question: Question, data: dict, chapter_id: str) -> None:
    """Write one authored question onto a row, in the seed's canonical shape."""
    question.chapter_id = chapter_id
    question.number = data["number"]
    question.kind = data["kind"]
    question.prompt = data["prompt"]
    question.prompt_hi = data.get("prompt_hi")
    question.prompt_hinglish = data.get("prompt_hinglish")
    question.prompt_mr = data.get("prompt_mr")
    question.hint = data["hint"]
    question.hint_hi = data.get("hint_hi")
    question.hint_hinglish = data.get("hint_hinglish")
    question.hint_mr = data.get("hint_mr")
    question.expected_answer = data["expected_answer"]
    question.recall_chunks = data["recall_chunks"]
    question.key_points = data["key_points"]
    question.traps = data["traps"]
    question.follow_up = data.get("follow_up")
    question.origin = "seed"
    question.content_version = QUESTION_CONTENT_VERSION


def _is_seed_owned(question: Question) -> bool:
    return (question.origin or "seed") == "seed"


def _upsert_questions(db: Session, chapter: Chapter, questions: list[dict]) -> None:
    """Write the seed questions for one chapter.

    A row already at the current content revision is left alone, so demo
    startup does not rewrite every question on every boot. A teacher edit or an
    uploaded question has a different owner and is never overwritten.
    """
    for data in questions:
        question = db.get(Question, data["id"])
        if question is None:
            question = Question(id=data["id"], chapter_id=chapter.id, origin="seed")
            db.add(question)
        elif (
            not _is_seed_owned(question)
            or int(question.content_version or 0) >= QUESTION_CONTENT_VERSION
        ):
            continue
        _apply_question_fields(question, data, chapter.id)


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

        # A second teacher exists so the scoping rule is visible in the demo:
        # Meera owns Science, Lata owns Hindi and Marathi, and each sees only
        # the recitations of her own chapters.
        language_teacher = db.get(User, "usr-lata")
        if not language_teacher:
            language_teacher = User(
                id="usr-lata",
                name="Lata ma'am",
                email="lata@mysenpai.app",
                password_hash=hash_password(DEMO_PASSWORD),
                role="teacher",
                avatar_tone="sage",
            )
            db.add(language_teacher)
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

        language_class = db.get(Classroom, "cls-7b-hindi")
        if not language_class:
            language_class = Classroom(
                id="cls-7b-hindi",
                name="Lata ma'am's language class",
                class_level="Class 7",
                subject="Hindi / Marathi",
                join_code="LANG-7B-24",
                teacher_id=language_teacher.id,
            )
            db.add(language_class)
            db.flush()

        # A generated token, not a fixed demo string: a seeded database may be
        # reachable on a public host, and a guessable invite is a free seat.
        for room in (classroom, language_class):
            if not room.invite_token:
                room.invite_token = secrets.token_urlsafe(32)

        for enrolment_id, room in (
            ("enr-aryan-7b", classroom),
            ("enr-aryan-7b-hindi", language_class),
        ):
            enrollment = db.scalar(
                select(Enrollment).where(
                    Enrollment.classroom_id == room.id,
                    Enrollment.student_id == student.id,
                )
            )
            if not enrollment:
                db.add(
                    Enrollment(
                        id=enrolment_id,
                        classroom_id=room.id,
                        student_id=student.id,
                        status="active",
                        source="seed",
                    )
                )
            elif not enrollment.source:
                enrollment.source = "seed"
        db.flush()

        [
            _subject(db, "sub-english-7", "English", "ENG", is_language=True, order=1),
            _subject(db, "sub-hindi-7", "Hindi", "HIN", is_language=True, order=2),
            _subject(db, "sub-marathi-7", "Marathi", "MAR", is_language=True, order=3),
            _subject(db, "sub-maths-7", "Mathematics", "MAT", is_language=False, order=4),
            _subject(db, "sub-science-7", "Science", "SCI", is_language=False, order=5),
            _subject(db, "sub-social-7", "Social Science", "SST", is_language=False, order=6),
            _subject(db, "sub-computer-7", "Computer / IT", "CIT", is_language=False, order=7),
        ]
        db.flush()

        # The first seed called this "Third Language — Marathi". Keep existing
        # demo databases on the plain subject name.
        marathi_subject = db.get(Subject, "sub-marathi-7")
        if marathi_subject and marathi_subject.name != "Marathi":
            marathi_subject.name = "Marathi"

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
        chapter.teacher_id = teacher.id
        chapter.visibility = "class"

        _upsert_questions(db, chapter, QUESTIONS)

        hindi_chapter = db.get(Chapter, "chp-hindi-eidgah")
        if not hindi_chapter:
            hindi_chapter = Chapter(
                id="chp-hindi-eidgah",
                subject_id="sub-hindi-7",
                class_level="Class 7",
                title="ईदगाह",
                summary=(
                    "प्रेमचंद की कहानी। ईद के मेले में हामिद अपने लिए कुछ नहीं खरीदता; "
                    "वह दादी अमीना के लिए चिमटा लेकर लौटता है।"
                ),
                language="hi",
                ncert_ref="Class 7 Hindi · गद्य",
                emoji="",
                published=True,
                sort_order=2,
            )
            db.add(hindi_chapter)
            db.flush()
        else:
            hindi_chapter.subject_id = "sub-hindi-7"
            hindi_chapter.language = "hi"
        hindi_chapter.teacher_id = language_teacher.id
        hindi_chapter.visibility = "class"
        _upsert_questions(db, hindi_chapter, HINDI_QUESTIONS)

        marathi_chapter = db.get(Chapter, "chp-marathi-bhitra-kutra")
        if not marathi_chapter:
            marathi_chapter = Chapter(
                id="chp-marathi-bhitra-kutra",
                subject_id="sub-marathi-7",
                class_level="Class 7",
                title="भित्रा कुत्रा",
                summary=(
                    "एका गावात भुलू नावाचा भित्रा कुत्रा राहत होता. पावसाळी रात्री त्याने "
                    "आपली भीती बाजूला ठेवली आणि मुलांना वाचवले."
                ),
                language="mr",
                ncert_ref="Class 7 Marathi · गद्य",
                emoji="",
                published=True,
                sort_order=3,
            )
            db.add(marathi_chapter)
            db.flush()
        else:
            marathi_chapter.subject_id = "sub-marathi-7"
            marathi_chapter.language = "mr"
        marathi_chapter.teacher_id = language_teacher.id
        marathi_chapter.visibility = "class"
        _upsert_questions(db, marathi_chapter, MARATHI_QUESTIONS)

        # The first Hindi draft was a grammar chapter. Remove it from databases
        # that already seeded it, but never touch a chapter a student used or a
        # teacher assigned.
        retired = db.get(Chapter, "chp-hindi-sangya")
        if retired:
            used = db.scalar(
                select(LearningSession.id)
                .where(LearningSession.chapter_id == retired.id)
                .limit(1)
            )
            assigned = db.scalar(
                select(Assignment.id)
                .where(Assignment.chapter_id == retired.id)
                .limit(1)
            )
            uploaded = db.scalar(
                select(MaterialImage.id)
                .where(MaterialImage.chapter_id == retired.id)
                .limit(1)
            )
            if not used and not assigned and not uploaded:
                questions = list(
                    db.scalars(
                        select(Question).where(Question.chapter_id == retired.id)
                    )
                )
                for question in questions:
                    db.execute(
                        delete(QuestionProgress).where(
                            QuestionProgress.question_id == question.id
                        )
                    )
                    db.execute(
                        delete(Turn).where(Turn.question_id == question.id)
                    )
                    db.execute(
                        delete(Observation).where(
                            Observation.question_id == question.id
                        )
                    )
                    db.delete(question)
                db.delete(retired)
                db.flush()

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


def sync_authored_questions() -> int:
    """Carry authored question changes into an existing database.

    This is the content-sync seam, separate from demo fixtures. It runs from
    ``init_db()`` so the API and the nightly prewarm both see the current
    revision. Only seed-owned rows below ``QUESTION_CONTENT_VERSION`` are
    touched: a teacher edit or an uploaded chapter is never overwritten.

    Returns the number of rows created or updated.
    """
    authored = (
        ("chp-nutrition", QUESTIONS),
        ("chp-hindi-eidgah", HINDI_QUESTIONS),
        ("chp-marathi-bhitra-kutra", MARATHI_QUESTIONS),
    )
    db = SessionLocal()
    try:
        changed = 0
        for chapter_id, questions in authored:
            chapter = db.get(Chapter, chapter_id)
            if chapter is None:
                continue
            for data in questions:
                question = db.get(Question, data["id"])
                if question is None:
                    question = Question(
                        id=data["id"],
                        chapter_id=chapter_id,
                        origin="seed",
                    )
                    db.add(question)
                elif not _is_seed_owned(question):
                    continue
                elif int(question.content_version or 0) >= QUESTION_CONTENT_VERSION:
                    continue
                _apply_question_fields(question, data, chapter_id)
                changed += 1
        if changed:
            db.commit()
        return changed
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo_data()
    print("Seeded MySenpai demo data.")
