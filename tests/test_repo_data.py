"""Repozytorium nie może zawierać danych z prawdziwej instalacji (ID BMS, adresy IP)."""
from __future__ import annotations

import ipaddress
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".venv", ".venv-ha", "venv", "dist", "__pycache__", ".pytest_cache"}
TEXT = {".md", ".py", ".json", ".yaml", ".yml", ".toml", ".txt"}

# Jedyne ID i adresy dozwolone w dokumentacji, testach i przykładach
EXAMPLE_IDS = {"A1B2C3"}
EXAMPLE_IPS = {
    "127.0.0.1", "192.168.1.100", "192.168.1.200", "192.168.1.201", "192.168.1.202",
    "1.2.3.4",  # numer wersji o wyglądzie adresu
}

ID_PATTERNS = (
    re.compile(r"\bLinkBMS ([0-9A-Fa-f]{6})\b"),
    re.compile(r"\blinkbms_([0-9a-f]{6})_"),
    re.compile(r'"id":\s*"([0-9A-Fa-f]{6})"'),
)
IP_PATTERN = re.compile(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])")


def _is_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return True


def _foreign(text: str) -> list[str]:
    """ID i adresy IP spoza listy przykładów."""
    ids = [m for p in ID_PATTERNS for m in p.findall(text) if m.upper() not in EXAMPLE_IDS]
    ips = [m for m in IP_PATTERN.findall(text) if _is_ip(m) and m not in EXAMPLE_IPS]
    return ids + ips


def test_no_installation_data():
    found = {}
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT)
        if not path.is_file() or path.suffix not in TEXT or SKIP_DIRS & set(rel.parts):
            continue
        if path == pathlib.Path(__file__).resolve():
            continue
        if hits := _foreign(path.read_text(encoding="utf-8")):
            found[str(rel)] = hits
    assert not found, f"Dane spoza listy przykładów: {found}"


def test_scan_detects_foreign_data():
    assert _foreign("LinkBMS D4E5F6") == ["D4E5F6"]
    assert _foreign("sensor.linkbms_d4e5f6_power") == ["d4e5f6"]
    assert _foreign("http://10.20.30.40/data.json") == ["10.20.30.40"]
    assert not _foreign("LinkBMS A1B2C3, 192.168.1.100")
