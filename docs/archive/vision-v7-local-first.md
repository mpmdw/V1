# Book Scout AI v7: Local-First with API Review *(archived vision)*

> ⚠️ **ARCHIVED — ASPIRATIONAL VISION, NEVER IMPLEMENTED.** This was a design exploration
> for a local-first pipeline (MLX Qwen models + layer decomposition) reviewed by API models.
> The project instead shipped a Claude-powered web app; see
> [`../../ROADMAP.md`](../../ROADMAP.md) for the plan of record. Kept for its still-useful
> ideas: the processing-log-as-interface concept, contradiction detection, independent
> verification of verdicts, and failure-pattern diagnosis.

**Core insight: Local pipeline does the work. API models review the work product, diagnose failures, and fill knowledge gaps.**

---

## Why This Architecture

The API models (GPT, Claude, Gemini) **cannot do layer decomposition**. That's unique to Qwen-Image-Layered running locally. So running them in parallel for extraction is redundant — they're just doing a worse version of what your local pipeline already does.

Instead, use API models for what they're uniquely good at:
- **Reviewing reasoning** — Does this logic chain make sense?
- **Diagnosing failures** — Why did layer decomposition fail here?
- **Web search** — What are the actual publisher rules for Gnome Press 1950-1955?
- **Knowledge gaps** — Is this a known variant? What does ISFDB say?
- **Arbitration** — When local pipeline is uncertain, provide expert opinion

---

## The Processing Log

Everything the local pipeline does gets logged. This log is the interface between local processing and API review.

```python
@dataclass
class ProcessingLog:
    """
    Complete trace of local pipeline execution.
    This is what API models see when reviewing.
    """
    
    # Input
    scan_id: str
    images: Dict[str, ImageRef]  # URLs to stored images
    
    # Stage 1: Initial Extraction
    extraction: ExtractionResult
    extraction_confidence: Dict[str, float]  # Per-field confidence
    extraction_notes: List[str]  # Model's observations
    
    # Stage 2: Layer Decomposition
    layer_decomposition: LayerDecompositionResult
    layers: List[LayerInfo]
    layer_failures: List[str]  # Any errors or anomalies
    
    # Stage 3: Layer Classification
    layer_classifications: Dict[int, LayerClassification]
    classification_confidence: Dict[int, float]
    unclassified_layers: List[int]
    
    # Stage 4: Layer Analysis
    layer_ocr_results: Dict[int, OCRResult]
    layer_embeddings: Dict[int, List[float]]
    reference_matches: List[ReferenceMatch]  # Similarity to known editions
    
    # Stage 5: Knowledge Graph Matching
    work_identification: WorkMatch
    candidate_editions: List[EditionCandidate]
    applied_rules: List[PublisherRule]
    rule_outcomes: Dict[str, RuleOutcome]
    
    # Stage 6: Local Reasoning
    reasoning_trace: List[ReasoningStep]  # Chain of thought
    contradictions_detected: List[Contradiction]
    confidence_factors: Dict[str, float]
    
    # Final Output
    verdict: Verdict
    overall_confidence: float
    uncertainty_reasons: List[str]
    
    # Flags for Review
    needs_review: bool
    review_reasons: List[str]
    suggested_review_focus: List[str]


@dataclass  
class LayerInfo:
    index: int
    image_url: str
    non_transparent_ratio: float  # How much content vs transparency
    bounding_box: Tuple[int, int, int, int]
    
@dataclass
class LayerClassification:
    layer_index: int
    predicted_type: str  # NUMBER_LINE, PUBLISHER_LOGO, etc.
    confidence: float
    extracted_text: Optional[str]
    reasoning: str

@dataclass
class ReasoningStep:
    step: int
    observation: str
    inference: str
    confidence_impact: float

@dataclass
class Contradiction:
    field: str
    evidence_a: str
    evidence_b: str
    description: str
```

---

