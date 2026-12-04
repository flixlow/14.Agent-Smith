LINT_FLAG := --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

MBPP_TASK := cache/mbpp_task.json
MBPP_SOLUTION := cache/mbpp_solution.json

SWEBENCH_TASK := cache/swebench_task.json
SWEBENCH_SOLUTION := cache/swebench_solution.json

SANDBOX_CONFIG := sandbox_template.json
URL := <URL>

install: Makefile moulinette
	uv sync
	@mkdir -p cache

clean:
	@find . -type d -name ".mypy_cache" -exec rm -rf {} +
	@find . -type d -name ".pytest_cache" -exec rm -rf {} +
	@find . -type d -name "__pycache__" -exec rm -rf {} +
	@find . -type d -name "logs" -exec rm -rf {} +
	@find . -type d -name "*.egg-info" -exec rm -rf {} +
	@find . -type d -name "*.DS_Store" -exec rm -rf {} +
	@rm -rf logs
	@rm -rf cache
	@rm -rf .venv
	@rm -rf evaluations
	@rm -rf moulinette
	@uv clean

lint:
	@cd student && (uv run -m flake8 . ; uv run -m mypy $(LINT_FLAG) .)
	@cd sandbox && (uv run -m flake8 . ; uv run -m mypy $(LINT_FLAG) .)
	@uv run -m flake8 mcp_tools_mbpp.py ; uv run -m mypy $(LINT_FLAG) mcp_tools_mbpp.py
	@uv run -m flake8 mcp_tools_swebench.py ; uv run -m mypy $(LINT_FLAG) mcp_tools_swebench.py

lint-strict:
	@cd student && (uv run -m flake8 . ; uv run -m mypy --strict .)
	@cd sandbox && (uv run -m flake8 . ; uv run -m mypy --strict .)
	@uv run -m flake8 mcp_tools_mbpp.py ; uv run -m mypy --strict mcp_tools_mbpp.py
	@uv run -m flake8 mcp_tools_swebench.py ; uv run -m mypy --strict mcp_tools_swebench.py

help:
	@echo "Available commands:"
	@echo "  make install                  - Install project dependencies"
	@echo "  make run                      - Execute the main script"
	@echo "  make debug                    - Run the main script in debug mode (pdb)"
	@echo "  make lint                     - Run flake8 and mypy with standard checks"
	@echo "  make lint-strict              - Run flake8 and mypy with strict checks"
	@echo "  make moulinette         	   - unzip moulinette archive"
	@echo "  make moulinette-mbpp          - Extract MBPP tasks with Moulinette"
	@echo "  make moulinette-validate-mbpp - Validate the MBPP solution with Moulinette"
	@echo "  make clean                    - Remove all temporary files and caches"

sandbox:
	uv run sandbox

custom_sandbox:
	uv run sandbox $(SANDBOX_CONFIG)

mbpp-tools-stdio:
	uv run sandbox --mcp-stdio "python mcp_tools_mbpp.py" $(SANDBOX_CONFIG)

mbpp-tools-http:
	uv run sandbox --mcp-server $(URL)

swebench-tools:
	uv run sandbox --mcp-stdio "python mcp_tools_swebench.py" $(SANDBOX_CONFIG)

task-mbpp: moulinette
	cd moulinette && uv run moulinette_eval dump mbpp --output $(MBPP_TASK)

run-mbpp: install
	cd student && uv run python -m agent_mbpp --task-file $(MBPP_TASK) --output $(MBPP_SOLUTION)

validate-mbpp: moulinette
	cd moulinette && uv run moulinette_eval validate mbpp $(MBPP_TASK) $(MBPP_SOLUTION)

task-swebench: moulinette
	cd moulinette && uv run moulinette_eval dump swebench --output $(SWEBENCH_TASK)

run-swebench: install
	cd student && uv run python -m agent_swebench --task-file $(SWEBENCH_TASK) --output $(SWEBENCH_SOLUTION)

validate-swebench: moulinette
	cd moulinette && uv run moulinette_eval validate swebench $(SWEBENCH_TASK) $(SWEBENCH_SOLUTION)

quickstart-mbpp: install moulinette
	cd moulinette && PATH="$$HOME/bin:$$PATH" DOCKER_HOST="unix:///run/user/$$(id -u)/docker.sock" ./quickstart.sh mbpp --student-path ../student

quickstart-swebench: install moulinette
	cd moulinette && ./quickstart.sh swebench --student-path ../student

moulinette: moulinette/.installed

moulinette/.installed: archives/moulinette.zip archives/patch_moulinette.py
	@unzip -qo archives/moulinette.zip
	@uv run --no-project python archives/patch_moulinette.py
	@touch $@
	@cd moulinette && uv sync

tasks: task-mbpp task-swebench

.PHONY: install run-mbpp run-swebench sandbox custom_sandbox mbpp-tools-stdio mbpp-tools-http swebench-tools moulinette-mbpp moulinette-validate-mbpp clean lint lint-strict help
