.PHONY: test lint doctor tf-validate

test:
	cd services/orders-api && npm test
	pytest -q

lint:
	ruff check .
	cd services/orders-api && npm run lint

doctor:
	python -m tools.ci_doctor $(LOG)

tf-validate:
	for d in terraform/modules/* terraform/examples/*; do \
	  terraform -chdir=$$d init -backend=false -input=false >/dev/null && terraform -chdir=$$d validate || exit 1; \
	done
