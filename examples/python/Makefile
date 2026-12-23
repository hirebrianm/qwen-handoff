ifneq ($(filter qa,$(MAKECMDGOALS)),)
qa_flags := $(firstword $(MAKEFLAGS))
ifeq ($(filter --%,$(qa_flags)),)
ifeq ($(findstring =,$(qa_flags)),)
ifneq ($(strip $(foreach f,n i t q,$(findstring $(f),$(qa_flags)))),)
$(error qa requires real execution and failure propagation)
endif
endif
endif
endif

.PHONY: build help fmt fmt-check lint security test qa-fast qa

build:
	python3 -B -c "import greeting"

help:
	@echo "build (default) fmt fmt-check lint security test qa-fast qa"

fmt:
	ruff format --isolated --no-cache .

fmt-check:
	ruff format --isolated --no-cache --check .

lint:
	ruff check --isolated --no-cache .

security:
	ruff check --isolated --no-cache --select S .

test:
	python3 -B -m unittest discover

qa-fast: fmt-check lint

qa: build qa-fast security test
