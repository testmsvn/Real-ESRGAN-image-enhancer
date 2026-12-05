# BasicSR 1.4.2 local packaging patch

This directory contains the upstream BasicSR 1.4.2 source distribution from PyPI.

`setup.py` uses an explicit namespace when reading `basicsr/version.py`; Python 3.14 no longer exposes names assigned by `exec()` through `locals()`. The unused `setup_requires` list was also removed because this project installs BasicSR without compiling its optional CUDA extensions.
