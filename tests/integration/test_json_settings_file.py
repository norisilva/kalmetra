import json

from kalmetra.adapters.outbound.settings.json_file import JsonSettingsFile
from kalmetra.domain.settings import Settings


def test_without_a_file_the_defaults_apply(tmp_path):
    assert JsonSettingsFile(tmp_path / "settings.json").load() == Settings()


def test_saved_settings_are_loaded_back(tmp_path):
    store = JsonSettingsFile(tmp_path / "Kalmetra" / "settings.json")
    settings = Settings(telemetry_port=20778, forward_port=20777, configure_game=True)

    store.save(settings)

    assert store.load() == settings
    assert json.loads((tmp_path / "Kalmetra" / "settings.json").read_text(encoding="utf-8")) == {
        "version": 1, "telemetry_port": 20778, "forward_port": 20777, "configure_game": True}


def test_the_defaults_are_the_recorded_games(tmp_path):
    store = JsonSettingsFile(tmp_path / "settings.json", defaults=Settings(telemetry_port=9999))

    assert store.load() == Settings(telemetry_port=9999)


def test_a_damaged_file_falls_back_to_the_defaults(tmp_path):
    for content in ("{not json", '{"telemetry_port": 0}', "[]", '{"telemetry_port": "x"}'):
        (tmp_path / "settings.json").write_text(content, encoding="utf-8")

        assert JsonSettingsFile(tmp_path / "settings.json").load() == Settings()


def test_a_setting_missing_from_the_file_keeps_its_default(tmp_path):
    (tmp_path / "settings.json").write_text('{"configure_game": true}', encoding="utf-8")

    assert JsonSettingsFile(tmp_path / "settings.json").load() == Settings(configure_game=True)


def test_saving_leaves_no_temporary_file(tmp_path):
    JsonSettingsFile(tmp_path / "settings.json").save(Settings())

    assert [path.name for path in tmp_path.iterdir()] == ["settings.json"]
