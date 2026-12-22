.PHONY: lint test eval tf-validate

lint:
	ruff check .

test:
	pytest -v

eval:
	python3 evals/run_eval.py

tf-validate:
	cd infra/terraform && terraform fmt -check -recursive && terraform init -backend=false && terraform validate
