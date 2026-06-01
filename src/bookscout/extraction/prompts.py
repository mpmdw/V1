"""Prompt(s) for the extraction stage."""

EXTRACTION_PROMPT = """You are a rare-book cataloguer examining ONE photo of a book. It may be \
the cover, the title page, the copyright page, a limitation page, the dust jacket, the spine, \
or something else — figure out which.

First classify the photo, then extract the fields you can actually see. Return ONLY a single \
JSON object — no markdown, no code fences, no commentary.

Rules:
- Set `image_type` to ONE of: "cover", "title_page", "copyright_page", "limitation_page",
  "dust_jacket", "spine", "other".
- Copy text EXACTLY as printed (preserve capitalization and punctuation).
- Use null for any field NOT VISIBLE in THIS photo. Do not guess or infer from memory. A cover
  shows a title/author but does NOT show the edition statement, number line, or publisher
  imprint — leave those null unless you can literally read them here.
- `edition_statement`, `printing_statement`, `number_line`, `copyright_year`, and the
  publisher imprint normally appear only on the COPYRIGHT PAGE. Only fill them if this photo is
  that page and you can read them.
- If a number line (a row like "1 3 5 7 9 10 8 6 4 2") is present, record it in `number_line`
  and its FIRST printed digit in `number_line_first_digit`.
- If this is a limitation page or it states a limitation (e.g. "No. 1 of 250", "Limited to 500
  copies", "Signed limited edition"), put that text in `limitation_statement`.
- Note Book Club Edition indicators ("Book Club Edition", a blind-stamp/gutter code, a jacket
  with no printed price) in `bce_indicators`.
- Put all text you can read in this photo into `raw_text`.

JSON schema (all fields required; use null where not visible):
{
  "image_type": string,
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
  "limitation_statement": string | null,
  "bce_indicators": [string],
  "raw_text": string | null
}
"""
