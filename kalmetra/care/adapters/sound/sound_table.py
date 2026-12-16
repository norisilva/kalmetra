from kalmetra.care.adapters.sound.tones import Beep

_ERS_CHORD = (1175.0, 1760.0)

SOUNDS: dict[str, tuple[Beep, ...]] = {
    "start_light": (Beep((1000.0,), 0.12),),
    "lights_out": (Beep((1000.0,), 0.4),),
    "attention": (Beep((1320.0,), 0.07, 0.05), Beep((1320.0,), 0.07, 0.05), Beep((1320.0,), 0.07)),
    "blue": (Beep((660.0,), 0.09), Beep((880.0,), 0.09)),
    "pit": (Beep((440.0,), 0.15, 0.1), Beep((440.0,), 0.15)),
    "overtake_aid": (Beep(_ERS_CHORD, 0.12, 0.08, fades=True), Beep(_ERS_CHORD, 0.12, fades=True)),
    "rules": (Beep((330.0,), 0.2),),
}

SOUND_OF_ALERT = {
    "care.alert.start_light": "start_light",
    "care.alert.lights_out": "lights_out",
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
}
