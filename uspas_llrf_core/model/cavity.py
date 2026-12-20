"""The RF cavity as a discrete LTI system at the IF (doc/lti.ipynb).

No simulator needed: numpy and scipy only, so a notebook can use it
directly. plant.py's CAV is this model as a cocotb element.
"""
import numpy as np
from scipy import signal

from ..utils import cav_config, dsp_config


class Cavity:
    """Model of an RF cavity: a band-pass filter at the IF, as an IIR filter.

    Args:
        conf (str): application key (FSET) of cav_config, such as 'ALSU'
        dsp (dict): the DSP configuration (dsp_config[...]): DSP_CLK_CYCLE,
            NUM_DDS, DEN_DDS; default dsp_config[conf]
    """

    def __init__(self, conf: str = 'LEMP', dsp: dict = None) -> None:
        for k, v in cav_config[conf].items():
            setattr(self, k, v)
        if dsp is None:
            dsp = dsp_config[conf]
        self.conf = conf
        self.Ql = self.Q0 / (1 + self.beta)
        self.alpha = np.pi * self.f0 / self.Ql

        self.fs = 1e9 / dsp['DSP_CLK_CYCLE']
        self.f_if = dsp['NUM_DDS'] / dsp['DEN_DDS'] * self.fs

        self.system_z = self.create_sys_z()
        self.zi = np.zeros(len(self.system_z.den) - 1)

    def create_sys_z(self):
        """Model cavity in IF frequency as an IIR digital filter. See lti.ipynb

        Returns:
           scipy.signal._ltisys.TransferFunctionDiscrete : digital system
        """
        T = 1 / self.fs
        B = 2 * self.alpha  # bandwidth in rad/s
        omega_0 = 2 * np.pi * self.f_if  # center frequency in rad / s
        omega_norm = omega_0 / self.fs

        # Prewarp the center frequency omega_0
        omega_0_warped = 2 * self.fs * np.tan(omega_0 / (2 * self.fs))
        B_warped = B * omega_0_warped / omega_0

        # compensate bilinear transform bandwidth
        B_warped /= np.sin(omega_norm) / omega_norm

        # Create the Transfer Function in the s-domain
        # with Pre-warped Parameters
        # Numerator [B_warped * s^1, B_warped * s^0]
        num = [B_warped, 0]
        # Denominator [s^2, B_warped * s^1, omega_0_warped^2]
        den = [1, B_warped, omega_0_warped**2]

        # Convert the transfer function from s-domain to z-domain
        #  using bilinear transform
        num_z, den_z = signal.bilinear(num, den, fs=self.fs)

        # Create the discrete-time transfer function
        return signal.TransferFunction(num_z, den_z, dt=T)

    def __repr__(self):
        return (
            f'Config:        {self.conf:>8s}\n'
            f'Q_L:           {self.Ql:8.1f}\n'
            f'Center freq:   {self.f0 / 1e6:8.1f} MHz\n'
            f'half bandwidth:{self.alpha / 2e3 / np.pi:8.1f} kHz\n'
            f'F_if:          {self.f_if / 1e6:8.1f} MHz\n'
            f'F_adc:         {self.fs / 1e6:8.1f} MHz\n'
            f'system_z:      {self.system_z}')

    def step(self, in_val):
        """ simulate the cavity response as an IIR filter,
            sample by sample"""
        y, self.zi = signal.lfilter(
            self.system_z.num, self.system_z.den, x=[in_val], zi=self.zi)
        return y[0]
