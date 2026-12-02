VIRTUAL_ENV ?= .venv

$(VIRTUAL_ENV): pyproject.toml uv.lock
	@uv sync --all-groups
	@uv run pre-commit install --hook-type pre-push
	@touch $(VIRTUAL_ENV)

.PHONY: test
test t: $(VIRTUAL_ENV)
	@uv run pytest

.PHONY: mypy
mypy: $(VIRTUAL_ENV)
	@uv run mypy

.PHONY: version
version v:
	@uv version --short


VPART	?= minor

.PHONY: release
release: $(VIRTUAL_ENV)
	@$(eval VFROM := $(shell uv version --short))
	@uv version --bump $(VPART) --no-sync
	@git commit -am "Bump version: `uv version --short`"
	@git tag `uv version --short`
	@git checkout main
	@git merge develop
	@git checkout develop
	@git push origin develop main
	@git push --tags

.PHONY: minor
minor:
	make release VPART=minor

.PHONY: patch
patch:
	make release VPART=patch

.PHONY: major
major:
	make release VPART=major
