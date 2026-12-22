PYTHON ?= python3

.PHONY: help check test qa

help:
	@echo 'make check   Compile Python sources in memory'
	@echo 'make test    Run isolated offline regression tests'
	@echo 'make qa      Run both checks'

check:
	$(PYTHON) -I -B -c 'import sys; sys.version_info >= (3, 10) or sys.exit("Python 3.10+ required")'
	$(PYTHON) -I -B -c 'import sys, pathlib; [compile(pathlib.Path(p).read_bytes(), p, "exec") for p in sys.argv[1:]]' install.py skill/scripts/*.py tests/*.py

test:
	$(PYTHON) -I -B tests/offline.py

qa: check test
