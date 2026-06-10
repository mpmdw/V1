# Book Scout AI — System Architecture *(archived vision)*

> ⚠️ **ARCHIVED — ASPIRATIONAL VISION, NEVER IMPLEMENTED.** This document described a
> hypothetical full-scale system (Mac Studio + MLX-hosted Qwen models, cloud-GPU layer
> decomposition, a three-model API review panel, PostgreSQL knowledge graph, fine-tuning
> flywheel). **None of it is the live product**, and it is **not** the plan of record.
> The live product and the authoritative plan are in [`../../ROADMAP.md`](../../ROADMAP.md).
> Kept because several of its ideas (edition-keyed knowledge schema, verification before
> trusting a verdict, training-data corpus) re-enter the roadmap in disciplined form.

---

## 1. System Overview

Book Scout is a rare book first edition identification system. Given images of a book (spine, cover, title page, copyright page), it determines:

- **What book is this?** (work identification)
- **What edition?** (publisher, year, country)
- **What printing?** (first printing, second printing, etc.)
- **Is this a true first edition?** (the actual first publication of this work)
- **Estimated value range**
- **Confidence level and supporting evidence**

### Design Principles

1. **Local-first**: Maximize use of local hardware (Apple Silicon) to minimize latency and cost
2. **Layer decomposition**: Separate copyright page into semantic layers for precise analysis
3. **Knowledge-driven**: Publisher-specific rules and edition database inform verdicts
4. **Reviewable**: Complete processing logs enable API review of uncertain cases
5. **Learning**: Every scan contributes to training data for model improvement

---

