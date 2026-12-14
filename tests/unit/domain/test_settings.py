import pytest

from kalmetra.domain.settings import InvalidSettings, Settings


def test_by_default_kalmetra_listens_alone_on_the_game_port_and_leaves_the_game_alone():
    assert Settings() == Settings(telemetry_port=20777, forward_port=None, configure_game=False)


def test_with_another_program_kalmetra_passes_the_packets_on_to_its_port():
    settings = Settings(telemetry_port=20778, forward_port=20777)

    assert settings.forward_port == 20777


@pytest.mark.parametrize("ports", [{"telemetry_port": 0}, {"telemetry_port": 65536}, {"forward_port": 0},
                                   {"telemetry_port": True}, {"forward_port": "20777"}])
def test_a_port_outside_1_to_65535_is_refused(ports):
    with pytest.raises(InvalidSettings) as refused:
        Settings(**ports)

    assert refused.value.code == "invalid-port"


@pytest.mark.parametrize("choice", ["yes", 1, None])
def test_setting_up_the_game_is_a_yes_or_no(choice):
    with pytest.raises(InvalidSettings) as refused:
        Settings(configure_game=choice)

    assert refused.value.code == "invalid-choice"


def test_kalmetra_cannot_pass_packets_on_to_its_own_port():
    with pytest.raises(InvalidSettings) as refused:
        Settings(telemetry_port=20777, forward_port=20777)

    assert refused.value.code == "same-port"
