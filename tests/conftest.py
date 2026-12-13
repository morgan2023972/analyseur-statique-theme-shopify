import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"


class Result:
    def __init__(self, proc):
        self.code = proc.returncode
        self.stdout = proc.stdout
        self.stderr = proc.stderr
        self.out = proc.stdout + proc.stderr  # sortie combinée

    def json(self):
        return json.loads(self.stdout)


def run_cli(path, *args):
    """Lance le CLI en sous-processus. PYTHONPATH=src : pas besoin de pip install -e."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [sys.executable, "-m", "shopify_consent", str(path), *args],
        capture_output=True, text=True, encoding="utf-8", env=env, cwd=str(ROOT),
    )
    return Result(proc)


def pytest_configure(config):
    config.addinivalue_line("markers", "reseau: test nécessitant un accès réseau (pip install télécharge setuptools)")
    config.addinivalue_line("markers", "lent: test qui crée des dépôts git temporaires ou lance le hook (exclu par verifier.py --rapide)")
    config.addinivalue_line("markers", "scenarios: tests de scripts/scenarios.py contre le faux dépôt de tests/fixtures/w_scenarios/")
    config.addinivalue_line("markers", "navigateur: test de scripts/lire_page.py --navigateur (Playwright + Chromium) ; ignoré sans Playwright hors CI")
    config.addinivalue_line("markers", "reseau_externe: test sur une vraie page web ; ignoré sauf RESEAU_EXTERNE=1 (workflow reseau-externe, hors check requis)")
    config.addinivalue_line("markers", "pdf: test de lecture d'un PDF par scripts/lire_page.py (pypdf) ; ignoré sans pypdf hors CI")


def pytest_collection_modifyitems(config, items):
    # Tests « pdf » : ils ont besoin de pypdf. Ignorés sur un poste sans pypdf ; en CI (GITHUB_ACTIONS=true)
    # un pypdf manquant fait échouer le test : jamais de faux vert.
    if importlib.util.find_spec("pypdf") is None and os.environ.get("GITHUB_ACTIONS") != "true":
        sans_pypdf = pytest.mark.skip(reason="pypdf absent : tests PDF lancés en CI (verifier.yml)")
        for item in items:
            if "pdf" in item.keywords:
                item.add_marker(sans_pypdf)
    # Tests « navigateur » : ils ont besoin de Playwright + Chromium. Ignorés sur un poste sans Playwright ;
    # en CI (GITHUB_ACTIONS=true) un Playwright manquant fait échouer le test : jamais de faux vert.
    if importlib.util.find_spec("playwright") is None and os.environ.get("GITHUB_ACTIONS") != "true":
        sans_navigateur = pytest.mark.skip(reason="Playwright absent : tests navigateur lancés en CI (verifier.yml)")
        for item in items:
            if "navigateur" in item.keywords:
                item.add_marker(sans_navigateur)
    if os.environ.get("RESEAU_EXTERNE") == "1":
        return
    ignore = pytest.mark.skip(reason="page réelle : lancé par le workflow reseau-externe (RESEAU_EXTERNE=1)")
    for item in items:
        if "reseau_externe" in item.keywords:
            item.add_marker(ignore)


@pytest.fixture
def run():
    return run_cli


@pytest.fixture
def fx():
    def _fx(name):
        return FIXTURES / name
    return _fx
