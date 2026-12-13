from pathlib import Path

from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from dataclasses import replace

from kalmetra.domain.recording import EndReason, RecordedSession, RecordingKey, SessionCategory, SessionDetails
from kalmetra.i18n.translator import load_translator
from kalmetra.main import LOCALE_PACKAGES


def reporter_for(language: str) -> tuple[ConsoleReporter, list[str]]:
    lines: list[str] = []
    return ConsoleReporter(load_translator(language, LOCALE_PACKAGES), lines.append), lines


def saved_session() -> RecordedSession:
    return RecordedSession(
        key=RecordingKey("f1_25", 0xAB, "00000000000000ab"),
        location=str(Path("recordings") / "race.f1pcap"),
        packet_count=555_243,
        started_at=1000.0,
        ended_at=1000.0 + 22 * 60 + 18,
        end_reason=EndReason.FINAL_RESULTS,
    )


def test_saved_session_reports_file_size_duration_and_reason():
    reporter, lines = reporter_for("en")

    reporter.recording_saved(saved_session())

    assert lines == ["Saved race.f1pcap: 555,243 packets, 22:18 (final results)."]


def test_messages_follow_the_chosen_language():
    reporter, lines = reporter_for("pt-BR")

    reporter.recording_saved(saved_session())

    assert "resultado final" in lines[0]


def test_started_session_shows_the_game_name_and_session_label():
    reporter, lines = reporter_for("en")

    reporter.recording_started(RecordingKey("f1_25", 0xAB, "00000000000000ab"))

    assert lines == ["Recording session 00000000000000ab (F1 25)."]


def test_stop_summary_reports_every_counter():
    reporter, lines = reporter_for("en")

    reporter.stopped(received=1200, dropped=0, ignored=45, receive_errors=2)

    assert lines == ["Stopped. 1,200 packets received, 0 dropped, 45 outside a session or in another format, "
                     "2 receive errors."]


def test_failure_is_reported_in_the_chosen_language():
    reporter, lines = reporter_for("pt-BR")

    reporter.failed(OSError(28, "No space left on device"))

    assert "No space left on device" in lines[0] and lines[0].startswith("A gravação parou")


def test_failure_to_save_several_recordings_lists_each_cause():
    reporter, lines = reporter_for("en")

    reporter.failed(ExceptionGroup("internal", [OSError("disk full"), PermissionError("file locked")]))

    assert "disk full; file locked" in lines[0] and "internal" not in lines[0]


def test_a_recording_in_use_is_reported_as_skipped():
    reporter, lines = reporter_for("en")

    reporter.recovery_in_use(Path("recordings") / "race.f1pcap.part")

    assert lines == ["Skipped race.f1pcap.part: another Kalmetra is already using it."]


def test_a_failed_recovery_names_the_file_and_the_error():
    reporter, lines = reporter_for("en")

    reporter.recovery_failed(Path("recordings") / "race.f1pcap.part", OSError("disk full"))

    assert lines[0].startswith("Could not recover race.f1pcap.part: disk full.")


JEDDAH_RACE = SessionDetails(SessionCategory.RACE, "race", "jeddah", online=False, extras=(("car", "f1-26"),))


def classified(details: SessionDetails) -> RecordedSession:
    session = saved_session()
    return replace(session, key=replace(session.key, game_id="f1_25"), details=details)


def test_a_classified_session_says_what_it_was():
    reporter, lines = reporter_for("en")

    reporter.recording_saved(classified(JEDDAH_RACE))

    assert lines == ["Saved race.f1pcap: Race, Jeddah, F1 26 car, offline. 555,243 packets, 22:18 (final results)."]


def test_the_session_description_follows_the_chosen_language():
    reporter, lines = reporter_for("pt-BR")

    reporter.recording_saved(classified(JEDDAH_RACE))

    assert "Corrida, Jeddah, carro F1 26, offline." in lines[0]


def test_codes_without_a_name_are_shown_as_they_are():
    reporter, lines = reporter_for("en")

    reporter.recording_saved(classified(replace(JEDDAH_RACE, track="track-99", online=True)))

    assert "Race, track-99, F1 26 car, online." in lines[0]
