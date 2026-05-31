"""Extraction stage: image -> structured BookExtraction."""

from bookscout.extraction.extractor import extract, parse_extraction_json
from bookscout.extraction.schemas import BookExtraction, ExtractionResult

__all__ = ["extract", "parse_extraction_json", "BookExtraction", "ExtractionResult"]