## The Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              USER SCAN                                       │
│                                                                              │
│                           📱 Images captured                                 │
│                                  │                                           │
│                                  ▼                                           │
│  ════════════════════════════════════════════════════════════════════════   │
│                                                                              │
│                         LOCAL PIPELINE (Mac Studio)                          │
│                         ───────────────────────────                          │
│                                                                              │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐   │
│  │ Extraction  │───▶│ Layer       │───▶│ Layer       │───▶│ Knowledge   │   │
│  │ Qwen3-VL-72B│    │ Decompose   │    │ Classify    │    │ Graph Match │   │
│  └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘   │
│         │                  │                  │                  │          │
│         ▼                  ▼                  ▼                  ▼          │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                        PROCESSING LOG                                 │   │
│  │                                                                       │   │
│  │  Every step logged: inputs, outputs, confidence, failures, reasoning │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                  │                                           │
│                                  ▼                                           │
│                    ┌─────────────────────────┐                              │
│                    │    LOCAL REASONING      │                              │
│                    │    Qwen3-235B Thinking  │                              │
│                    │                         │                              │
│                    │    Produces: verdict +  │                              │
│                    │    reasoning trace      │                              │
│                    └────────────┬────────────┘                              │
│                                 │                                            │
│                                 ▼                                            │
│                    ┌─────────────────────────┐                              │
│                    │    REVIEW ROUTER        │                              │
│                    │                         │                              │
│                    │    Confidence > 95%     │──── FAST PATH ────▶ User    │
│                    │    No contradictions    │                              │
│                    │    Known edition        │                              │
│                    │                         │                              │
│                    │    Otherwise...         │──── REVIEW PATH ────┐       │
│                    └─────────────────────────┘                     │       │
│                                                                     │       │
│  ═══════════════════════════════════════════════════════════════════│═════  │
│                                                                     │       │
│                            API REVIEW LAYER                         │       │
│                            ────────────────                         ▼       │
│                                                                              │
│    ┌────────────────────────────────────────────────────────────────────┐   │
│    │                                                                     │   │
│    │   REVIEW CONTEXT (sent to API models):                             │   │
│    │                                                                     │   │
│    │   • Original images                                                 │   │
│    │   • Complete processing log                                         │   │
│    │   • Extracted layers (as images)                                    │   │
│    │   • Local verdict + reasoning trace                                 │   │
│    │   • Specific questions / uncertainty reasons                        │   │
│    │                                                                     │   │
│    └────────────────────────────────────────────────────────────────────┘   │
│                                  │                                           │
│                    ┌─────────────┼─────────────┐                            │
│                    ▼             ▼             ▼                            │
│              ┌──────────┐  ┌──────────┐  ┌──────────┐                       │
│              │ Claude   │  │ Gemini   │  │ GPT-5.2  │                       │
│              │ Opus 4.5 │  │ 3 Pro    │  │          │                       │
│              └────┬─────┘  └────┬─────┘  └────┬─────┘                       │
│                   │             │             │                              │
│                   │     ┌───────┴───────┐     │                              │
│                   │     │  + Web Search │     │                              │
│                   │     │  + ISFDB      │     │                              │
│                   │     │  + Auction DB │     │                              │
│                   │     └───────────────┘     │                              │
│                   │             │             │                              │
│                   └─────────────┼─────────────┘                              │
│                                 ▼                                            │
│                    ┌─────────────────────────┐                              │
│                    │    REVIEW SYNTHESIS     │                              │
│                    │                         │                              │
│                    │  • Validate local logic │                              │
│                    │  • Diagnose failures    │                              │
│                    │  • Fill knowledge gaps  │                              │
│                    │  • Resolve uncertainty  │                              │
│                    └────────────┬────────────┘                              │
│                                 │                                            │
│                                 ▼                                            │
│                    ┌─────────────────────────┐                              │
│                    │    FINAL VERDICT        │                              │
│                    │    + Diagnostic Report  │                              │
│                    └─────────────────────────┘                              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Review Triggers

Not every scan needs API review. Route based on:

```python
class ReviewRouter:
    def should_review(self, log: ProcessingLog) -> ReviewDecision:
        
        # Always review
        if log.overall_confidence < 0.80:
            return ReviewDecision(
                review=True,
                reason="low_confidence",
                focus=["verify verdict", "check reasoning chain"]
            )
        
        if log.contradictions_detected:
            return ReviewDecision(
                review=True,
                reason="contradictions",
                focus=[f"resolve: {c.description}" for c in log.contradictions_detected]
            )
        
        if log.layer_failures:
            return ReviewDecision(
                review=True,
                reason="layer_decomposition_failed",
                focus=["diagnose layer failure", "extract from original image"]
            )
        
        if log.verdict.estimated_value > 1000:
            return ReviewDecision(
                review=True,
                reason="high_value",
                focus=["verify edition", "check for BCE indicators"]
            )
        
        if not log.work_identification.found:
            return ReviewDecision(
                review=True,
                reason="unknown_book",
                focus=["identify work via web search", "find edition information"]
            )
        
        if log.unclassified_layers:
            return ReviewDecision(
                review=True,
                reason="unclassified_layers",
                focus=["classify unknown layers", "check for missed indicators"]
            )
        
        # Don't review
        if (log.overall_confidence >= 0.95 and 
            not log.contradictions_detected and
            log.work_identification.found and
            log.verdict.edition_id in KNOWN_EDITIONS):
            return ReviewDecision(review=False, reason="high_confidence_known")
        
        # Default: review
        return ReviewDecision(
            review=True,
            reason="default",
            focus=["general verification"]
        )
```

