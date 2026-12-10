"""Dec 1-2: the default mic sent only zeros ('background noise 0') and Hikari couldn't hear him."""
import config
from audio import recorder


def test_good_mic_is_kept(monkeypatch):
    monkeypatch.setattr(config, "MIC_DEVICE", None)
    monkeypatch.setattr(recorder, "_level", lambda d, seconds=0.4: 300.0)
    assert recorder.check_mic() and config.MIC_DEVICE is None


def test_silent_mic_switches_to_one_that_hears(monkeypatch):
    monkeypatch.setattr(config, "MIC_DEVICE", None)
    levels = {None: 0.0, 1: 0.0, 2: 120.0}
    monkeypatch.setattr(recorder, "_level", lambda d, seconds=0.4: levels[d])
    monkeypatch.setattr(recorder.sd, "query_devices", raising=False, value=lambda: [
        {"name": "Speakers", "max_input_channels": 0},
        {"name": "Muted mic", "max_input_channels": 1},
        {"name": "Headset mic", "max_input_channels": 1}])
    assert recorder.check_mic() and config.MIC_DEVICE == 2


def test_all_silent_says_so(monkeypatch, capsys):
    monkeypatch.setattr(config, "MIC_DEVICE", None)
    monkeypatch.setattr(recorder, "_level", lambda d, seconds=0.4: 0.0)
    monkeypatch.setattr(recorder.sd, "query_devices", raising=False, value=lambda: [{"name": "Mic", "max_input_channels": 1}])
    assert not recorder.check_mic()
    assert "Privacy" in capsys.readouterr().out


def test_dither_only_mic_counts_as_silent(monkeypatch):
    """Dec 10: after a driver crash the mic sent +-1 dither ('background noise 0'), which passed the
    old 'any non-zero sample' check, and Hikari heard nothing for hours."""
    monkeypatch.setattr(config, "MIC_DEVICE", None)
    levels = {None: 2.0, 1: 300.0}
    monkeypatch.setattr(recorder, "_level", lambda d, seconds=0.4: levels[d])
    monkeypatch.setattr(recorder.sd, "query_devices", raising=False, value=lambda: [
        {"name": "Dead mic", "max_input_channels": 1}, {"name": "Real mic", "max_input_channels": 1}])
    assert recorder.check_mic() and config.MIC_DEVICE == 1
