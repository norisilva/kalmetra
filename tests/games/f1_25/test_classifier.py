import json
from importlib.resources import files

import pytest

from kalmetra.domain.recording import SessionCategory, SessionDetails
from kalmetra.games.f1_25.classifier import CARS, SESSION_TYPES, TRACKS, F125SessionClassifier
from kalmetra.games.f1_25.game import F125Game
from kalmetra.games.f1_25.packets import F1PacketType, PacketHeader

SESSION_BODY_BYTES = 897  # 926-byte session packet in the 2026 document, minus the 29-byte header
NETWORK_GAME_OFFSET = 125  # after 19 bytes of session fields, 21 marshal zones of 5 bytes and the safety car status


def session_packet(session_type=15, track=29, formula=13, online=False, packet_type=F1PacketType.SESSION) -> bytes:
    header = PacketHeader.from_values(2026, 26, 1, 0, 1, packet_type, 0xBC66, 0.0, 0, 0, 0, 255).to_bytes()
    body = bytearray(SESSION_BODY_BYTES)
    body[6], body[7], body[8] = session_type, track & 0xFF, formula
    body[NETWORK_GAME_OFFSET] = int(online)
    return header + bytes(body)


def classify(*packets: bytes) -> SessionDetails | None:
    classifier = F125SessionClassifier()
    for packet in packets:
        classifier.observe(packet)
    return classifier.details()


def test_an_offline_race_at_jeddah_with_the_f1_26_car():
    assert classify(session_packet()) == SessionDetails(
        category=SessionCategory.RACE, session_type="race", track="jeddah", online=False, extras=(("car", "f1-26"),)
    )


def test_an_online_one_shot_qualifying_with_the_generic_car():
    details = classify(session_packet(session_type=9, track=30, formula=3, online=True))

    assert (details.category, details.session_type, details.track, details.online, details.extras) == (
        SessionCategory.QUALIFYING, "one-shot-qualifying", "miami", True, (("car", "f1-generic"),)
    )


def test_the_majority_decides_not_the_first_packet():
    # Measured: the first session packet of an online qualifying came with every field at zero.
    default_first = session_packet(session_type=0, track=0, formula=0, online=False)

    details = classify(default_first, *[session_packet(session_type=9, track=2, formula=3, online=True)] * 5)

    assert (details.session_type, details.track, details.online) == ("one-shot-qualifying", "shanghai", True)


def test_a_session_without_session_packets_is_not_classified():
    assert classify(session_packet(packet_type=F1PacketType.LAP_DATA)) is None


def test_a_truncated_session_packet_is_ignored():
    assert classify(session_packet()[:100]) is None


def test_unknown_codes_keep_their_number():
    details = classify(session_packet(session_type=0, track=99, formula=77))

    assert (details.category, details.session_type, details.track, details.extras) == (
        SessionCategory.UNKNOWN, "unknown", "track-99", (("car", "car-77"),)
    )


@pytest.mark.parametrize(
    ("session_type", "category"),
    [(1, SessionCategory.PRACTICE), (4, SessionCategory.PRACTICE), (5, SessionCategory.QUALIFYING),
     (9, SessionCategory.QUALIFYING), (10, SessionCategory.QUALIFYING), (14, SessionCategory.QUALIFYING),
     (15, SessionCategory.RACE), (17, SessionCategory.RACE), (18, SessionCategory.TIME_TRIAL)],
)
def test_every_session_type_falls_in_a_category(session_type, category):
    assert classify(session_packet(session_type=session_type)).category is category


def test_codes_never_contain_the_file_name_separator():
    codes = [*SESSION_TYPES.values(), *TRACKS.values(), *CARS.values()]

    assert [code for code in codes if "_" in code] == []


def test_each_recording_gets_its_own_classifier():
    game = F125Game()

    assert game.new_classifier() is not game.new_classifier()


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_every_code_has_a_name_in_every_language(language):
    messages = json.loads(files("kalmetra.games.f1_25.locales").joinpath(f"{language}.json").read_text("utf-8"))
    codes = [f"f1_25.session_type.{c}" for c in [*SESSION_TYPES.values(), "unknown"]]
    codes += [f"f1_25.track.{c}" for c in TRACKS.values()] + [f"f1_25.car.{c}" for c in CARS.values()]

    assert [code for code in codes if code not in messages] == []