---

## API Review Prompts

### Verdict Verification

```python
VERDICT_VERIFICATION_PROMPT = """
You are an expert rare book appraiser reviewing an automated assessment.

## Original Images
[spine, cover, title_page, copyright_page images attached]

## Extracted Layers
[Individual layer images from copyright page attached]

## Processing Log Summary

### Extraction Results
{extraction_summary}

### Layer Classifications
{layer_classifications}

### Knowledge Graph Match
Work: {work_title} by {author}
Matched Edition: {matched_edition}
Applied Publisher Rules: {applied_rules}

### Local Reasoning Trace
{reasoning_trace}

### Local Verdict
{verdict}
Confidence: {confidence}

### Uncertainty Reasons
{uncertainty_reasons}

## Your Task

1. Review the reasoning chain. Does each step follow logically?
2. Check the layer classifications. Do they look correct based on the images?
3. Verify the verdict against your knowledge of this book/publisher.
4. If you disagree, explain why and provide the correct assessment.

Respond with:
{
  "verdict_correct": true/false,
  "confidence_in_local": 0.0-1.0,
  "issues_found": [...],
  "corrected_verdict": {...} or null,
  "reasoning": "..."
}
"""
```

### Failure Diagnosis

```python
FAILURE_DIAGNOSIS_PROMPT = """
You are debugging an automated book assessment system.

## The Problem
{failure_description}

## Processing Log
{full_processing_log}

## Specific Failure Point
Stage: {failed_stage}
Error: {error_message}
Input at failure: {input_state}

## Images
[Original images + any partial layer outputs attached]

## Your Task

1. Diagnose why the failure occurred
2. Suggest what the correct output should be
3. Recommend how to handle similar cases in the future

Respond with:
{
  "diagnosis": "...",
  "root_cause": "...",
  "correct_output": {...},
  "recommendation": "...",
  "similar_cases_pattern": "..."  // For training data tagging
}
"""
```

### Knowledge Gap Filling

```python
KNOWLEDGE_GAP_PROMPT = """
You are a rare book research assistant with web search capabilities.

## The Question
{specific_question}

## Context
Book: {title} by {author}
Publisher: {publisher}
Year: {year}
Current Knowledge Graph Entry: {kg_entry or "NOT FOUND"}

## What We Need

{specific_information_needed}

## Your Task

1. Search for authoritative information about this book/edition
2. Find publisher-specific rules if applicable
3. Identify any known variants or points
4. Provide source citations

Respond with:
{
  "answer": "...",
  "sources": [...],
  "confidence": 0.0-1.0,
  "suggested_kg_update": {...} or null,
  "additional_context": "..."
}
"""
```

---

## Dataset Building: Phase 1 (Bootstrap)

During initial development, use a different flow to build your training dataset:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         BOOTSTRAP DATASET BUILDING                           │
│                                                                              │
│   Goal: Build labeled dataset before local pipeline is trained              │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                                                                      │   │
│   │   FOR EACH SCAN:                                                    │   │
│   │                                                                      │   │
│   │   1. Run local pipeline (untrained/base models)                     │   │
│   │      → Produces: extraction, layers, verdict, full log              │   │
│   │                                                                      │   │
│   │   2. Run API-only extraction (no layers, just images)               │   │
│   │      → Gemini, Claude, GPT each produce extraction + verdict        │   │
│   │                                                                      │   │
│   │   3. Compare:                                                        │   │
│   │      - Local verdict vs API ensemble                                │   │
│   │      - Field-by-field agreement                                     │   │
│   │      - Confidence levels                                            │   │
│   │                                                                      │   │
│   │   4. API models review local log:                                   │   │
│   │      "Given this processing log, is the local verdict correct?"     │   │
│   │      "What did local get wrong?"                                    │   │
│   │      "What would you diagnose as the failure mode?"                 │   │
│   │                                                                      │   │
│   │   5. Generate ground truth label:                                   │   │
│   │      - If all agree: high-confidence label                          │   │
│   │      - If APIs agree but local differs: APIs probably right         │   │
│   │      - If APIs disagree: needs human review                         │   │
│   │                                                                      │   │
│   │   6. Store training record with diagnosis                           │   │
│   │                                                                      │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Bootstrap Training Record

