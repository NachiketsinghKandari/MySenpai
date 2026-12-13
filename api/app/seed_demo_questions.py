"""The three-question Nutrition demo.

Meera assigns it to Aryan. Each question is tuned so a rehearsed spoken answer
lands on a different ending: a clean complete, a partial that earns a cue, and
a misconception that gets corrected. See ``seed_demo_data`` for the chapter
and assignment that carry it.
"""

from __future__ import annotations

from .seed_helpers import chunks as _chunks

# The three-question demo Meera assigns to Aryan. Each question is tuned so a
# rehearsed spoken answer lands on a different ending: a clean complete, a
# partial that earns a cue, and a misconception that gets corrected. The whole
# point is to show the tutor reading the answer and the child reading it back,
# not to be a second full chapter.
DEMO_QUESTIONS: list[dict] = [
    {
        "id": "q-demo-photosynthesis",
        "number": 1,
        "kind": "recall",
        "prompt": "What is photosynthesis?",
        "prompt_hi": "प्रकाश संश्लेषण क्या है?",
        "prompt_hinglish": "Photosynthesis kya hota hai?",
        "expected_answer": (
            "Photosynthesis is the process in which green plants use sunlight, carbon dioxide "
            "and water to make their own food and release oxygen."
        ),
        "recall_chunks": _chunks(
            (
                "plants make their own food",
                [
                    "make their own food",
                    "make food",
                    "make their food",
                    "prepare their food",
                    "khaana banate",
                ],
                "make their own food",
            ),
            ("uses sunlight", ["sunlight", "sun light", "suraj ki roshni"], "sunlight"),
            (
                "takes in carbon dioxide",
                ["carbon dioxide", "co2", "carbon di oxide"],
                "carbon dioxide",
            ),
            ("takes in water", ["water", "h2o"], "water"),
            ("releases oxygen", ["release oxygen", "releases oxygen", "oxygen", "o2"], "oxygen"),
        ),
        "key_points": [
            "plants make their own food",
            "uses sunlight",
            "takes in carbon dioxide",
            "takes in water",
            "releases oxygen",
        ],
        "traps": [
            {
                "wrong_claim": "Plants get their food from the soil.",
                "accepts": ["plants get food from soil", "food from soil"],
                "correction": (
                    "Plants make food in their leaves. The soil gives water and minerals, "
                    "not ready-made food."
                ),
            }
        ],
    },
    {
        "id": "q-demo-oxygen",
        "number": 2,
        "kind": "recall",
        "prompt": "What is released during photosynthesis?",
        "prompt_hi": "प्रकाश संश्लेषण में क्या निकलता है?",
        "prompt_hinglish": "Photosynthesis mein kya release hota hai?",
        "expected_answer": "Oxygen is released during photosynthesis.",
        "recall_chunks": _chunks(
            (
                "releases oxygen",
                ["oxygen", "o2", "oxygen gas", "ऑक्सीजन"],
                "oxygen",
            ),
        ),
        "key_points": ["releases oxygen"],
        "traps": [
            {
                "wrong_claim": "Carbon dioxide is released during photosynthesis.",
                "accepts": [
                    "carbon dioxide is released",
                    "releases carbon dioxide",
                    "carbon dioxide nikalta hai",
                ],
                "correction": (
                    "Carbon dioxide is taken in, not released. The gas that leaves the leaf "
                    "is oxygen."
                ),
            }
        ],
    },
    {
        "id": "q-demo-chloroplast",
        "number": 3,
        "kind": "recall",
        "prompt": "What is chloroplast?",
        "prompt_hi": "क्लोरोप्लास्ट क्या है?",
        "prompt_hinglish": "Chloroplast kya hai?",
        "expected_answer": (
            "Chloroplast is the green structure inside a plant cell that contains chlorophyll "
            "and captures sunlight to make food."
        ),
        "recall_chunks": _chunks(
            (
                "green structure in the cell",
                [
                    "green structure",
                    "green part of the cell",
                    "green part of cell",
                    "green part",
                    "cell mein green",
                ],
                "the green structure in the cell",
            ),
            (
                "contains chlorophyll",
                [
                    "contains chlorophyll",
                    "has chlorophyll",
                    "chlorophyll present",
                    "chlorophyll hota hai",
                ],
                "chlorophyll",
            ),
            (
                "captures sunlight",
                [
                    "captures sunlight",
                    "absorbs sunlight",
                    "traps sunlight",
                    "catch sunlight",
                    "sunlight",
                ],
                "sunlight",
            ),
        ),
        "key_points": [
            "green structure in the cell",
            "contains chlorophyll",
            "captures sunlight",
        ],
        "traps": [],
        "follow_up": "Which part of the leaf has the most chloroplasts?",
    },

]
