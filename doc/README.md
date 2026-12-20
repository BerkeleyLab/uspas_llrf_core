# LLRF core: DSP and architecture

[[_TOC_]]

This is the documentation of the portable LLRF core (`uspas-llrf-core`): the DSP blocks, the feedback loop, their numerical models and tests. The system around it (the Marble+Zest platform, the designs, the firmware and the software) is documented in the [uspas_llrf repository](https://github.com/BerkeleyLab/uspas_llrf/blob/main/doc/README.md). For the register map and the IP generator see the [README](../README.md); for the loops' delay and settling see [loop_latency.md](loop_latency.md).

## DSP architecture

The core tasks of any LLRF controls are:
  * RX: Measure RF signal:
    - Frequency conversion to base-band;
    - Diagnostics and record waveforms;
  * Control:
    - Feedback control
    - Feed-forward control
    - System identification
    - Diagnostics and record waveforms;
  * TX: Drive RF signal:
    - Frequency conversion from base-band;
    - Diagnostics and record waveforms;
  * Trigger and interlocks

These tasks are abstracted in the following diagram, which highlights the core elements of each building blocks.
The same concept and architecture applies to other platforms such as the [RFSoC based LLRF System design at ALS](https://arxiv.org/abs/2510.13192).

![dsp architecture](./fig/dsp_arch.drawio.svg)

## Digital Signal Processing (DSP)

### Numerical Models for simulation

  A collection of LLRF DSP numerical models can be found in [uspas_llrf_core/model](../uspas_llrf_core/model), shared among all simulations: the building blocks (DDS, DDC, DUC, CORDIC, PI controller, CIC filters, the waveform recorder) in [dsp.py](../uspas_llrf_core/model/dsp.py), one IF channel through the loop (`LLRFLoop`) in [llrf_dsp.py](../uspas_llrf_core/model/llrf_dsp.py), the shell (`LLRFShell`) in [llrf_shell.py](../uspas_llrf_core/model/llrf_shell.py), the pulse generator and modulation tables in [pulse_modulator.py](../uspas_llrf_core/model/pulse_modulator.py).

  The complete feedback controller is modeled, and it can be used for `cocotb` simulation with cavity emulators, whose parameters are defined in [uspas_llrf_core/settings.json](../uspas_llrf_core/settings.json) (`cav_config`).
  The detailed cavity model co-simulation with discrete signal process is explained in [lti.ipynb](lti.ipynb) (the cavity is `Cavity` in [model/cavity.py](../uspas_llrf_core/model/cavity.py), which `plant.py` wraps for cocotb).
  The loops' delay (45 dsp clocks in the core), how their settling scales with the total loop delay, and what a faster `dsp_clk` buys: [loop_latency.md](loop_latency.md).

### IQ representation conventions

There are two conventions for IQ decomposition of a RF signal $y$ at carrier frequency $\omega$:

1. Positive carrier frequency:

   As described in [Wikipedia](https://en.wikipedia.org/wiki/In-phase_and_quadrature_components#Narrowband_signal_model),

   $$
   \begin{align*}
       y(t) &= (I + jQ) \cdot e^{j\omega t} \\
       \Re(y(t)) &= I\cos(\omega t) - Q\sin(\omega t)
   \end{align*}
   $$

   This convention is used in this repository.

2. Negative carrier frequency:

   $$
   \begin{align*}
       y(t) &= (I + jQ) \cdot e^{j-\omega t} \\
       \Re(y(t)) &= I\cos(\omega t) + Q\sin(\omega t)
   \end{align*}
   $$

   This convention is used in `bedrock/dsp` RTL modules.

### Digital Direct Synthesis (DDS)

Also known as NCO, it is used to generate a pair of sinusoidal signals at a single frequency, with a known starting phase.
The DSP implementation is shown in the following figure. It is consisted of a phase accumulator and a CORDIC for conversion from Polar to Rectangular coordinate.

* RTL implementation

  See [rtl/dsp/dds.v](../rtl/dsp/dds.v).

  ![DDS](./fig/dds.drawio.svg)

* Simulation

  See [rtl/tests/dds](../rtl/tests/dds).

### Digital Down-Conversion (DDC)

For high precision digitization, [Non-IQ direct digital down-conversion](https://accelconf.web.cern.ch/l06/papers/thp004.pdf) is used to avoid aliasing.

With the normalized ADC IF frequency $\omega_d = 2\pi\frac{f_{\text{IF,ADC}}}{f_\text{S}}$, the DDC NCO provides LO data streams of $\cos(n\omega_d)$ and $\sin(n\omega_d)$. Two measured successive samples are:

$$
\begin{pmatrix}
    x_{n-1} \\
    x
\end{pmatrix}
= \begin{pmatrix}
    \cos((n-1)\omega_d) & -\sin((n-1)\omega_d) \\
    \cos(n\omega_d)     & -\sin(n\omega_d)
\end{pmatrix}
\begin{pmatrix}
    I \\
    Q
\end{pmatrix}
$$

Solve $I$ and $Q$ using inverse matrix:

$$
\sin(\omega_d)
\begin{pmatrix}
    I \\
    Q
\end{pmatrix}
=\begin{pmatrix}
    \sin(n\omega_d)    & -\sin((n-1)\omega_d) \\
    \cos(n\omega_d)    & -\cos((n-1)\omega_d)
\end{pmatrix}
\begin{pmatrix}
    x_{n-1} \\
    x
\end{pmatrix}
$$

* RTL implementation

  RTL implementation is in [`noniq_ddc.v`](../rtl/dsp/noniq_ddc.v), where a serialized stream of IQ data is generated, with a gain of $\sin(\omega_d)$.

  An interpolation module `fiq_interp.v` is used to convert to parallel I and Q sample streams. A DC-blocking module `fwashout.v` is inserted before the `noniq_ddc.v`. The full DDC is packaged in [`ddc.v`](../rtl/dsp/ddc.v).

  ![DDC](./fig/ddc.drawio.svg)

* Simulation

  See [rtl/tests/ddc](../rtl/tests/ddc).

### Digital Up-Conversion (DUC)

A generic digital up-conversion scheme is implemented, in the `dac_clk` domain.

With the normalized DAC IF frequency $\omega = 2\pi\frac{f_{\text{IF,DAC}}}{f_\text{S}}$ and phase offset $\theta$, given a complex base band signal $e^{j\alpha}= I + jQ$, the up-converted signal $y$ is:

$$
\begin{align*}
    y &= e^{j\alpha} \cdot e^{j(\omega n + \theta)} \\
    &= (I + jQ) \cdot e^{j(\omega n + \theta)} \\
    &= I\cos(\omega n + \theta) - Q\sin(\omega n + \theta) + j\left( Q\cos(\omega n + \theta) + I\sin(\omega n + \theta) \right) \\
    \Re(y) &= I\cos(\omega n + \theta) - Q\sin(\omega n + \theta) \\
    \Im(y) &= Q\cos(\omega n + \theta) + I\sin(\omega n + \theta)
\end{align*}
$$

Equation in matrix form:

$$
\begin{pmatrix}
    I_y \\
    Q_y
\end{pmatrix}
=\begin{pmatrix}
    I & -Q \\
    Q & I
\end{pmatrix}
\begin{pmatrix}
    \cos(\omega n + \theta) \\
    \sin(\omega n + \theta)
\end{pmatrix}
$$

To avoid aliasing, condition $\omega \in (-\pi, \pi)$ is due to the [Nyquist–Shannon sampling theorem](https://en.wikipedia.org/wiki/Nyquist%E2%80%93Shannon_sampling_theorem).

When operating in the [under-sampling](https://en.wikipedia.org/wiki/Undersampling) scheme, the signal location at the first Nyquist zone must be calculated to derive the effective NCO frequency value.
The following figure illustrates two cases of modulation at carrier frequency $f_c$ with sampling frequency $f_s$:

![frequency conversion](./fig/freq_conversion.drawio.svg)

* First Nyquist zone: $0 \lt f_c \lt \frac{f_s}{2}$, see case (b).
* Second Nyquist zone: $\frac{f_s}{2} \lt f_c \lt f_s$, see case (c). The NCO frequency is set to be $-(f_s - f_c)$ or $-f_c$. This flip of sign is known as the spectral inversion due to [frequency folding](https://en.wikipedia.org/wiki/Nyquist_frequency#Folding_frequency) around the Nyquist frequency.

* RTL implementation

  In practice, this spectral inversion is implemented by simply flipping the sign of the $\sin(\omega n + \theta)$ for the LO to rotate in a counter clock wise direction.

  Many applications like LEMP and PIP-II LLRF use single-side-band modulation for analog up conversion from IF to RF. When this modulation
  is configured as the lower-side band modulation, it will result in a phase sign flip between IF and RF. This can be compensated by an additional register `tx_afe_spectral_flip`.
  To gurantee the correct phase sign including both digital and analog upconversion, the combined spectral flipping is applied by an XOR between the reigister `duc_spectral_flip` (digital) and `tx_afe_spectral_flip` (analog).

  ![digital up conversion](./fig/digital_up_conversion.drawio.svg)

* Simulation

  See [rtl/tests/duc](../rtl/tests/duc).

This approach is consistent with the NCO Modulator in many RF-DACs such as the [AD9174 (Figure 79)](https://www.analog.com/media/en/technical-documentation/data-sheets/AD9174.pdf), and the [AMD RFSoC](https://docs.amd.com/r/en-US/pg269-rf-data-converter/RF-DAC-Numerical-Controlled-Oscillator-and-Mixer) with its [NCO Setting](https://docs.amd.com/r/en-US/pg269-rf-data-converter/NCO-Frequency-Conversion), where a standalone NCO with configurable frequency and phase is instantiated, allowing 1st or 2nd Nyquist zone modulation. For 2nd Nyquist zone operation, most DACs has a Mix-Mode available to increase the amplitude response.

### Feedback controller

The loop is a classical PI controller in base band, with one complex input (the field) and one complex output (the drive), built from three levels:

* `dsp_core` ([rtl/dsp/dsp_core.v](../rtl/dsp/dsp_core.v)): a CORDIC converts the field from rectangular to polar form, where the rx phase offset is added; two parallel PI controllers (`pi_scalar`, [rtl/dsp/pi_scalar.v](../rtl/dsp/pi_scalar.v)) act on the amplitude and the phase (the phase wraps in the difference calculation); a second CORDIC converts the drive back to I/Q, where the tx phase offset is added.
* `loop_ctrl` ([rtl/core/loop_ctrl.sv](../rtl/core/loop_ctrl.sv)): one loop with its setpoints and its pulse. It adds the modulation (the tables and the sinusoid, see the Bode section) to the setpoints, adds two feed-forward tables to the controllers' outputs, and gates the drive with the pulse and the permit.
* `loops` ([rtl/core/loops.sv](../rtl/core/loops.sv)): one `loop_ctrl` per drive, with their registers and the tables' readback.

![feedback controller](./fig/dsp_core.drawio.svg)

The diagram shows `dsp_core` inside `loop_ctrl`; per loop, the setpoints, the feed-forward and the clamp are:

```
amp_sp = sat(amp_setpoint + amp_mod + sin), clamped to ±max_amp_setpoint in open loop
phs_sp = phs_setpoint + phs_mod + sin + phs_offset              (wraps)
drive  = PI(sp - measured) + ff                                 (closed loop)
drive  = sp + ff                                                (open loop)
```

* **Setpoints.** `amp_mod` and `phs_mod` are table entries played from the pulse start (the pulse's index); `sin` is the free-running sinusoid; `phs_offset` is a hook for a design (0 in the base shell).
* **Feed-forward.** Two tables (amplitude and phase, 4096 entries each) are read at the pulse index and added to the PI controllers' outputs in open and closed loop. A table of zeros, the state at boot, adds nothing.
* **Drive limit.** The amplitude drive, feed-forward included, is clamped to ±`max_amp_setpoint` in open and closed loop. In closed loop, while the clamp holds the drive, the integrator stops (anti-windup) rather than winding up.
* **Pulse gating.** The PI controllers are held in reset while the drive is off (between pulses, or without the permit), so every pulse starts from a cleared integrator. The reset is released when the pulse's modulated setpoints reach `dsp_core`.
* **Drive enable.** Each drive has a software enable register in the core (`soft_driveN_enable`, 1 at boot), and the design's permits are added by the shell (`drive_permit`).

* Simulation

  See [examples/llrf_loop](../examples/llrf_loop), and the bit-accurate tests of the PI controller (`PIController`) in [rtl/tests/pi_scalar](../rtl/tests/pi_scalar) and of the loop in [rtl/tests/loop_ctrl](../rtl/tests/loop_ctrl).

  [`cocotb`](https://docs.cocotb.org/en/stable/index.html) tests go through the test cases for various frequency settings, each with a test of RX, open loop and closed loop responses. They run in the continuous integration ([.gitlab-ci.yml](../.gitlab-ci.yml)).

### Loop transfer function (Bode plot)

Each loop's stability margins (amplitude and phase loops) come from its transfer function, measured by modulating the loop's setpoint and recording the response. `loop_ctrl` has two modulation sources, both added to the setpoints (amplitude saturated, then the open-loop clamp; phase wrapped):

| Source | Registers (loop N) | Use |
|---|---|---|
| Sinusoid: a `dds` with a 32 + 12-bit phase step, free-running, not gated by the pulse | `loopN_amp_sin_enable`, `loopN_phs_sin_enable`, `loopN_sin_amplitude`, `loopN_sin_modulo`, `loopN_sin_phase_step_h`, `loopN_sin_phase_step_l` | one frequency per capture (a point of the Bode plot) |
| Modulation tables (AWG): 2^14 entries, each held 2^`loopN_pulse_res_shift` dsp clocks, played from the loop trigger while the pulse is on | `loopN_amp_mod`, `loopN_phs_mod`, `loopN_mod_len`, `loopN_amp_mod_enable`, `loopN_phs_mod_enable`, `loopN_pulse_*` | a chirp: the whole response from one capture |

In both cases the drive (`drvN` waveform channel) and the field (the loop's ADC channel) are recorded in the same circle buffer. At the excitation frequencies:

* the plant is P = field / drive (the excitation's phase cancels, and so does the CIC recorder's response, which is the same for both channels);
* the loop gain is L = C·P, with C the PI controller (`loopN_Kp_*`, `loopN_Ki_*`), giving the gain and phase margins;
* the closed-loop response to the setpoint is T = L / (1 + L), and the sensitivity is S = 1 / (1 + L).

**Sinusoid.** The dds runs free (reset only by `dsp_reset`) so that the loop settles into its steady-state response; restarting it on every trigger would jump its phase and excite the loop's transient. `DDS.calc_dds_config(dwh=32, dwl=12)` gives the registers for an exact `num/den` of the dsp clock, and `dds_config_for_freq(freq, f_s)` gives them for any frequency (binary 44-bit step, resolution f_s / 2^44). T is computed from L. As a check, the slow data of each buffer holds each loop's dds phase (`SlowData.sin_phase`, 19 bits, 2^19 = 360°) at the buffer sync that ends that buffer, the instant of its EVR timestamp; with the exact frequency this gives the excitation at every sample, so T = field / setpoint can be measured directly. These words follow the cycle counter in `dsp_slow_data`, so the earlier words did not move.

**Chirp in the modulation tables.** The table starts on the loop trigger, the same trigger that frames the circle buffer, so the excitation is known sample by sample and T = field / setpoint can be measured directly. In a CW design the tables are free for this: set `drvN_pulse_mode` 0 (the drive is not gated; the modulation does not depend on it), `loopN_pulse_high_len` at least `loopN_mod_len` × 2^`res`, and the amplitude or phase table enable.

Timing, with f_dsp the dsp clock, `n_ch` the channels kept (`chan_keep`) and `res` = `loopN_pulse_res_shift`:

| Quantity | Formula | USPAS, `wave_samp_per` 127 |
|---|---|---|
| Recorder sample period | `cic_base_period` × `wave_samp_per` / f_dsp | 23 × 127 × 8.7 ns = 25.4 µs (39.4 kHz, Nyquist 19.7 kHz) |
| Samples per channel | 2^15 / `n_ch` | 8192 (4 channels) |
| Buffer duration | samples × sample period | 208 ms (4 channels; 2: 416 ms; 10: 83 ms) |
| Table duration | 2^14 × 2^`res` / f_dsp | `res` 11: 292 ms; `res` 12: 584 ms (up to 4.7 s) |
| Table entry rate | f_dsp / 2^`res` | `res` 11: 56 kHz; `res` 12: 28 kHz |

Pick the smallest `res` whose table covers the buffer: 11 for the 4-channel, 208 ms capture. The table then updates faster than the recorder samples (56 kHz against 39.4 kHz). For 2 channels (416 ms) `res` 12 is needed, and the table, at 28 kHz, has clean content only up to about 14 kHz. Each table entry is held for 2^`res` clocks (a staircase: a sinc roll-off and half an entry of delay); it cancels in P = field / drive.

**Periodic chirp.** In the always trigger mode the loop trigger is the buffer sync, so the table restarts with every buffer. If the chirp lasts exactly one buffer, the excitation is periodic: after the first buffer the loop is in periodic steady state, with no start-up transient in the data and no spectral leakage. That needs

`loopN_mod_len` × 2^`res` = samples per channel × `cic_base_period` × `wave_samp_per`,

with a whole number of samples per buffer, i.e. `n_ch` 1, 2, 4 or 8. USPAS, 4 channels: 8192 × 23 × 127 = 23,928,832 clocks = 11684 × 2^11, so `loopN_mod_len` = 11684 at `res` 11 (ALSU, `cic_base_period` 22: 11176). The pulse must end by the next buffer sync, since `pulse_gen` ignores a trigger while it is counting (`loopN_pulse_high_len` = `loopN_mod_len` × 2^`res`; to verify in simulation at the boundary).

A chirp generated in RTL (a second phase accumulator ramping the dds's phase step) would give a continuous-phase sweep at the full dsp rate and leave the tables free for pulse shaping. It is only needed for a pulsed design measuring with its tables in use, or for excitation above the table's Nyquist frequency; at `wave_samp_per` 127 the recorder's 19.7 kHz is the limit.

**Dual-loop tests.** `dac_drive_sel` routes the drives to the two DACs. USPAS boots with `I0Q0`: both DACs carry loop 0 (I and Q), and loop 1's drive reaches no DAC. To run both loops, set `I0I1` (DAC A = loop 0, DAC B = loop 1).

### Waveform recorder

Three functions are integrated in the [rtl/core/cic_waves.sv](../rtl/core/cic_waves.sv):

* Dynamic waveform with a run-time configurable CIC filter and channel selector. The decimation factor is the production of `cic_base_period` and `wave_samp_per` registers. The CIC filter response and calibration factors are calculated at the `CICWaveRecorder` class in `dsp.py`.
* A circular buffer that captures the CIC waveform, associated with diagnostic data including minimum and maximum value of each channel, 64 bit timestamp and fault status. Trigger logic, pre and post trigger buffer, fault freezing features are included.
* Sharing the same integrator, a fixed decimation filtered datastream of all channels are generated for the use of fast interlock purpose.

![cic_waves](./fig/cic_wave.drawio.svg)

### Beam Position Monitor (BPM)

The digital Beam Position Monitor (BPM) signal processing chain processes 4 button pickup RF signals ($A, B, C, D$) to compute beam position ($X, Y$), quadrupole moment ($Q$), and total beam intensity ($\Sigma$ / Sum) at multiple decimation bandwidths: Turn-by-Turn (TbT), Fast Acquisition (FA), and Slow Acquisition (SA).

* **RTL Architecture**

  The processing architecture consists of three core stages:
  1. **Non-IQ Down-Conversion & CORDIC Detection**:
     Raw ADC samples from the 4 pickup electrodes are downconverted to baseband $I/Q$ via [rtl/dsp/ddc.v](../rtl/dsp/ddc.v) using a shared [rtl/dsp/dds.v](../rtl/dsp/dds.v) Local Oscillator (NCO). A full-speed CORDIC vectoring engine (`cordicg_b22.v`, generated by [cordicgx.py](../bedrock/cordic/cordicgx.py)) computes the instantaneous magnitude of each channel:
     ```math
     A_i = \sqrt{I_i^2 + Q_i^2}, \quad i \in \lbrace A, B, C, D \rbrace
     ```

     This is common to LLRF Non-IQ DDC logic and can be shared.

  2. **Cascaded 3-Stage CIC Decimation Filters** ([examples/bpm/cic_mag3.v](../examples/bpm/cic_mag3.v)):
     Three series second-order CIC decimators ([examples/bpm/cic_simple2.v](../examples/bpm/cic_simple2.v), DC gain normalized to 1) filter and downsample the button amplitudes sequentially with decimation strobes generated by [rtl/dsp/cic_timing.v](../rtl/dsp/cic_timing.v):
     * **Turn-by-Turn (TbT, Stage 0)**: Decimated by $R_0 = 2^{\text{EX0}}$
     * **Fast Acquisition (FA, Stage 1)**: Cascaded after Stage 0 and decimated by $R_1 = 2^{\text{EX1}}$ (cumulative decimation $R_{\text{FA}} = 2^{\text{EX0} + \text{EX1}}$)
     * **Slow Acquisition (SA, Stage 2)**: Cascaded after Stage 1 and decimated by $R_2 = 2^{\text{EX2}}$ (cumulative decimation $R_{\text{SA}} = 2^{\text{EX0} + \text{EX1} + \text{EX2}}$)

  3. **Difference-over-Sum ($\Delta / \Sigma$) Position Engine** ([examples/bpm/positionCalc.v](../examples/bpm/positionCalc.v)):
     The filtered button amplitudes ($A=0, B=1, C=2, D=3$) feed a time-multiplexed pipelined divider and multiplier to compute normalized beam positions and beam intensity:

     ```math
     S = A + B + C + D
     ```

     ```math
     X = k_x \cdot \frac{(A + D) - (B + C)}{A + B + C + D}
     ```

     ```math
     Y = k_y \cdot \frac{(A + B) - (C + D)}{A + B + C + D}
     ```

     ```math
     Q = k_q \cdot \frac{(A + C) - (B + D)}{A + B + C + D}
     ```

     where $k_x$, $k_y$, and $k_q$ are programmable calibration scaling factors (`xCalibration`, `yCalibration`, `qCalibration`).

* **Simulation & Verification**

  See [examples/bpm](../examples/bpm).

  The cocotb testbench in [examples/bpm/test_cic_bpm.py](../examples/bpm/test_cic_bpm.py) (with top-level wrapper [examples/bpm/test_cic_bpm.sv](../examples/bpm/test_cic_bpm.sv)) tests the complete DSP chain from multi-channel RF ADC inputs through DDC, CORDIC magnitude detection, 3-stage series CIC filters, and position calculation:
  * Drives 4 button channels with simulated RF sinusoidal carriers, DC offset, and random noise.
  * Analytical Python DSP models (`BPM`, `CICFilter`, `CICSimple2` in [uspas_llrf_core/model/dsp.py](../uspas_llrf_core/model/dsp.py)) predict exact theoretical gains across the DDC, CORDIC, and CIC stages.
  * Automated `check_sig()` assertions verify that measured TbT, FA, and SA signal sums ($S$) and calculated positions converge to analytical values with $\lt 0.01\%$ error across multiple facility configurations (`ALSU`, `USPAS`, `LEMP`, `AWA`).

