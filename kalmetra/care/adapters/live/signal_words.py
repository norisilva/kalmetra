from enum import Enum

from kalmetra.care.domain.alerts import Topic

MOMENTS = {Topic.START_LIGHTS: "start_light", Topic.LIGHTS_OUT: "lights_out", Topic.RED_FLAG: "red_flag"}


def word_of(value: object) -> object:
    return value.name.lower() if isinstance(value, Enum) else value