## 2. Hardware Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         LOCAL (Mac Studio M-series)                  │
│                              512GB Unified Memory                    │
│                                                                      │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────┐  │
│  │   MLX Runtime   │  │   PostgreSQL    │  │    FastAPI Server   │  │
│  │                 │  │   + pgvector    │  │                     │  │
│  │  • Qwen2.5-VL   │  │                 │  │  • REST API         │  │
│  │    -72B (extr.) │  │  • Works        │  │  • Orchestration    │  │
│  │  • Qwen2.5-VL   │  │  • Editions     │  │  • Background jobs  │  │
│  │    -7B (class.) │  │  • Publishers   │  │                     │  │
│  │  • Qwen3-235B   │  │  • Rules        │  │                     │  │
│  │    -A22B (reas.)│  │  • Embeddings   │  │                     │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────────┘  │
│                                                                      │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               │ HTTPS (layer decomposition only)
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      CLOUD GPU (RunPod / Lambda)                     │
│                           A40/A100 48GB VRAM                         │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │                    Qwen-Image-Layered                            ││
│  │                    (Diffusers Pipeline)                          ││
│  │                                                                  ││
│  │   Input: RGBA image         Output: N RGBA layers                ││
│  └─────────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────────┘
                               │
                               │ (Review path only, ~15% of scans)
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         API REVIEW LAYER                             │
│                                                                      │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐            │
│  │ Claude Opus   │  │ Gemini 3 Pro  │  │   GPT-5.2     │            │
│  │ 4.5           │  │               │  │               │            │
│  │               │  │               │  │               │            │
│  │ Reasoning     │  │ Web Search    │  │ Failure       │            │
│  │ Verification  │  │ ISFDB Lookup  │  │ Diagnosis     │            │
│  └───────────────┘  └───────────────┘  └───────────────┘            │
└─────────────────────────────────────────────────────────────────────┘
```

### Model Assignments

| Model | Location | Role | Memory Footprint |
|-------|----------|------|------------------|
| **Qwen2.5-VL-72B** | Local (MLX) | Primary extraction from images | ~80-100GB |
| **Qwen2.5-VL-7B** | Local (MLX) | Layer classification, quick tasks | ~10-15GB |
| **Qwen3-235B-A22B** | Local (MLX) | Final reasoning (MoE, ~22B active) | ~150-200GB |
| **Qwen-Image-Layered** | Cloud GPU | Layer decomposition (CUDA required) | 48GB VRAM |
| **Claude Opus 4.5** | API | Reasoning chain verification | - |
| **Gemini 3 Pro** | API | Web search, external lookups | - |
| **GPT-5.2** | API | Failure pattern diagnosis | - |

### Why This Split?

- **MLX on Apple Silicon**: 512GB unified memory can hold multiple large models simultaneously. No GPU rental costs for primary inference.
- **Cloud GPU for layers only**: Qwen-Image-Layered uses diffusers/CUDA. Only ~15-20% of scans need layer decomposition. Cloud cost: ~$50-200/month.
- **API models for review**: Leverages frontier model capabilities (web search, reasoning) without running them locally. Only invoked for uncertain cases.

---

## 3. Component Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                              API LAYER                               │
│                                                                      │
│  /scan          Full pipeline scan                                   │
│  /extract       Extraction only                                      │
│  /decompose     Layer decomposition only                             │
│  /match         Knowledge graph matching only                        │
│  /review        Request API review                                   │
│  /feedback      Submit user corrections                              │
│  /health        System health checks                                 │
└──────────────────────────────────┬──────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         PIPELINE ORCHESTRATOR                        │
│                                                                      │
│  Chains stages, collects logs, handles failures, routes to review   │
└──────────────────────────────────┬──────────────────────────────────┘
                                   │
        ┌──────────────┬───────────┼───────────┬──────────────┐
        ▼              ▼           ▼           ▼              ▼
┌──────────────┐┌──────────────┐┌──────────────┐┌──────────────┐┌──────────────┐
│  EXTRACTOR   ││ DECOMPOSER   ││ CLASSIFIER   ││   MATCHER    ││  REASONER    │
│              ││              ││              ││              ││              │
│ Qwen2.5-VL   ││ Cloud GPU +  ││ Qwen2.5-VL   ││ Knowledge    ││ Qwen3-235B   │
│ -72B         ││ Local store  ││ -7B          ││ Graph        ││ -A22B        │
│              ││              ││              ││              ││              │
│ Images →     ││ Image →      ││ Layers →     ││ Extraction → ││ All evidence │
│ Structured   ││ RGBA layers  ││ Types +      ││ Candidates + ││ → Verdict    │
│ extraction   ││              ││ OCR text     ││ Rules        ││              │
└──────────────┘└──────────────┘└──────────────┘└──────────────┘└──────────────┘
        │              │           │           │              │
        └──────────────┴───────────┴───────────┴──────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                          PROCESSING LOG                              │
│                                                                      │
│  Complete execution trace: inputs, outputs, timing, confidence,      │
│  reasoning steps, contradictions, failures                           │
└──────────────────────────────────┬──────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                          REVIEW ROUTER                               │
│                                                                      │
│  Evaluates: confidence, contradictions, value, failures, unknowns   │
│  Decision: Fast path (>95% confidence) or Review path               │
└──────────────────────────────────┬──────────────────────────────────┘
                                   │
                    ┌──────────────┴──────────────┐
                    ▼                             ▼
            ┌──────────────┐              ┌──────────────┐
            │  FAST PATH   │              │ REVIEW PATH  │
            │              │              │              │
            │  Return      │              │  API Review  │
            │  verdict     │              │  Claude +    │
            │  directly    │              │  Gemini +    │
            │              │              │  GPT         │
            └──────────────┘              └──────────────┘
                    │                             │
                    └──────────────┬──────────────┘
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        TRAINING COLLECTOR                            │
│                                                                      │
│  Stores: images, local result, API result, user corrections         │
│  Labels: gold (expert), silver (unanimous), bronze (majority)       │
└─────────────────────────────────────────────────────────────────────┘
```

### Component Responsibilities

| Component | Input | Output | Key Responsibility |
|-----------|-------|--------|-------------------|
| **Extractor** | Book images | BookExtraction + confidence | OCR, field extraction, structured output |
| **Decomposer** | Copyright image | RGBA layers + storage URLs | Cloud GPU call, layer storage |
| **Classifier** | Layer images | LayerType + extracted text | Identify number lines, edition statements, etc. |
| **Matcher** | BookExtraction | EditionCandidates + RuleOutcomes | Work ID, edition matching, publisher rules |
| **Reasoner** | ProcessingLog | Verdict + reasoning trace | Synthesize evidence, detect contradictions |
| **Router** | ProcessingLog | ReviewDecision | Determine if API review needed |
| **Reviewer** | ProcessingLog + images | ReviewResult | Orchestrate API calls, synthesize feedback |
| **Collector** | Final result + corrections | TrainingRecord | Build labeled dataset |

---

## 4. Data Flow

### Primary Scan Flow

