"""Atheris fuzzing harness for prompt-craft parsers, validators, and stdlib PNG reader.

Exercises CPU-only, network-free entrypoints:
- Contract JSON loading, $schema enforcement, inheritance resolution, question DAG, linting, hashing
- Threshold calibration table loading, fingerprinting, and zone grading
- Holdout JSONL manifest and scored-row parsing
- Compiled synthesizer artifact loading
- Provenance asset-record and disposition JSON loading
- Reference sheet parsing
- Stdlib filter-0 PNG parser and hex palette parsing
- CLI argument parsing on read-only commands
"""

from __future__ import annotations

import contextlib
import json
import shlex
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

try:
    import atheris
except ImportError:  # pragma: no cover - native atheris wheel runs on Linux fuzzers
    atheris = None  # type: ignore[assignment]

if atheris is not None:  # pragma: no cover
    with atheris.instrument_imports():
        from pydantic import ValidationError
        from typer.testing import CliRunner

        from pcraft.cli import app as cli_app
        from pcraft.core.contract.compile_questions import compile_questions
        from pcraft.core.contract.hash import contract_hash
        from pcraft.core.contract.lint import lint_contract
        from pcraft.core.contract.loader import _read_contract, resolve
        from pcraft.core.contract.schema import Contract
        from pcraft.core.gate.holdout import load_manifest, load_scored
        from pcraft.core.gate.thresholds import load_thresholds
        from pcraft.core.optimize.artifact import load_pinned
        from pcraft.core.receipt.asset_record import load as load_record
        from pcraft.core.receipt.disposition import load_disposition
        from pcraft.domains.image.scaffold import read_reference_sheet
        from pcraft.domains.image.verifier import palette_verifier
        from pcraft.errors import PromptCraftError
else:
    from pydantic import ValidationError
    from typer.testing import CliRunner

    from pcraft.cli import app as cli_app
    from pcraft.core.contract.compile_questions import compile_questions
    from pcraft.core.contract.hash import contract_hash
    from pcraft.core.contract.lint import lint_contract
    from pcraft.core.contract.loader import _read_contract, resolve
    from pcraft.core.contract.schema import Contract
    from pcraft.core.gate.holdout import load_manifest, load_scored
    from pcraft.core.gate.thresholds import load_thresholds
    from pcraft.core.optimize.artifact import load_pinned
    from pcraft.core.receipt.asset_record import load as load_record
    from pcraft.core.receipt.disposition import load_disposition
    from pcraft.domains.image.scaffold import read_reference_sheet
    from pcraft.domains.image.verifier import palette_verifier
    from pcraft.errors import PromptCraftError

_MAX_INPUT_BYTES = 65_536
_CLI_RUNNER = CliRunner()
_READONLY_CLI_CMDS = frozenset({"--version", "--help", "schema", "list", "validate", "doctor"})


def _exercise_in_memory_models(text: str) -> None:
    for line in text.splitlines()[:4]:
        palette_verifier._parse_hex(line.strip())

    try:
        parsed: Any = json.loads(text)
    except ValueError:
        return

    try:
        contract = Contract.model_validate(parsed)
    except (ValidationError, PromptCraftError):
        return

    try:
        resolved = resolve(contract, lambda _cid: None)
    except PromptCraftError:
        return

    compile_questions(resolved)
    lint_contract(resolved)
    contract_hash(resolved)


def _exercise_disk_parsers(data: bytes) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)

        contract_path = base / "fuzz.contract.json"
        contract_path.write_bytes(data)
        try:
            contract = _read_contract(contract_path)
            resolved = resolve(contract, lambda _cid: None)
            compile_questions(resolved)
            lint_contract(resolved)
        except PromptCraftError:
            pass

        thresholds_path = base / "thresholds.json"
        thresholds_path.write_bytes(data)
        try:
            table = load_thresholds(thresholds_path)
            table.fingerprint()
        except PromptCraftError:
            pass

        holdout_path = base / "holdout.jsonl"
        holdout_path.write_bytes(data)
        for loader in (load_manifest, load_scored):
            with contextlib.suppress(PromptCraftError):
                loader(holdout_path)

        artifact_path = base / "artifact.json"
        artifact_path.write_bytes(data)
        with contextlib.suppress(PromptCraftError):
            load_pinned(artifact_path)

        record_path = base / "record.json"
        record_path.write_bytes(data)
        with contextlib.suppress(PromptCraftError):
            load_record(record_path)

        disp_path = base / "disposition.json"
        disp_path.write_bytes(data)
        with contextlib.suppress(PromptCraftError):
            load_disposition(disp_path)

        sheet_path = base / "sheet.json"
        sheet_path.write_bytes(data)
        with contextlib.suppress(PromptCraftError):
            read_reference_sheet(sheet_path)

        png_path = base / "image.png"
        png_path.write_bytes(data)
        palette_verifier._png_declared_size(png_path)
        palette_verifier._png_complete_rows(data)
        with contextlib.suppress(PromptCraftError):
            palette_verifier._load_png_filter0(png_path)


def _exercise_cli_parser(text: str) -> None:
    line = text.splitlines()[0][:256] if text else ""
    try:
        tokens = shlex.split(line)
    except ValueError:
        return
    if not tokens or tokens[0] not in _READONLY_CLI_CMDS:
        return
    result = _CLI_RUNNER.invoke(cli_app, tokens[:4])
    if result.exception is not None and not isinstance(result.exception, SystemExit):
        raise result.exception


def TestOneInput(data: bytes) -> None:  # noqa: N802 - Atheris entrypoint convention
    if not data or len(data) > _MAX_INPUT_BYTES:
        return

    text = data.decode("utf-8", errors="replace")
    _exercise_in_memory_models(text)
    _exercise_disk_parsers(data)
    _exercise_cli_parser(text)


def main(argv: list[str] | None = None) -> int:  # pragma: no cover
    if atheris is None:
        raise RuntimeError("atheris is required to run the continuous fuzzer (Linux/libFuzzer).")
    atheris.Setup(sys.argv if argv is None else argv, TestOneInput)
    atheris.Fuzz()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
