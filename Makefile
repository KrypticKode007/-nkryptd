# ==============================================================================
# NKRYPTD SYSTEMS ORCHESTRATION PIPELINE
# ==============================================================================

.PHONY: all audit build run test verify-parallel status stop clean

# Configuration parameters
COMPOSE_FILES = -f docker-compose.yml -f docker-compose.security.yml
TARGET_DATA_DIR = ./data
PORT = 8080

all: verify-parallel audit build run test

# 0. Concurrent SAST, Property-Based Fuzzing, & E2E Security Verification
verify-parallel:
	@echo "=== [0/5] RUNNING CONCURRENT BANDIT + HYPOTHESIS + E2E SECURITY GATES ==="
	@TMP_BASE="$${TMPDIR:-/tmp}"; \
	bandit -r . -lll > "$$TMP_BASE/nkryptd_bandit.out" 2>&1 & PID_B=$$!; \
	python3 test_fuzz_hypothesis.py > "$$TMP_BASE/nkryptd_hypo.out" 2>&1 & PID_H=$$!; \
	(python3 test_moat_validation.py && python3 test_gateway_traffic.py && python3 pricing.json) > "$$TMP_BASE/nkryptd_suites.out" 2>&1 & PID_S=$$!; \
	wait $$PID_B; RC_B=$$?; \
	wait $$PID_H; RC_H=$$?; \
	wait $$PID_S; RC_S=$$?; \
	echo "--- Bandit SAST (exit=$$RC_B) ---" && cat "$$TMP_BASE/nkryptd_bandit.out"; \
	echo "--- Hypothesis Fuzzer (exit=$$RC_H) ---" && cat "$$TMP_BASE/nkryptd_hypo.out"; \
	echo "--- Unit / E2E / Pricing Suites (exit=$$RC_S) ---" && cat "$$TMP_BASE/nkryptd_suites.out"; \
	rm -f "$$TMP_BASE/nkryptd_bandit.out" "$$TMP_BASE/nkryptd_hypo.out" "$$TMP_BASE/nkryptd_suites.out"; \
	test $$RC_B -eq 0 && test $$RC_H -eq 0 && test $$RC_S -eq 0 && \
	echo "[+] ALL PARALLEL SECURITY GATES PASSED (100.00%)"

# 1. Verification and Sanity Sweeps
audit:
	@echo "=== [1/5] RUNNING CRITICAL PRE-FLIGHT DEPENDENCY AUDITS ==="
	@./generate_certs.sh
	@python3 verify_dependencies.py
	@python3 finalize_production.py
	@if [ ! -d "$(TARGET_DATA_DIR)" ]; then \
		echo "[*] Creating localized sandboxed database data slice..."; \
		mkdir -p $(TARGET_DATA_DIR); \
		chown -R 999:999 $(TARGET_DATA_DIR) 2>/dev/null || true; \
	fi
	@echo "[+] Sandbox environment space verified."

# 2. Compile and Stack Container Engine
build:
	@echo "\n=== [2/5] COMPILING CONTAINER INTERPRETER IMAGE LAYERS ==="
	docker compose $(COMPOSE_FILES) build --no-cache

# 3. Fire Up Active Infrastructure Topology
run:
	@echo "\n=== [3/5] RE-LAUNCHING HARDENED SERVICE CLUSTER ==="
	docker compose $(COMPOSE_FILES) up -d
	@echo "[*] Awaiting network port listener validation phase..."
	@sleep 2

# 4. Trigger Live Counter-Threat Fuzzing Simulation Vector
test:
	@echo "\n=== [4/5] INITIALIZING ACTIVE HARNESS FUZZ TESTING SEQUENCES ==="
	@python3 fuzz_defense.py

# 5. Extract Running Performance Telemetry Metrics
status:
	@echo "\n=== [5/5] RETRIEVING LIVE HARDENED TELEMETRY EXPORTER CONFIG ==="
	@if [ -f "$(TARGET_DATA_DIR)/metrics.json" ]; then \
		cat $(TARGET_DATA_DIR)/metrics.json; \
	fi
	@echo "\n--------------------------------------------------"
	@echo "Container Engine Running Profile Logs:"
	docker compose $(COMPOSE_FILES) ps

stop:
	@echo "[*] Suspending local running instances..."
	docker compose $(COMPOSE_FILES) down

clean: stop
	@echo "[*] Purging ephemeral build objects and temporary artifacts..."
	rm -rf __pycache__ .pytest_cache
	@if [ -f "$(TARGET_DATA_DIR)/metrics.json" ]; then \
		rm -f $(TARGET_DATA_DIR)/metrics.json; \
	fi
	@echo "[+] Environment is clean."
