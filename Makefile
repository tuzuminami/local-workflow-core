PYTHON ?= python3
PYTHONPATH_SRC = PYTHONPATH=src

.PHONY: install-dev test test-offline gate-offline sbom-offline sbom-gate-offline rollout-guard-offline sli-offline sli-history-offline sli-gate-offline audit-integrity-gate-offline checksum-manifest-offline checksum-gate-offline verify-governance-offline init-sample-erp run-workflows run-saas-auth-smoke-offline verify-offline lint run

install-dev:
	$(PYTHON) -m pip install -e .[dev]

test:
	pytest -q

test-offline:
	$(PYTHONPATH_SRC) $(PYTHON) -m unittest discover -s tests_offline -p "test_*.py" -v

gate-offline:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/release_gate_offline.py --critical 0 --high 0

sbom-offline:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/generate_sbom_offline.py

sbom-gate-offline:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/sbom_gate_offline.py

rollout-guard-offline:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/sli_report.py --audit-path data/samples-audit-ledger.jsonl --pretty > data/sli-latest.json
	$(PYTHONPATH_SRC) $(PYTHON) scripts/rollout_guard_offline.py --sli-json-path data/sli-latest.json --output-format json --pretty

run-workflows:
	$(MAKE) init-sample-erp
	rm -f data/samples-audit-ledger.jsonl
	$(PYTHONPATH_SRC) $(PYTHON) scripts/run_workflow.py --workflow configs/workflows/order_intake_workflow.json --audit-path data/samples-audit-ledger.jsonl --pretty
	$(PYTHONPATH_SRC) $(PYTHON) scripts/run_workflow.py --workflow configs/workflows/invoice_reconciliation_workflow.json --audit-path data/samples-audit-ledger.jsonl --pretty
	$(PYTHONPATH_SRC) $(PYTHON) scripts/run_workflow.py --workflow configs/workflows/journal_audit_workflow.json --audit-path data/samples-audit-ledger.jsonl --pretty
	$(PYTHONPATH_SRC) $(PYTHON) scripts/run_workflow.py --workflow configs/workflows/erp_order_snapshot_workflow.json --audit-path data/samples-audit-ledger.jsonl --pretty

run-saas-auth-smoke-offline:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/run_saas_auth_smoke_offline.py --workflow configs/workflows/saas_auth_smoke_workflow.json --audit-path data/saas-auth-smoke-offline-audit.jsonl --pretty

init-sample-erp:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/init_sample_erp_db.py --db-path examples/data/erp_sample.db

sli-offline:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/sli_report.py --audit-path data/samples-audit-ledger.jsonl --pretty

sli-history-offline:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/sli_history_offline.py

sli-gate-offline:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/sli_gate_offline.py --audit-path data/samples-audit-ledger.jsonl --min-workflow-success-rate 0.95 --max-shadow-mismatch-rate 0.20 --max-chain-breaks 0

audit-integrity-gate-offline:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/audit_integrity_gate_offline.py --audit-path data/samples-audit-ledger.jsonl --max-chain-breaks 0 --min-event-count 1

checksum-manifest-offline:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/checksum_gate_offline.py --file README.md --file Makefile --file pyproject.toml > data/checksum-manifest.latest.txt

checksum-gate-offline:
	$(PYTHONPATH_SRC) $(PYTHON) scripts/checksum_gate_offline.py --file README.md --file Makefile --file pyproject.toml --manifest examples/checksum_manifest.json

verify-governance-offline:
	$(MAKE) run-workflows
	$(MAKE) sbom-offline
	$(MAKE) sbom-gate-offline
	$(MAKE) rollout-guard-offline
	$(MAKE) sli-history-offline
	$(MAKE) sli-gate-offline
	$(MAKE) audit-integrity-gate-offline
	$(MAKE) gate-offline
	$(MAKE) checksum-gate-offline

verify-offline:
	$(MAKE) test-offline
	$(MAKE) run-workflows
	$(MAKE) sli-offline
	$(MAKE) sli-gate-offline
	$(MAKE) gate-offline

lint:
	ruff check src tests

run:
	uvicorn local_workflow_core.api.app:app --reload
