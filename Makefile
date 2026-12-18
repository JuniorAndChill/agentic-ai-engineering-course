PYTHON ?= python3
PORT   ?= 8080

.PHONY: help bootstrap serve test verify-harness mod1-demo mod2-demo mcp-smoke mod4-demo mod6-demo new-handoff publish-wiki clean

help: ## Show available course commands
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-18s\033[0m %s\n", $$1, $$2}'

bootstrap: ## Verify local prerequisites (Python 3.9+, Git) and a Git repo for Module 06
	@$(PYTHON) -c 'import sys; v = sys.version_info; sys.exit(0) if v >= (3, 9) else sys.exit("[FAIL] Python 3.9+ required, found %d.%d" % v[:2])'
	@$(PYTHON) --version
	@git --version
	@mkdir -p .handoffs logs
	@if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then \
		echo "[WARN] Not a Git repository (unzipped copy?). Module 06 worktree labs need one:"; \
		echo "       git init && git add -A && git commit -m 'Course baseline'"; \
	fi
	@echo "[OK] Workspace ready. Run 'make verify-harness' to test your setup."

serve: ## Launch local server for interactive HTML consoles (offline-ready)
	@echo "[INFO] Serving interactive consoles at http://127.0.0.1:$(PORT)"
	@echo "[INFO] Module 05 live probe view: http://127.0.0.1:$(PORT)/modules/05-harness-architecture-and-verification/telemetry-probe.html"
	@$(PYTHON) -m http.server $(PORT) --bind 127.0.0.1

test: mod1-demo mod2-demo mcp-smoke mod4-demo verify-harness mod6-demo ## Run every runnable check across Modules 01-06 (what CI runs)

verify-harness: ## Run Module 5: Spawn the MCP server, round-trip it, and run zero-trust gate probes
	@$(PYTHON) tool-registry/probes/verify_harness.py

mod1-demo: ## Run Module 1: Naive REST API vs. ACI wrapper comparison
	@$(PYTHON) modules/01-foundations-and-mental-models/lab/demo_code_vs_aci.py

mod2-demo: ## Run Module 2: 8-part prompt contract linter
	@$(PYTHON) modules/02-prompt-engineering-8-part/lab/verify_prompt_contract.py

mcp-smoke: ## Run Module 3: Reference local MCP server in-process smoke test
	@$(PYTHON) tool-registry/mcp-servers/reference_mcp_server.py --smoke

mod4-demo: ## Run Module 4: 50% context circuit breaker & handoff contract gate
	@$(PYTHON) modules/04-context-and-50pct-handoffs/lab/verify_handoff_gate.py

mod6-demo: ## Run Module 6: Parallel Git worktree & MCP isolation probe
	@$(PYTHON) modules/06-team-federation-and-identity/lab/worktree_isolation_lab.py

new-handoff: ## Create a new timestamped handoff file in .handoffs/
	@TS=$$(date +%Y%m%d-%H%M%S); \
	cp .handoffs/HANDOFF_TEMPLATE.md .handoffs/handoff-$$TS.md && \
	echo "[OK] Created .handoffs/handoff-$$TS.md"

publish-wiki: ## Enable GitHub Wiki via gh CLI and sync wiki/*.md to .wiki.git
	@REPO=$$(gh repo view --json nameWithOwner --jq .nameWithOwner); \
	gh repo edit "$$REPO" --enable-wiki=true >/dev/null; \
	WIKI_URL="https://github.com/$$REPO.wiki.git"; \
	if ! git ls-remote "$$WIKI_URL" >/dev/null 2>&1; then \
		echo "[ACTION REQUIRED] GitHub enables the Wiki tab via gh CLI, but only provisions"; \
		echo "  $$WIKI_URL after the first placeholder page is saved once in the browser:"; \
		echo "  1. Open https://github.com/$$REPO/wiki/_new"; \
		echo "  2. Click 'Save Page' (any default text is fine — it will be overwritten)"; \
		echo "  3. Re-run: make publish-wiki"; \
		exit 1; \
	fi; \
	TMP_DIR=$$(mktemp -d); \
	trap 'rm -rf "$$TMP_DIR"' EXIT; \
	git clone --depth 1 "$$WIKI_URL" "$$TMP_DIR/wiki"; \
	rm -f "$$TMP_DIR/wiki/"*.md; \
	cp wiki/*.md "$$TMP_DIR/wiki/"; \
	cd "$$TMP_DIR/wiki" && git add -A && \
	if git diff --cached --quiet; then \
		echo "[OK] GitHub Wiki is already up to date (https://github.com/$$REPO/wiki)."; \
	else \
		git commit -m "Sync course wiki pages from wiki/" && \
		git push && \
		echo "[OK] Published wiki pages to https://github.com/$$REPO/wiki"; \
	fi

clean: ## Remove telemetry logs, bytecode caches, and OS metadata files
	@$(PYTHON) -c 'import pathlib, shutil; root = pathlib.Path("."); \
skip = lambda p: ".git" in p.parts; \
[p.unlink() for p in root.glob("logs/*.jsonl")]; \
[shutil.rmtree(p, ignore_errors=True) for p in root.rglob("__pycache__") if not skip(p)]; \
[p.unlink() for p in root.rglob("*") if not skip(p) and p.is_file() and (p.name in {".DS_Store", "Thumbs.db", "Desktop.ini", "desktop.ini"} or p.name.startswith("._") or p.suffix in {".pyc", ".pyo"})]'
	@echo "[OK] Cleaned telemetry logs, bytecode caches, and OS artifacts."