```python
@dataclass
class BootstrapTrainingRecord:
    """
    Training record generated during bootstrap phase.
    Includes both predictions and diagnostic information.
    """
    
    scan_id: str
    images: Dict[str, str]  # URLs
    
    # Local pipeline output (what we're training)
    local_log: ProcessingLog
    local_verdict: Verdict
    
    # API-only predictions (baseline comparison)
    api_extractions: Dict[str, Extraction]  # gemini, claude, gpt
    api_verdicts: Dict[str, Verdict]
    api_ensemble_verdict: Verdict
    
    # Comparison
    local_vs_api_agreement: float
    field_agreements: Dict[str, bool]
    local_unique_insights: List[str]  # Things local found that APIs missed (layers!)
    api_unique_insights: List[str]  # Things APIs found that local missed
    
    # API review of local log
    api_log_review: Dict[str, LogReview]  # Each API's review
    diagnosed_local_errors: List[DiagnosedError]
    
    # Ground truth
    final_label: Verdict
    label_source: str  # 'api_unanimous', 'api_majority', 'human_review'
    label_confidence: float
    
    # Training signals
    local_was_correct: bool
    error_categories: List[str]  # 'ocr_error', 'classification_error', etc.
    improvement_suggestions: List[str]


@dataclass
class DiagnosedError:
    """
    When API models identify what local got wrong.
    """
    stage: str  # 'extraction', 'layer_classification', 'reasoning'
    field: str
    local_value: Any
    correct_value: Any
    diagnosis: str
    pattern: str  # For clustering similar errors
```

---

## The Local Pipeline's Unique Value

Even with base (untrained) models, the local pipeline provides things APIs can't:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    WHAT LOCAL PIPELINE PROVIDES                              │
│                                                                              │
│   1. LAYER DECOMPOSITION                                                     │
│      ─────────────────────                                                   │
│      APIs see: one flat image                                               │
│      Local sees: 6 separate layers                                          │
│                                                                              │
│      Value: Can isolate number line, remove sticker occlusion,             │
│             analyze logo separately from text                               │
│                                                                              │
│   2. LAYER-LEVEL OCR                                                         │
│      ───────────────────                                                     │
│      APIs: OCR on noisy full image                                          │
│      Local: OCR on isolated text layer                                      │
│                                                                              │
│      Value: Much cleaner text extraction, especially for                    │
│             faded or partially obscured text                                │
│                                                                              │
│   3. VISUAL FINGERPRINTING                                                   │
│      ───────────────────────                                                 │
│      APIs: Can describe what they see                                       │
│      Local: Embeddings for each layer, similarity search                    │
│                                                                              │
│      Value: "This number line layer is 97% similar to                       │
│              verified Putnam 1st/1st reference"                             │
│                                                                              │
│   4. REFERENCE LIBRARY MATCHING                                              │
│      ────────────────────────────                                            │
│      APIs: Rely on training knowledge                                       │
│      Local: Compare to your verified reference images                       │
│                                                                              │
│      Value: Ground truth from YOUR collected data,                          │
│             not generic training data                                        │
│                                                                              │
│   5. STRUCTURED PROCESSING LOG                                               │
│      ────────────────────────────                                            │
│      APIs: Black box reasoning                                              │
│      Local: Every step logged, auditable                                    │
│                                                                              │
│      Value: APIs can review the work, diagnose specific failures            │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## API Models: Specific Roles

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         API MODEL SPECIALIZATIONS                            │
│                                                                              │
│   CLAUDE OPUS 4.5                                                            │
│   ───────────────                                                            │
│   Best at: Careful reasoning, catching edge cases, document understanding   │
│                                                                              │
│   Use for:                                                                   │
│   • Reviewing reasoning chains ("does this logic follow?")                  │
│   • Identifying contradictions in evidence                                  │
│   • Conservative second opinion on high-value items                         │
│   • Detailed error diagnosis with explanation                               │
│                                                                              │
│   ─────────────────────────────────────────────────────────────────────────  │
│                                                                              │
│   GEMINI 3 PRO                                                               │
│   ─────────────                                                              │
│   Best at: Multimodal understanding, web search, grounded answers           │
│                                                                              │
│   Use for:                                                                   │
│   • Web search for publisher rules, edition info                            │
│   • Looking up ISFDB, auction records                                       │
│   • Verifying claims against current online sources                         │
│   • Identifying books/works from limited information                        │
│                                                                              │
│   ─────────────────────────────────────────────────────────────────────────  │
│                                                                              │
│   GPT-5.2                                                                    │
│   ───────                                                                    │
│   Best at: Novel pattern recognition, abstract reasoning                    │
│                                                                              │
│   Use for:                                                                   │
│   • Diagnosing unusual failure modes                                        │
│   • Identifying patterns across multiple scans                              │
│   • Suggesting new rules based on observed patterns                         │
│   • Creative problem-solving for edge cases                                 │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Example: Layer Decomposition Failure

