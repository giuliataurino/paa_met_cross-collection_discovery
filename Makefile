# Met department 13: diagnostics, field survey, semantic analysis, vector space.
# Same workflow shape as paa_graph_kb: harvest -> staging -> analysis -> site.

PYTHON ?= python
DEPT ?= 13

.PHONY: help setup serve harvest snapshot survey vectors site static test all discover evaluate

help:
	@echo "make setup      install (pdm, or pip with requirements files)"
	@echo "make serve      run the local diagnostics UI on http://127.0.0.1:8000"
	@echo "make harvest    harvest the department from the Met API (analysis/out/met_dept$(DEPT).jsonl)"
	@echo "make snapshot   publish the harvest for the site (docs/data/dept$(DEPT))"
	@echo "make survey     field survey and documentation topology (docs/data/fields/survey.json)"
	@echo "make vectors    build and test the vector space (docs/data/vectors; downloads two models)"
	@echo "make site       rebuild the front page (index.html) from analysis/out"
	@echo "make static     rebuild docs/diagnostics.html from diagnostics/index.html"
	@echo "make discover   cross-collection discovery: objects, harvest, images, match (needs ext/ Perseus checkouts)"
	@echo "make evaluate   evaluate the matcher and write a review sheet (docs/data/related/evaluation.json)"
	@echo "make test       run the tests"

setup:
	pdm install -G analysis -G embeddings || $(PYTHON) -m pip install -r analysis/requirements.txt -r diagnostics/requirements-dev.txt

serve:
	$(PYTHON) diagnostics/server.py

harvest:
	$(PYTHON) analysis/fetch_api.py --department $(DEPT)

snapshot:
	$(PYTHON) analysis/publish_snapshot.py --department $(DEPT)

survey:
	$(PYTHON) analysis/field_survey.py

vectors:
	$(PYTHON) analysis/vector_space.py --sample 3000

site:
	$(PYTHON) analysis/build_site.py

static:
	$(PYTHON) diagnostics/build_static.py

discover:
	PYTHONPATH=src $(PYTHON) -m paa_met_discovery run --paa ext/paa --texts ext/canonical-greekLit ext/canonical-latinLit

evaluate:
	PYTHONPATH=src $(PYTHON) -m paa_met_discovery evaluate --sample 200

test:
	$(PYTHON) -m pytest -q diagnostics tests

all: survey vectors static
