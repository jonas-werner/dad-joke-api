.PHONY: help venv install test seed build deploy deploy-guided destroy logs clean

PYTHON ?= .venv/bin/python
PIP ?= .venv/bin/pip
SAM ?= sam
STACK ?= dad-joke-api
PROFILE ?= dad-jokes
REGION ?= us-east-1

help:
	@echo "Targets:"
	@echo "  venv          create .venv and install dev dependencies"
	@echo "  test          run pytest"
	@echo "  seed          regenerate src/jokes.json from scripts/seed_jokes.py"
	@echo "  build         sam build"
	@echo "  deploy-guided sam deploy --guided (first time)"
	@echo "  deploy        sam deploy (subsequent)"
	@echo "  logs          tail Lambda CloudWatch logs"
	@echo "  destroy       delete the CloudFormation stack"
	@echo "  clean         remove build artifacts and caches"

venv:
	python3 -m venv .venv
	$(PIP) install --upgrade pip
	$(PIP) install pytest

test:
	$(PYTHON) -m pytest tests/ -v

seed:
	$(PYTHON) scripts/seed_jokes.py

build:
	$(SAM) build

deploy-guided: build
	$(SAM) deploy --guided --stack-name $(STACK) --profile $(PROFILE) --region $(REGION)

deploy: build
	$(SAM) deploy --stack-name $(STACK) --profile $(PROFILE) --region $(REGION)

logs:
	$(SAM) logs --stack-name $(STACK) --profile $(PROFILE) --region $(REGION) -t

destroy:
	$(SAM) delete --stack-name $(STACK) --profile $(PROFILE) --region $(REGION) --no-prompts

clean:
	rm -rf .aws-sam .pytest_cache **/__pycache__
