"""Deterministic cross-platform corpus tests exercising the Atheris fuzz target."""

from __future__ import annotations

import json
import random
import struct
import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fuzz.fuzz_prompt_craft import TestOneInput  # noqa: E402

_EXAMPLE_CONTRACT = (
    ROOT
    / "src"
    / "pcraft"
    / "domains"
    / "image"
    / "subdomains"
    / "sprite"
    / "contracts"
    / "factions"
    / "example.faction.contract.json"
).read_bytes()

_EXAMPLE_THRESHOLDS = (
    ROOT
    / "src"
    / "pcraft"
    / "domains"
    / "image"
    / "subdomains"
    / "sprite"
    / "thresholds"
    / "sprite.calibration.json"
).read_bytes()

_EXAMPLE_ARTIFACT = (
    ROOT / "src" / "pcraft" / "domains" / "image" / "compiled" / "sprite.synth.v1.json"
).read_bytes()


def _malformed_png(ihdr_body: bytes, idat_payload: bytes = b"") -> bytes:
    ihdr = struct.pack(">I", len(ihdr_body)) + b"IHDR" + ihdr_body + struct.pack(">I", 0)
    idat = struct.pack(">I", len(idat_payload)) + b"IDAT" + idat_payload + struct.pack(">I", 0)
    iend = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", 0)
    return b"\x89PNG\r\n\x1a\n" + ihdr + idat + iend


_CORPUS_SEEDS: tuple[bytes, ...] = (
    b"",
    b"\x00",
    b"\xff\xfe\xfd\x80",
    b"\xef\xbb\xbf{}\r\n",
    b"{}",
    b"[]",
    b"null",
    b"12345",
    b'"just a string"',
    json.dumps({"id": "c1", "level": "faction", "must_have": []}).encode("utf-8"),
    json.dumps({"id": "c2", "level": "character", "extends": "c2"}).encode("utf-8"),
    json.dumps({"$schema": "prompt-craft/contract.v99", "id": "c3", "level": "faction"}).encode(
        "utf-8"
    ),
    json.dumps({"faction": "f", "character": "c", "traits": [{}], "drift_cues": 123}).encode(
        "utf-8"
    ),
    json.dumps(
        {
            "faction": "f",
            "character": "c",
            "traits": [{"id": "t", "kind": "pose"}],
            "faction_plate": "bad\x00.png",
        }
    ).encode("utf-8"),
    json.dumps({"label": "present", "score": 0.9, "band_key": "vqa"}).encode("utf-8"),
    b"\x89PNG\r\n\x1a\n",
    _malformed_png(b"short"),
    _malformed_png(struct.pack(">IIBBBBB", 0, 0, 8, 2, 0, 0, 0)),
    _malformed_png(struct.pack(">IIBBBBB", 100_000, 100_000, 8, 2, 0, 0, 0)),
    _malformed_png(struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0), b"not-zlib"),
    _malformed_png(
        struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0), zlib.compress(b"\x00\xff\x00\x00")
    ),
    b"--version\n",
    b"--help\n",
    b"schema\n",
    b"list --help\n",
    _EXAMPLE_CONTRACT,
    _EXAMPLE_THRESHOLDS,
    _EXAMPLE_ARTIFACT,
    b"A" * 70_000,
)


def test_fuzz_corpus_seeds() -> None:
    for seed in _CORPUS_SEEDS:
        TestOneInput(seed)


def test_fuzz_corpus_deterministic_random_bytes() -> None:
    rng = random.Random(20261208)
    for i in range(200):
        size = i % 512
        TestOneInput(rng.randbytes(size))


def test_fuzz_regression_guards(tmp_path: Path) -> None:
    from pcraft.core.contract.loader import _read_contract
    from pcraft.core.gate.holdout import load_manifest
    from pcraft.core.gate.thresholds import load_thresholds
    from pcraft.core.optimize.artifact import load_pinned
    from pcraft.core.receipt.asset_record import load as load_record
    from pcraft.core.receipt.disposition import load_disposition
    from pcraft.domains.image.scaffold import read_reference_sheet
    from pcraft.domains.image.verifier.palette_verifier import _load_png_filter0
    from pcraft.errors import PromptCraftError

    # 1. Invalid UTF-8 across all JSON/JSONL loaders raises PromptCraftError, not UnicodeDecodeError
    bad_utf8 = tmp_path / "bad.json"
    bad_utf8.write_bytes(b"\xff\xfe\x80")
    for fn, expected_code in (
        (_read_contract, "IO_CONTRACT_READ"),
        (load_thresholds, "IO_THRESHOLDS_READ"),
        (load_manifest, "IO_HOLDOUT_READ"),
        (load_pinned, "IO_ARTIFACT_READ"),
        (load_record, "IO_RECORD_READ"),
        (load_disposition, "IO_DISPOSITION_READ"),
        (read_reference_sheet, "INPUT_SCAFFOLD_SHEET"),
    ):
        with pytest.raises(PromptCraftError) as exc:
            fn(bad_utf8)
        assert exc.value.code == expected_code

    # 2. Scaffold sheet non-list drift_cues and NUL byte plate path raise PromptCraftError
    bad_cues = tmp_path / "cues.json"
    bad_cues.write_text(
        json.dumps(
            {
                "faction": "f",
                "character": "c",
                "traits": [{"id": "t", "kind": "pose"}],
                "drift_cues": 42,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(PromptCraftError) as exc:
        read_reference_sheet(bad_cues)
    assert exc.value.code == "INPUT_SCAFFOLD_SHEET"

    bad_plate = tmp_path / "plate.json"
    bad_plate.write_text(
        json.dumps(
            {
                "faction": "f",
                "character": "c",
                "faction_plate": "bad\x00.png",
                "traits": [{"id": "t", "kind": "pose"}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(PromptCraftError) as exc:
        read_reference_sheet(bad_plate)
    assert exc.value.code == "INPUT_SCAFFOLD_PLATE"

    # 3. Malformed / bomb / corrupt PNG in stdlib PNG reader raises PromptCraftError, never struct.error/zlib.error
    for payload in (
        _malformed_png(b"short"),
        _malformed_png(struct.pack(">IIBBBBB", 0, 0, 8, 2, 0, 0, 0)),
        _malformed_png(struct.pack(">IIBBBBB", 100_000, 100_000, 8, 2, 0, 0, 0)),
        _malformed_png(struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0), b"not-zlib"),
    ):
        png_file = tmp_path / "bad.png"
        png_file.write_bytes(payload)
        with pytest.raises(PromptCraftError) as exc:
            _load_png_filter0(png_file)
        assert exc.value.code == "RUNTIME_VERIFIER_CALL_FAILED"
