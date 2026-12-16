import sys

from kalmetra.care.adapters.sound.default_output import default_output_id


def test_it_answers_or_says_it_does_not_know():
    answer = default_output_id()
    assert answer is None or (sys.platform == "win32" and answer == default_output_id() and len(answer) > 10)
