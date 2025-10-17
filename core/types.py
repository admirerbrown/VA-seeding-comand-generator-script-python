"""Lightweight models used by the standalone core bundle."""

from enum import Enum
from typing import List
from pydantic import BaseModel, Field


class FileType(str, Enum):
    """Supported file types."""
    STRUCTURE = "structure"
    HIST = "hist"
    INSX = "insx"
    CAS = "cas"
    BMPERFSUM = "bmperfsum"
    MDPERFSUM = "mdperfsum"


class Environment(str, Enum):
    """Supported environments."""
    LOCAL = "local"
    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


class ValidationResult(BaseModel):
    """Result of input validation."""
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