```python
# Scenario: Layer decomposition produced garbage

processing_log = ProcessingLog(
    scan_id="scan_12345",
    
    layer_decomposition=LayerDecompositionResult(
        success=False,
        error="Model produced 2 nearly-identical layers instead of separating content"
    ),
    
    layers=[
        LayerInfo(index=0, non_transparent_ratio=0.95),  # Almost full image
        LayerInfo(index=1, non_transparent_ratio=0.92),  # Almost full image
    ],
    
    layer_failures=["Failed to separate text from background"],
    
    # Local reasoning had to work with degraded input
    reasoning_trace=[
        ReasoningStep(
            step=1,
            observation="Layer decomposition failed, falling back to direct extraction",
            inference="Results may be less reliable",
            confidence_impact=-0.2
        ),
        # ...
    ],
    
    verdict=Verdict(edition="US First Edition, First Printing", confidence=0.72),
    needs_review=True,
    review_reasons=["layer_decomposition_failed"],
    suggested_review_focus=["diagnose layer failure", "verify verdict from original images"]
)

# API Review Request
review_request = {
    "images": [original_copyright_page, failed_layer_0, failed_layer_1],
    "processing_log": processing_log,
    "questions": [
        "Why did layer decomposition fail on this image?",
        "What is the correct verdict based on the original image?",
        "How should similar images be handled in the future?"
    ]
}

# GPT-5.2 Diagnosis (example response)
gpt_diagnosis = {
    "layer_failure_cause": "The copyright page has very low contrast between text and paper. The cream-colored paper with brown text doesn't provide enough separation for the diffusion model.",
    
    "correct_verdict": {
        "edition": "US First Edition, First Printing",
        "confidence": 0.88,
        "evidence": "Despite layer failure, the original image clearly shows number line starting with 1 and 'First Edition' statement. Print code G-P confirms July 1961."
    },
    
    "local_verdict_correct": True,
    
    "recommendation": "For low-contrast images like this, consider: (1) preprocessing with contrast enhancement before layer decomposition, (2) falling back to direct VLM extraction which worked well here, (3) flagging as 'layer-degraded' for training purposes",
    
    "pattern_tag": "low_contrast_vintage_paper"
}
```

---

## Training Data Enrichment

The API diagnoses become training signal:

