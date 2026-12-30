PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
TRACE_PYTHON ?= /usr/bin/python3

.PHONY: png all build test validate trace site clean install

all: build

install:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt

validate:
	$(PYTHON) scripts/validate_ontology.py
	$(PYTHON) scripts/generate_glyphs.py
	$(PYTHON) scripts/validate_glyphs.py

# Needs requirements-source.txt. Redraws glyphs/gray-trace/ for the objects in figures.yaml, then the small drawings.
trace:
	$(TRACE_PYTHON) scripts/trace_gray_figures.py
	$(TRACE_PYTHON) scripts/derive_masters.py paper small

build: validate
	$(PYTHON) scripts/generate_registry.py
	$(PYTHON) scripts/build_font.py
	$(PYTHON) scripts/validate_fonts.py
	$(PYTHON) scripts/build_docs.py

test: site
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v

# Large and slow, and nothing in the project reads them: only on request.
png:
	$(PYTHON) scripts/export_png.py

site: build
	$(PYTHON) scripts/build_site.py

clean:
	rm -rf build dist/png glyphs/png
	rm -f font/sources/*.fea font/sources/*.json
	rm -rf _site