```
User uploads images
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 1: EXTRACTION                                         │
│                                                             │
│ Input:  [spine.jpg, cover.jpg, title.jpg, copyright.jpg]   │
│ Model:  Qwen2.5-VL-72B (MLX)                                │
│ Output: BookExtraction {                                    │
│           title, author, publisher, year,                   │
│           edition_statement, number_line,                   │
│           number_line_first_digit, ...                      │
│         }                                                   │
│ Log:    extraction, confidence per field, notes             │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 2: LAYER DECOMPOSITION (if copyright page present)   │
│                                                             │
│ Input:  copyright.jpg                                       │
│ Model:  Qwen-Image-Layered (Cloud GPU)                      │
│ Output: [layer_0.png, layer_1.png, ..., layer_N.png]       │
│ Log:    layers, decomposition_time, failures                │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 3: LAYER CLASSIFICATION                               │
│                                                             │
│ Input:  Layer images                                        │
│ Model:  Qwen2.5-VL-7B (MLX)                                 │
│ Output: [                                                   │
│           {type: NUMBER_LINE, text: "1 3 5 7 9 10 8 6 4 2"},│
│           {type: EDITION_STATEMENT, text: "First Edition"}, │
│           {type: PUBLISHER_LOGO, text: null},               │
│           ...                                               │
│         ]                                                   │
│ Log:    classifications, unclassified_layers                │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 4: KNOWLEDGE GRAPH MATCHING                           │
│                                                             │
│ Input:  BookExtraction                                      │
│ Source: PostgreSQL (works, editions, publishers, rules)     │
│ Output: MatchResult {                                       │
│           work_id, candidates: [...],                       │
│           applied_rules: [...],                             │
│           determined_printing: 1,                           │
│           true_first_context: "This IS the true first..."  │
│         }                                                   │
│ Log:    match_result, applied_rules                         │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 5: LOCAL REASONING                                    │
│                                                             │
│ Input:  Complete ProcessingLog                              │
│ Model:  Qwen3-235B-A22B (MLX)                               │
│ Output: Verdict {                                           │
│           edition_description: "US First Edition, 1st Ptg", │
│           printing_number: 1,                               │
│           is_true_first_edition: true,                      │
│           confidence: 0.94,                                 │
│           estimated_value: [800, 5000],                     │
│         }                                                   │
│ Log:    reasoning_trace, contradictions, verdict            │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ REVIEW ROUTING                                              │
│                                                             │
│ Evaluate:                                                   │
│   • confidence < 80%           → REVIEW                     │
│   • contradictions detected    → REVIEW                     │
│   • layer decomposition failed → REVIEW                     │
│   • estimated value > $1000    → REVIEW                     │
│   • unknown work               → REVIEW                     │
│   • all clear                  → FAST PATH                  │
└─────────────────────────────────────────────────────────────┘
        │
        ├─── Fast Path ───▶ Return verdict to user
        │
        └─── Review Path ──▶ API Review ──▶ Return verdict + review
```

### Review Flow

```
ProcessingLog + Images
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ REVIEW EXECUTOR                                             │
│                                                             │
│ Routes to appropriate API based on review reason:           │
│                                                             │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ Claude Opus 4.5                                         │ │
│ │ • "Review this reasoning chain. Is the logic sound?"   │ │
│ │ • "Given this evidence, is the verdict correct?"       │ │
│ │ • Conservative second opinion on high-value items      │ │
│ └─────────────────────────────────────────────────────────┘ │
│                                                             │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ Gemini 3 Pro (with web search)                         │ │
│ │ • "Search for [publisher] first edition identification"│ │
│ │ • "Look up this book on ISFDB"                         │ │
│ │ • "Find auction records for this edition"              │ │
│ └─────────────────────────────────────────────────────────┘ │
│                                                             │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ GPT-5.2                                                 │ │
│ │ • "Diagnose why layer decomposition failed"            │ │
│ │ • "What pattern explains this extraction error?"       │ │
│ │ • Novel problem-solving for edge cases                 │ │
│ └─────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
   ReviewResult {
     verdict_confirmed: bool,
     corrected_verdict: Verdict | null,
     new_information: [...],
     suggested_kg_updates: [...],
     diagnosed_failures: [...],
   }
```

---

## 5. Knowledge Graph Schema

