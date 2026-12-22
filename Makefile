.DEFAULT_GOAL := build
PYTHON ?= python3
TARGETS := help build check install-tools fmt fmt-check lint security typecheck \
           docs-lint docs-links docs-fix-preview whitespace-check test test-profile \
           test-coverage test-integration-go test-gates qa-fast qa clean

.PHONY: $(TARGETS)
$(TARGETS):
	@$(PYTHON) -I -B tools/qa.py $@
