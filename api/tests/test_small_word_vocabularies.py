"""Pin the small-word vocabularies against each other (docs section 1.7).

The table below was derived by running the sets at HEAD, not copied from
prose. Columns: ``STOPWORDS`` membership, filler-drop under
``content_words``, en ``dangling_glue``, en slot stopwords, and
``recast._stop``.
"""

from __future__ import annotations

import pytest

from app.tutor.language.registry import profile_for
from app.tutor.pedagogy import recast
from app.tutor.pedagogy.slot_correction import slot_stopwords_for
from app.tutor.text_utils import STOPWORDS, content_words

# word, in STOPWORDS, filler-dropped, en dangling glue, en slot stop, recast stop
MATRIX = [
    ("which", False, True, True, True, False),
    ("where", False, True, False, True, False),
    ("when", False, True, False, True, False),
    ("what", False, True, False, False, False),
    ("in", True, True, True, True, True),
    ("their", True, True, True, True, True),
    ("own", False, False, False, True, False),
    ("them", True, True, False, True, True),
    ("this", False, True, True, True, False),
    ("these", False, True, True, True, False),
    ("those", False, True, True, True, False),
    ("than", False, True, True, True, False),
    ("not", False, True, False, False, False),
    ("no", False, True, False, False, False),
    ("still", False, False, False, False, False),
    ("into", False, False, True, True, False),
    ("its", False, False, True, True, False),
    ("over", False, False, True, True, False),
    ("through", False, False, True, True, False),
    ("been", False, False, True, True, False),
    ("being", False, False, True, True, False),
    ("may", False, False, True, True, False),
    ("might", False, False, True, True, False),
    ("must", False, False, True, True, False),
    ("shall", False, False, True, True, False),
    ("should", False, False, True, True, False),
    ("it", True, True, False, True, True),
    ("the", True, True, True, True, True),
    ("a", True, True, True, True, True),
    ("is", True, True, True, True, True),
]


@pytest.mark.parametrize(
    "word,in_stop,filler,glue,slot,recast_stop",
    MATRIX,
    ids=[row[0] for row in MATRIX],
)
def test_small_word_matrix(word, in_stop, filler, glue, slot, recast_stop):
    assert (word in STOPWORDS) is in_stop
    assert (content_words(word) == []) is filler
    assert (word in profile_for("en").dangling_glue) is glue
    assert (word in slot_stopwords_for("en")) is slot
    assert recast._stop(word) is recast_stop


def test_stopwords_with_more_than_one_letter_are_all_filler():
    for word in STOPWORDS:
        if len(word) > 1:
            assert content_words(word) == [], word


def test_en_slot_stops_cover_glue_and_stopwords():
    assert set(profile_for("en").dangling_glue) | set(STOPWORDS) <= slot_stopwords_for("en")


def test_own_is_an_en_slot_stop_but_not_a_hi_slot_stop():
    assert "own" in slot_stopwords_for("en")
    assert "own" not in slot_stopwords_for("hi")
