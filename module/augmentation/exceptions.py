"""Domain-specific exceptions for augmentation failures.

Augmenters wrap provider-specific errors (OpenAI rate limits, JSON parse
failures, etc.) into AugmentationError so the process layer can catch
exactly one exception type and apply a consistent fallback.
"""
from __future__ import annotations


class AugmentationError(Exception):
    """Raised when an augmentation step cannot produce usable output."""
