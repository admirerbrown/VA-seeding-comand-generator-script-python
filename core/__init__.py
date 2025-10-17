"""Minimal core package exposing validator and command generator."""

import importlib
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any


def _load_env_file() -> None:
	"""Load environment variables from a local .env file if present."""
	try:
		env_path = Path(__file__).resolve().parent.parent / ".env"
	except Exception:
		return

	if not env_path.exists():
		return

	try:
		for line in env_path.read_text(encoding="utf-8").splitlines():
			stripped = line.strip()
			if not stripped or stripped.startswith("#") or "=" not in stripped:
				continue
			key, value = stripped.split("=", 1)
			key = key.strip()
			value = value.strip().strip('"').strip("'")
			os.environ.setdefault(key, value)
	except Exception:
		# Non-fatal: skip silently if file cannot be parsed
		return


_load_env_file()

if TYPE_CHECKING:  # pragma: no cover - import hints only
	from .validator import Validator
	from .command_generator import CommandGenerator
	from .helpers import extract_metadata_from_dataframe, extract_package_ref_from_meta
	from .types import ValidationResult, Environment, FileType


__all__ = [
	"Validator",
	"CommandGenerator",
	"extract_metadata_from_dataframe",
	"extract_package_ref_from_meta",
	"ValidationResult",
	"Environment",
	"FileType",
]


_ATTR_TO_MODULE = {
	"Validator": (".validator", "Validator"),
	"CommandGenerator": (".command_generator", "CommandGenerator"),
	"extract_metadata_from_dataframe": (".helpers", "extract_metadata_from_dataframe"),
	"extract_package_ref_from_meta": (".helpers", "extract_package_ref_from_meta"),
	"ValidationResult": (".types", "ValidationResult"),
	"Environment": (".types", "Environment"),
	"FileType": (".types", "FileType"),
}


def __getattr__(name: str) -> Any:  # pragma: no cover - simple dispatch
	if name in _ATTR_TO_MODULE:
		module_name, attr_name = _ATTR_TO_MODULE[name]
		module = importlib.import_module(module_name, __name__)
		value = getattr(module, attr_name)
		globals()[name] = value
		return value
	raise AttributeError(f"module 'core' has no attribute '{name}'")


def __dir__() -> list[str]:  # pragma: no cover - cosmetic
	return sorted(list(globals().keys()) + __all__)