```
┌─────────────────┐       ┌─────────────────┐       ┌─────────────────┐
│     WORKS       │       │    EDITIONS     │       │   PRINTINGS     │
├─────────────────┤       ├─────────────────┤       ├─────────────────┤
│ id              │───┐   │ id              │───┐   │ id              │
│ title           │   │   │ work_id     ────┼───┘   │ edition_id  ────┼───┐
│ author          │   │   │ publisher_id────┼───┐   │ printing_number │   │
│ true_first_id ──┼───┼───│ year            │   │   │ id_rules (JSON) │   │
│                 │   │   │ country         │   │   │ value_low       │   │
│                 │   │   │ is_true_first   │   │   │ value_high      │   │
└─────────────────┘   │   │ value_low       │   │   └─────────────────┘   │
                      │   │ value_high      │   │                         │
                      │   └─────────────────┘   │                         │
                      │                         │                         │
                      │   ┌─────────────────┐   │   ┌─────────────────┐   │
                      │   │   PUBLISHERS    │   │   │ REFERENCE_IMAGES│   │
                      │   ├─────────────────┤   │   ├─────────────────┤   │
                      │   │ id          ────┼───┘   │ id              │   │
                      │   │ name            │       │ printing_id ────┼───┘
                      │   │ aliases[]       │       │ image_type      │
                      │   └─────────────────┘       │ image_url       │
                      │           │                 │ verified        │
                      │           │                 └─────────────────┘
                      │           │                         │
                      │   ┌───────▼─────────┐       ┌───────▼─────────┐
                      │   │ PUBLISHER_RULES │       │ REFERENCE_LAYERS│
                      │   ├─────────────────┤       ├─────────────────┤
                      │   │ id              │       │ id              │
                      │   │ publisher_id    │       │ ref_image_id    │
                      │   │ era_start       │       │ layer_type      │
                      │   │ era_end         │       │ layer_url       │
                      │   │ rule_type       │       │ embedding (vec) │
                      │   │ rule_pattern    │       └─────────────────┘
                      │   │ description     │
                      │   └─────────────────┘
                      │
                      └───────────────────────────────────────────────────
```

### Rule Types

| Rule Type | Pattern Example | Description |
|-----------|-----------------|-------------|
| `NUMBER_LINE_PATTERN` | `^1\s` | Number line must start with 1 |
| `EDITION_STATEMENT_REQUIRED` | `First Edition` | Must contain this text |
| `EDITION_STATEMENT_ABSENT` | `First Edition` | Must NOT contain (later printings) |
| `PRINT_CODE_PATTERN` | `[A-Z]-[A-Z]` | Date codes like "G-P" |
| `GUTTER_CODE` | `\d{2}` | Two-digit codes in gutter |
| `BCE_INDICATOR` | `Book Club Edition` | Marks book club editions |
| `FIRST_PRINTING_MARKER` | `A` | Single letter indicates first |

### Example Data

```sql
-- Publisher
INSERT INTO publishers (id, name, aliases) VALUES 
  ('putnam', 'G. P. Putnam''s Sons', ARRAY['Putnam', 'Putnams']);

-- Publisher Rules (Putnam 1950-1980)
INSERT INTO publisher_rules (publisher_id, era_start, era_end, rule_type, rule_pattern, description) VALUES
  ('putnam', 1950, 1980, 'NUMBER_LINE_PATTERN', '^1\s', 'Number line must begin with 1'),
  ('putnam', 1950, 1980, 'EDITION_STATEMENT_REQUIRED', 'First Edition', 'Must state "First Edition"');

-- Work
INSERT INTO works (id, title, author, true_first_edition_id) VALUES
  ('stranger-siasl', 'Stranger in a Strange Land', 'Robert A. Heinlein', 'stranger-1961-putnam-1');

-- Edition
INSERT INTO editions (id, work_id, publisher_id, year, country, is_true_first, value_low, value_high) VALUES
  ('stranger-1961-putnam', 'stranger-siasl', 'putnam', 1961, 'US', true, 800, 5000);

-- Printings
INSERT INTO printings (id, edition_id, printing_number, value_low, value_high) VALUES
  ('stranger-1961-putnam-1', 'stranger-1961-putnam', 1, 800, 5000),
  ('stranger-1961-putnam-2', 'stranger-1961-putnam', 2, 300, 600),
  ('stranger-1961-putnam-3', 'stranger-1961-putnam', 3, 150, 400);
```

---

## 6. Processing Log Structure

The ProcessingLog is the complete execution trace. It serves as:
1. **Audit trail** — What did the system see and decide?
2. **Review input** — API models review the log, not just images
3. **Training data** — Labeled logs become fine-tuning examples
4. **Debugging** — Pinpoint exactly where failures occur

