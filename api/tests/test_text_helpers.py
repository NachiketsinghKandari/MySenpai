from __future__ import annotations


def test_indic_matras_and_viramas_survive_normalization():
    from app.services.text import normalize

    assert normalize("कुत्र्याचे नाव") == "कुत्र्याचे नाव"
    assert normalize("हामिद और दादी अमीना") == "हामिद और दादी अमीना"
    # A danda is punctuation, not part of the word.
    assert normalize("गोष्ट संपली।") == "गोष्ट संपली"


def test_a_partial_marathi_answer_does_not_match_the_full_label():
    from app.services.dialogue import phrase_present

    label = "कुत्र्याचे नाव भुलू"
    assert not phrase_present("गोष्टीतील कुत्र्याचे नाव", label)
    assert phrase_present("गोष्टीतील कुत्र्याचे नाव भुलू होते", label)
