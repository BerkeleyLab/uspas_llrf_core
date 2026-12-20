import numpy as np
import pytest

from uspas_llrf_core.model.cavity import Cavity
from uspas_llrf_core.utils import cav_config


@pytest.mark.parametrize('conf', sorted(cav_config))
def test_cavity_response(conf):
    """The IF band-pass peaks at the IF with the loaded bandwidth (lti.ipynb)."""
    cav = Cavity(conf)
    bw = cav.alpha / np.pi  # full 3 dB bandwidth in Hz
    f = (cav.f_if + 2 * bw * np.linspace(-1, 1, 40001)) / cav.fs
    _, h = cav.system_z.freqresp(2 * np.pi * f)
    h = np.abs(h)
    assert abs(f[np.argmax(h)] - cav.f_if / cav.fs) < 1e-5
    assert h.max() == pytest.approx(1.0, rel=1e-3)
    band = f[h > np.sqrt(.5)] * cav.fs
    assert band[-1] - band[0] == pytest.approx(bw, rel=0.02)


def test_cavity_step():
    """Sample by sample (lfilter) equals the whole-array response."""
    cav = Cavity('ALSU')
    u = np.cos(2 * np.pi * cav.f_if / cav.fs * np.arange(200))
    y = np.array([cav.step(x) for x in u])
    ref = np.squeeze(__import__('scipy.signal').signal.dlsim(cav.system_z, u)[1])
    assert np.allclose(y, ref)