```
ProcessingLog
├── scan_id: uuid
├── created_at: datetime
├── images: {spine: url, cover: url, title_page: url, copyright_page: url}
│
├── STAGE 1: Extraction
│   ├── extraction: BookExtraction
│   ├── extraction_confidence: {title: 0.99, author: 0.95, number_line: 0.87, ...}
│   └── extraction_notes: ["Number line partially obscured", ...]
│
├── STAGE 2: Layer Decomposition
│   ├── decomposition_success: bool
│   ├── layers: [{index, url, non_transparent_ratio, width, height}, ...]
│   └── decomposition_failures: ["Low contrast prevented separation", ...]
│
├── STAGE 3: Layer Classification
│   ├── classifications: [{layer_index, type, confidence, extracted_text}, ...]
│   └── unclassified_layers: [2, 5]
│
├── STAGE 4: Knowledge Graph Match
│   ├── work_found: bool
│   ├── work_id: "stranger-siasl"
│   ├── candidates: [{edition_id, score, publisher, year}, ...]
│   ├── applied_rules: [{rule_id, passed, evidence, explanation}, ...]
│   └── true_first_context: "This IS the true first edition (Putnam, 1961)"
│
├── STAGE 5: Reasoning
│   ├── reasoning_trace: [
│   │     {step: 1, observation: "Number line starts with 1", inference: "First printing"},
│   │     {step: 2, observation: "States 'First Edition'", inference: "Confirms first edition"},
│   │     ...
│   │   ]
│   └── contradictions: [{field, evidence_a, evidence_b, description, severity}, ...]
│
├── Stage Timing
│   └── stage_logs: [{stage, started_at, completed_at, duration_ms, success}, ...]
│
├── Final Output
│   ├── verdict: Verdict
│   ├── overall_confidence: 0.94
│   └── uncertainty_reasons: []
│
└── Review Flags
    ├── needs_review: false
    ├── review_reasons: []
    └── suggested_review_focus: []
```

---

## 7. Review Routing Logic

```python
def should_review(log: ProcessingLog) -> ReviewDecision:
    reasons = []
    focus = []
    priority = "normal"
    
    # Confidence check
    if log.overall_confidence < 0.80:
        reasons.append(f"Low confidence: {log.overall_confidence:.0%}")
        focus.append("Verify verdict reasoning")
        priority = "high"
    
    # Contradiction check
    if log.contradictions:
        reasons.append(f"Contradictions: {len(log.contradictions)}")
        focus.extend([c.description for c in log.contradictions])
        priority = "high"
    
    # Layer failure check
    if log.decomposition_failures:
        reasons.append("Layer decomposition failed")
        focus.append("Diagnose layer failure")
        focus.append("Extract from original image")
    
    # Value check
    if log.verdict.estimated_value_high > 1000:
        reasons.append(f"High value: ${log.verdict.estimated_value_high}")
        focus.append("Verify edition identification")
    
    # Unknown work check
    if not log.work_found:
        reasons.append("Unknown work")
        focus.append("Web search for book identification")
        focus.append("ISFDB lookup")
    
    # BCE check
    if any("BCE" in w or "book club" in w.lower() for w in log.verdict.warnings):
        reasons.append("Possible book club edition")
        focus.append("Verify not BCE")
    
    return ReviewDecision(
        review=len(reasons) > 0,
        reasons=reasons,
        focus=focus,
        priority=priority,
    )
```

### Review Trigger Summary

| Trigger | Priority | API Focus |
|---------|----------|-----------|
| Confidence < 80% | High | Claude: reasoning verification |
| Contradictions detected | High | Claude: resolve contradictions |
| Layer decomposition failed | Normal | GPT: diagnose failure |
| Value > $1,000 | Normal | Claude: conservative verification |
| Unknown work | Normal | Gemini: web search, ISFDB |
| Possible BCE | Normal | Gemini: verify edition markers |
| Unclassified layers | Low | GPT: classify layers |

---

## 8. Training Data Collection

### Label Tiers

| Tier | Source | Confidence | Use |
|------|--------|------------|-----|
| **Gold** | Expert user correction | 1.0 | Primary training signal |
| **Silver** | All 3 APIs agree + user accepted | 0.95 | High-quality training |
| **Bronze** | 2/3 APIs agree + user accepted | 0.80 | Supplementary training |
| **Copper** | Local only + user accepted | 0.60 | Weak supervision |

### Training Record

