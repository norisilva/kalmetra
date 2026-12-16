from kalmetra.care.adapters.sound.tones import Beep, render
from kalmetra.care.domain.alerts import Side

_ERS_CHORD = (1175.0, 1760.0)

SOUNDS: dict[str, tuple[Beep, ...]] = {
    "start_light": (Beep((1000.0,), 0.12),),
    "lights_out": (Beep((1000.0,), 0.4),),
    "alongside": (Beep((1760.0,), 0.05, 0.06),),
    "attention": (Beep((1320.0,), 0.07, 0.05), Beep((1320.0,), 0.07, 0.05), Beep((1320.0,), 0.07)),
    "blue": (Beep((660.0,), 0.09), Beep((880.0,), 0.09)),
    "pit": (Beep((440.0,), 0.15, 0.1), Beep((440.0,), 0.15)),
    "overtake_aid": (Beep(_ERS_CHORD, 0.12, 0.08, fades=True), Beep(_ERS_CHORD, 0.12, fades=True)),
    "rules": (Beep((330.0,), 0.2),),
    "break": (Beep((523.0,), 0.3, 0.05, fades=True), Beep((392.0,), 0.5, fades=True)),
}

_ONE_EAR_AT_A_TIME = frozenset({"alongside"})  # in both at once it would not say that there are two cars


def samples_of(sound: str, side: Side, volume: int) -> bytes:
    beeps = SOUNDS[sound]
    if side is Side.BOTH and sound in _ONE_EAR_AT_A_TIME:
        return render(beeps, Side.LEFT, volume) + render(beeps, Side.RIGHT, volume)
    return render(beeps, side, volume)


SOUND_OF_ALERT = {
    "care.alert.start_light": "start_light",
    "care.alert.lights_out": "lights_out",
    "care.alert.car_alongside": "alongside",
    "care.alert.red_flag": "attention",
    "care.alert.safety_car": "attention",
    "care.alert.virtual_safety_car": "attention",
    "care.alert.yellow_flag": "attention",
    "care.alert.blue_flag": "blue",
    "care.alert.pit_speeding": "pit",
    "care.alert.pit_limiter_on": "pit",
    "care.alert.overtake_aid": "overtake_aid",
    "care.alert.penalty_pending": "rules",
    "care.alert.track_limit_warning": "rules",
    "care.alert.lap_invalidated": "rules",
    "care.alert.break_reminder": "break",
}
