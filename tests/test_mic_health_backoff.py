"""Dec 17 log fixes: quiet-room 'dead' backs off; room hub quick commands skip the model."""
import mic_health


def test_false_alarm_backs_off_and_speech_resets():
    m = mic_health.MicHealth(dead_seconds=60)
    m.false_alarm()
    m.false_alarm()
    assert m.dead_seconds == 240
    for _ in range(100):
        m.false_alarm()
    assert m.dead_seconds == mic_health.DEAD_MAX_SECONDS
    m.turn("turn the lights off")
    assert m.dead_seconds == 60


def test_hub_note_is_light():
    import room_hub
    from brain import llm
    assert llm._light_note(room_hub.HUB_NOTE)
    assert not llm._light_note(room_hub.HUB_NOTE + "[Something else]\n")
