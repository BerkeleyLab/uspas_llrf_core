# uspas-llrf-core

The portable LLRF core of the [USPAS LLRF 2027 course](https://uspas.fnal.gov/programs/2027/ABQ/courses/low-level-rf.shtml), and of the LLRF systems of many accelerator facilities: its SystemVerilog and Verilog RTL, the register-map generator, and the Python model and testbench. A guest design (an FPGA project that has its own board and bus) takes the core as an IP: `uspas-llrf-core gen` writes it, with its register map and a C header, from the installed package.

```
pip install uspas-llrf-core
uspas-llrf-core gen --help      # write an IP directory for a guest
uspas-llrf-core test --help     # the core's cocotb testbench on a generated IP (Verilator 5)
uspas-llrf-core config --rtl-dir   # where the installed RTL is (--pkg-dir: the package)
```

Two guest designs use the core, each in its own repository, both installing this package:

- [uspas_llrf](https://github.com/BerkeleyLab/uspas_llrf): the Marble+Zest designs (the course's, ALS-U, LEMP, AWA, PIP-II), the application and the platform.
- [LBNL-DSLLRF](https://github.com/BerkeleyLab/LBNL-DSLLRF): the RFSoC-based LLRF system, in use at many facilities.

## Layout

| Directory | Contents |
|---|---|
| [uspas_llrf_core/](https://github.com/BerkeleyLab/uspas_llrf_core/tree/main/uspas_llrf_core) | Python: the register map (`regmap.py`), the DSP, core and shell models, the IP generator (`gen.py`), the core's testbench (`tb/`), the file manifest (`sources.py`) of what the wheel ships |
| [rtl/](https://github.com/BerkeleyLab/uspas_llrf_core/tree/main/rtl) | RTL: the core (`core/`), DSP primitives (`dsp/`), the IF front end (`frontend/`), localbus (`localbus/`), and the unit tests (`tests/`, one directory per unit, cocotb) |
| [examples/](https://github.com/BerkeleyLab/uspas_llrf_core/tree/main/examples) | Teaching examples: one IF channel through the loop (`llrf_loop/`), a BPM (`bpm/`) |
| [doc/](https://github.com/BerkeleyLab/uspas_llrf_core/tree/main/doc) | The DSP and loop documentation ([README](https://github.com/BerkeleyLab/uspas_llrf_core/blob/main/doc/README.md)), the loops' latency ([loop_latency.md](https://github.com/BerkeleyLab/uspas_llrf_core/blob/main/doc/loop_latency.md)), notebooks |
| `bedrock` | [Bedrock](https://github.com/BerkeleyLab/Bedrock), the DSP and bus library the RTL uses; the wheel ships the files the manifest lists |

## Development

```
git clone --recurse-submodules <this repository>
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[test,dev]'
pytest                           # the register map, generator, manifest
make -C rtl/tests                # the unit tests (Verilator 5, cocotb)
make -C rtl/tests/llrf_core_lint # lint of the core alone
make -C examples
flake8
```

`rtl/dir_list.mk` names the core's paths for the tests. The IPs they generate go to `build_ip/`.

A release is a tag `core-v<version>` (the version in `pyproject.toml`): CI builds the wheel and publishes it to this project's package registry and to PyPI. Build the wheel only (`python -m build --wheel`): `setup.py` copies the RTL and bedrock files into it, which an sdist would not carry.

The LICENSE is in [LICENSE.txt](https://github.com/BerkeleyLab/uspas_llrf_core/blob/main/LICENSE.txt).
