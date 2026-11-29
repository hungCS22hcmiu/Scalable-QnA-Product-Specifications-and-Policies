"""ADR-038: the served prompt states each case the facts give, and finalize() keeps a real answer.

finalize() serves the fixed fallback sentence (flag True, never cached) only when nothing real
is left after dropping every clause that refuses: the NO_ANSWER sentinel, or a refusal in the
model's own words ("the facts do not mention ..."). A cached own-words refusal would be reused
for a later paraphrase the facts DO answer; a hedged two-case answer thrown away is an answer
the customer should have had. The pinned sentinel and ordinary-answer cases live in
test_generate_prompt.py.
"""

import pytest

from rag import generate


def test_the_prompt_asks_for_each_case_and_keeps_the_sentinel():
    p = generate._SYSTEM_PROMPT
    assert "state each case briefly" in p
    assert "reply with exactly: NO_ANSWER" in p


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        (
            "New laptops within 30 days; renewed within 90 days. NO_ANSWER",
            "New laptops within 30 days; renewed within 90 days.",
        ),
        (
            "New laptops can be returned within 30 days.\nNO_ANSWER",
            "New laptops can be returned within 30 days.",
        ),
        (
            "The product does not mention other sizes; however, it folds flat for travel.",
            "however, it folds flat for travel.",
        ),
    ],
)
def test_a_real_answer_survives_a_refusing_clause(text, kept):
    assert generate.finalize(text) == (kept, False)


@pytest.mark.parametrize(
    "text",
    [
        "This information is not provided.",
        "No, the product description does not mention any option to add memory.",
        "The provided facts do not mention a measurement of the distance.",
        "The product description does not specifically state if it can be worn while sleeping.",
        "There is no information about the warranty.",
        "Nothing explicitly states the weight.",
        "Yes. NO_ANSWER",
    ],
)
def test_an_own_words_refusal_becomes_the_fallback(text):
    assert generate.finalize(text) == (generate.FALLBACK_ANSWER, True)


@pytest.mark.parametrize(
    "text",
    [
        "No, it does not work because the product is designed for Xbox 360, not Xbox One.",
        "New laptops within 30 days; renewed laptops within 90 days.",
    ],
)
def test_a_negative_answer_is_not_a_refusal(text):
    assert generate.finalize(text) == (text, False)
