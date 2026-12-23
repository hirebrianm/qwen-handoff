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

export GOTOOLCHAIN := local
export GOPROXY := off
export GOWORK := off
.PHONY: build help fmt fmt-check lint test qa-fast qa

build:
	go build ./...

help:
	@echo "build (default) fmt fmt-check lint test qa-fast qa"

fmt:
	gofmt -w *.go

fmt-check:
	@files=$$(gofmt -l *.go) || exit 1; test -z "$$files" || { echo "$$files"; exit 1; }

lint:
	go vet ./...

test:
	go test -count=1 -cover ./...

qa-fast: fmt-check lint

qa: build qa-fast test