```
TrainingRecord
├── scan_id
├── images: {type: url}
├── local_processing_log: ProcessingLog
├── local_verdict: Verdict
│
├── api_reviews (if applicable)
│   ├── claude: {verdict, reasoning, corrections}
│   ├── gemini: {verdict, new_info, sources}
│   └── gpt: {verdict, diagnoses, patterns}
│
├── api_ensemble_verdict: Verdict (if APIs agree)
│
├── user_feedback (if provided)
│   ├── verdict_correct: bool
│   ├── corrections: {field: correct_value}
│   ├── explanation: str
│   └── user_expertise_score: float
│
├── final_label
│   ├── verdict: Verdict
│   ├── tier: gold | silver | bronze | copper
│   ├── confidence: float
│   └── source: "expert_correction" | "api_unanimous" | ...
│
├── diagnosed_errors (from API review)
│   ├── stage: extraction | decomposition | classification | reasoning
│   ├── field: str
│   ├── local_value: any
│   ├── correct_value: any
│   ├── diagnosis: str
│   └── pattern_tag: str  # For clustering similar errors
│
└── created_at, updated_at
```

### The Learning Flywheel

```
     ┌─────────────────────────────────────────────────────┐
     │                                                     │
     ▼                                                     │
   SCAN ──▶ LOCAL PIPELINE ──▶ VERDICT                    │
                │                 │                        │
                │                 ▼                        │
                │            REVIEW ROUTER                 │
                │                 │                        │
                │      ┌─────────┴─────────┐              │
                │      ▼                   ▼              │
                │   FAST PATH         API REVIEW          │
                │      │                   │              │
                │      └─────────┬─────────┘              │
                │                ▼                        │
                │           USER SEES VERDICT             │
                │                │                        │
                │      ┌─────────┴─────────┐              │
                │      ▼                   ▼              │
                │   ACCEPTS            CORRECTS           │
                │      │                   │              │
                │      └─────────┬─────────┘              │
                ▼                ▼                        │
           TRAINING RECORD CREATED                        │
                │                                         │
                ▼                                         │
           LABELED DATASET GROWS                          │
                │                                         │
                ▼                                         │
           FINE-TUNE LOCAL MODELS                         │
                │                                         │
                ▼                                         │
           LOCAL ACCURACY IMPROVES ────────────────────────┘
```

---

## 9. API Design Overview

### Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `POST /scan` | Full pipeline | Complete scan with verdict |
| `POST /extract` | Extraction only | Just bibliographic extraction |
| `POST /decompose` | Layers only | Layer decomposition + classification |
| `POST /match` | Matching only | Knowledge graph lookup |
| `POST /review` | Request review | Force API review of a scan |
| `POST /feedback` | Submit correction | User feedback on verdict |
| `GET /health` | Health check | System and model status |
| `GET /health/models` | Model status | Individual model availability |

### Response Shapes

```python
# Full scan response
ScanResponse {
    verdict: Verdict
    processing_log: ProcessingLog
    review_decision: ReviewDecision
    review_result: ReviewResult | null  # If review was triggered
}

# Verdict
Verdict {
    work_id: str | null
    edition_id: str | null
    title: str
    author: str
    publisher: str | null
    year: int | null
    edition_description: str        # "US First Edition, First Printing"
    printing_number: int | null
    is_first_printing: bool
    is_true_first_edition: bool
    true_first_context: str | null  # Context about true first
    estimated_value_low: int | null
    estimated_value_high: int | null
    confidence: float
    warnings: list[str]             # BCE indicators, condition issues
}
```

---

## 10. Deployment Architecture

### Development

```
MacBook Pro M3 Max (128GB)
├── FastAPI server (uvicorn)
├── PostgreSQL (Docker or local)
├── MLX models (7B variants for speed)
└── Cloud GPU (on-demand for layer testing)
```

### Production

```
Mac Studio (512GB)
├── FastAPI server (gunicorn + uvicorn workers)
├── PostgreSQL (Docker with volume)
├── MLX models (72B extraction, 235B reasoning)
├── Background job queue (for async scans)
└── Cloud GPU (persistent for layer decomposition)
```

### Scaling Considerations

- **Vertical scaling**: Mac Studio handles significant load
- **Async processing**: Large scans run as background jobs
- **Layer decomposition**: Can horizontally scale cloud GPU workers
- **API review**: Pay-per-call, scales automatically
- **Database**: Single PostgreSQL instance sufficient for millions of records

---

## 11. Future Extensions

### Planned

- **Mobile app**: React Native, camera integration
- **Batch scanning**: Multiple books in one session
- **Collection management**: Track user's library
- **Market integration**: Price alerts, dealer integration

### Possible

- **Multi-modal input**: Video walkthrough of book
- **Audio description**: Voice-based identification
- **AR overlay**: Point camera, see edition info
- **Dealer network**: Share scans between trusted dealers
