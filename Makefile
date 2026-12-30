.DEFAULT_GOAL := help
.PHONY: help test lint

HOOKS := plugin/hooks

help: ## List the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-6s %s\n", $$1, $$2}'

test: ## Run the hook tests
	cd $(HOOKS)/tests && python3 -m unittest -q

lint: ## Lint every instruction file and check the JSON parses
	$(HOOKS)/lint_harness.py
	@for f in .claude-plugin/marketplace.json plugin/.claude-plugin/plugin.json $(HOOKS)/hooks.json .claude/*.json plugin/skills/review/record.schema.json; do python3 -m json.tool $$f > /dev/null || exit 1; done
