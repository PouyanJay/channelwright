# channelwright. Run `make` or `make help` for the command list.

PYTHON ?= python3
RUFF_VERSION := $(shell sed -n 's/.*"ruff==\([^"]*\)".*/\1/p' pyproject.toml)
RUFF := uvx ruff@$(RUFF_VERSION)

.DEFAULT_GOAL := help
.PHONY: help test lint format validate package check clean

help: ## List the targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-z-]+:.*## / {printf "  %-10s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

test: ## Run the test suite (no network, no credentials)
	$(PYTHON) -m unittest discover -s tests -t tests

lint: ## Lint and check formatting with ruff (needs uv)
	$(RUFF) check .
	$(RUFF) format --check .

format: ## Apply ruff's fixes and formatting (needs uv)
	$(RUFF) check --fix .
	$(RUFF) format .

validate: ## Validate the plugin and marketplace manifests (needs Claude Code)
	claude plugin validate plugins/channelwright
	claude plugin validate .

package: ## Build channelwright.zip, the archive for "Upload plugin"
	rm -f channelwright.zip
	cd plugins/channelwright && zip -qr ../../channelwright.zip . -x "*.DS_Store" -x "*__pycache__*"

check: lint test ## Everything CI checks

clean: ## Remove build output and caches
	rm -rf channelwright.zip .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
