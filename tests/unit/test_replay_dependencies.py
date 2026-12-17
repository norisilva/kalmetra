import sys
import subprocess


def test_the_replay_engine_knows_no_game_and_no_adapter():
    loaded = subprocess.run(
        [sys.executable, "-c", "import sys, kalmetra.application.replay; print('\\n'.join(sys.modules))"],
        capture_output=True, text=True, check=True).stdout.split()

    assert not [name for name in loaded if name.startswith(("kalmetra.games", "kalmetra.adapters", "kalmetra.care"))]