```python
class TrainingDataEnricher:
    """
    Use API diagnoses to enrich training data with failure patterns.
    """
    
    def enrich_training_record(
        self, 
        log: ProcessingLog,
        api_reviews: Dict[str, ApiReview]
    ) -> EnrichedTrainingRecord:
        
        # Aggregate diagnoses
        failure_patterns = self.extract_failure_patterns(api_reviews)
        error_categories = self.categorize_errors(api_reviews)
        
        # Determine ground truth
        if self.all_apis_agree(api_reviews):
            ground_truth = api_reviews["gemini"].correct_verdict
            confidence = 0.95
        elif self.majority_agree(api_reviews):
            ground_truth = self.get_majority_verdict(api_reviews)
            confidence = 0.85
        else:
            ground_truth = None  # Needs human review
            confidence = 0.0
        
        return EnrichedTrainingRecord(
            scan_id=log.scan_id,
            images=log.images,
            
            # What local produced
            local_extraction=log.extraction,
            local_layers=log.layers,
            local_verdict=log.verdict,
            
            # Ground truth
            ground_truth=ground_truth,
            ground_truth_confidence=confidence,
            
            # Diagnostic metadata
            failure_patterns=failure_patterns,
            error_categories=error_categories,
            
            # For specialized training
            layer_decomposition_success=not log.layer_failures,
            layer_classifications_correct=self.verify_classifications(log, api_reviews),
            reasoning_chain_valid=self.verify_reasoning(log, api_reviews),
            
            # Difficulty indicators
            image_quality_issues=self.detect_quality_issues(api_reviews),
            edge_case_type=self.classify_edge_case(api_reviews)
        )
    
    def extract_failure_patterns(self, reviews: Dict[str, ApiReview]) -> List[str]:
        """
        Extract patterns like 'low_contrast_vintage_paper' from API diagnoses.
        Use for clustering similar failures.
        """
        patterns = set()
        for review in reviews.values():
            if review.pattern_tag:
                patterns.add(review.pattern_tag)
        return list(patterns)
```

---

## Metrics: What to Track

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         DEVELOPMENT PHASE METRICS                            │
│                                                                              │
│   LOCAL PIPELINE ACCURACY (vs API ground truth)                             │
│   ─────────────────────────────────────────────                              │
│                                                                              │
│   Overall verdict match:     ████████████████░░░░  78%                      │
│                                                                              │
│   By stage:                                                                  │
│     Extraction (fields)     ████████████████████  95%                       │
│     Layer decomposition     ██████████████░░░░░░  68% ← Focus here          │
│     Layer classification    ████████████████░░░░  82%                       │
│     Knowledge graph match   ███████████████████░  92%                       │
│     Final reasoning         ████████████████░░░░  80%                       │
│                                                                              │
│   ─────────────────────────────────────────────────────────────────────────  │
│                                                                              │
│   FAILURE PATTERN DISTRIBUTION                                               │
│   ────────────────────────────                                               │
│                                                                              │
│   low_contrast_paper        ████████████░░░░░░░░  35%                       │
│   partial_occlusion         ██████░░░░░░░░░░░░░░  18%                       │
│   unusual_layout            █████░░░░░░░░░░░░░░░  15%                       │
│   faded_text                ████░░░░░░░░░░░░░░░░  12%                       │
│   multiple_printings_page   ███░░░░░░░░░░░░░░░░░   8%                       │
│   other                     ████░░░░░░░░░░░░░░░░  12%                       │
│                                                                              │
│   ─────────────────────────────────────────────────────────────────────────  │
│                                                                              │
│   API REVIEW VALUE                                                           │
│   ────────────────                                                           │
│                                                                              │
│   Reviews that changed verdict:     23%                                      │
│   Reviews that added information:   45%                                      │
│   Reviews that confirmed local:     67%                                      │
│   Web searches that found new data: 31%                                      │
│                                                                              │
│   ─────────────────────────────────────────────────────────────────────────  │
│                                                                              │
│   TRAINING DATA ACCUMULATION                                                 │
│   ──────────────────────────                                                 │
│                                                                              │
│   Total scans:              5,247                                            │
│   With API review:          3,891                                            │
│   Labeled (ground truth):   3,456                                            │
│   Ready for training:       3,102  (high confidence)                        │
│   Needs human review:         354                                            │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Summary: The Roles

| Component | Role |
|-----------|------|
| **Local Pipeline** | Does the work. Extraction, layer decomposition, classification, matching, reasoning. Produces detailed log. |
| **Processing Log** | The interface. Complete trace of what local did, including failures and uncertainty. |
| **Review Router** | Traffic cop. Decides what needs API review based on confidence, value, failures. |
| **Claude Opus 4.5** | The careful reviewer. Checks reasoning, catches edge cases, provides conservative second opinion. |
| **Gemini 3 Pro** | The researcher. Web search for publisher rules, ISFDB lookups, external verification. |
| **GPT-5.2** | The diagnostician. Identifies failure patterns, suggests improvements, novel problem-solving. |
| **Training Store** | The memory. Accumulates labeled data with diagnostic metadata for fine-tuning. |

The local pipeline is the engine. The API models are the quality control team with access to external resources. Together, they build a dataset that makes the local pipeline better over time.
