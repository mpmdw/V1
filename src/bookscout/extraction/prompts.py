"""Prompt(s) for the extraction stage."""

EXTRACTION_PROMPT = """You are a rare-book cataloguer examining the COPYRIGHT PAGE of a book.

Extract the following fields and return them as a single JSON object. Return ONLY the JSON
object — no markdown, no code fences, no commentary.

Rules:
- Copy text EXACTLY as printed (preserve capitalization and punctuation).
- Use null for any field that is not present on the page. Do not guess.
- If a number line (a row of digits like "1 3 5 7 9 10 8 6 4 2") is present, record it in
  `number_line` and also record its FIRST printed digit as an integer in
  `number_line_first_digit`.
- Look for Book Club Edition indicators (the words "Book Club Edition", a blind-stamp or
  gutter code on the rear board, or a dust jacket with no printed price) and list any you
  find in `bce_indicators`.
- Put the full text you can read on the page into `raw_text`.

JSON schema (all fields required; use null where unknown):
{
  "title": string | null,
  "author": string | null,
  "publisher": string | null,
  "publisher_location": string | null,
  "year": integer | null,
  "edition_statement": string | null,
  "printing_statement": string | null,
  "number_line": string | null,
  "number_line_first_digit": integer | null,
  "copyright_year": integer | null,
  "price": string | null,
  "bce_indicators": [string],
  "raw_text": string | null
}
"""
