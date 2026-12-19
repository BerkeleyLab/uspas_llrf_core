# uspas-llrf-core

The portable LLRF core of the USPAS LLRF course, the LBNL ALS-U accumulator ring, SLAC LEMP, ANL AWA and Fermilab PIP-II: its SystemVerilog and Verilog RTL, the register-map generator, and the Python model and testbench. A guest design (an FPGA project that has its own board and bus) takes the core as an IP: `uspas-llrf-core gen` writes it, with its register map and a C header, from the installed package.

```
pip install uspas-llrf-core
uspas-llrf-core gen --help      # write an IP directory for a guest
uspas-llrf-core test --help     # the core's cocotb testbench on a generated IP (Verilator 5)
uspas-llrf-core config          # where the installed RTL and package are
```

The Marble+Zest designs, the application and the platform are in [uspas_llrf](https://gitlab.lbl.gov/uspas-llrf/uspas_llrf); they install this package.

## Layout

| Directory | Contents |
|---|---|
| [uspas_llrf_core/](uspas_llrf_core) | Python: the register map (`regmap.py`), the DSP, core and shell models, the IP generator (`gen.py`), the core's testbench (`tb/`), the file manifest (`sources.py`) of what the wheel ships |
| [rtl/](rtl) | RTL: the core (`core/`), DSP primitives (`dsp/`), the IF front end (`frontend/`), localbus (`localbus/`), and the unit tests (`tests/`, one directory per unit, cocotb) |
| [examples/](examples) | Teaching examples: one IF channel through the loop (`llrf_loop/`), a BPM (`bpm/`) |
| `submodules/bedrock` | [Bedrock](https://github.com/BerkeleyLab/Bedrock), the DSP and bus library the RTL uses; the wheel ships the files the manifest lists |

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

The LICENSE is in [LICENSE.txt](LICENSE.txt).
