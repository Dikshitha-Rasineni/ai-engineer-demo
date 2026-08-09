# AI Engineer Demo

An end-to-end AI engineering pipeline for collecting, normalizing, resolving, processing, and summarizing AI ecosystem data using Python and a local LLM.

## Overview

This project collects AI-related information from multiple public sources and converts it into a consistent, structured dataset.

The pipeline supports five major record types:

- Research Papers
- AI News
- AI Jobs
- AI Startups
- AI Products

The processed records can then be passed through an LLM pipeline using **Ollama and Qwen 2.5 7B** for structured text processing and summarization.

---

## Architecture

```text
                    DATA SOURCES
                         |
        +----------------+----------------+
        |        |       |       |        |
     Research   News    Jobs  Startups  Products
        |        |       |       |        |
        +--------+-------+-------+--------+
                         |
                         v
                    DATA CRAWLERS
                         |
                         v
                 NORMALIZED SCHEMAS
                         |
                         v
                  ENTITY RESOLUTION
                         |
                         v
                    TEXT CHUNKING
                         |
                         v
                  LLM ORCHESTRATOR
                         |
                         v
                  OLLAMA / QWEN 2.5
                         |
                         v
                  PROCESSED RESULTS
                         |
                         v
                       JSON
```

## Main Components

### 1. Data Crawlers

The project contains separate crawlers for different data categories.

```
src/crawlers/
├── github.py
├── jobs.py
├── news.py
├── products.py
├── research.py
└── startups.py
```

#### Research Papers

Collects research paper information including:

- Paper title
- Authors
- Paper URL
- GitHub URL when available
- GitHub stars when available
- Publication date

Output: `data/processed/research_papers.json`

#### News

Collects recent AI-related news from multiple sources.

The news crawler:

- Fetches RSS feeds
- Filters recent articles
- Detects AI-related content
- Deduplicates articles
- Resolves publisher URLs
- Extracts full article text when possible

Output: `data/processed/news.json`

#### Jobs

Collects AI-related job postings from multiple job sources.

The crawler performs:

- Source collection
- AI-job filtering
- Deduplication
- Company normalization
- Remote-status normalization
- Role-family classification

Supported role families include:

- AI/ML
- Data Science
- NLP
- Computer Vision
- Robotics
- Research
- Other

Output: `data/processed/jobs.json`

#### Startups

Collects startup information from Y Combinator.

The pipeline performs:

- Startup extraction
- Employee-count normalization
- Deduplication
- Schema validation

The current processed dataset contains over 6,000 unique startup records.

Output: `data/processed/startups.json`

#### Products

Collects AI product information from multiple sources.

The pipeline performs:

- Product discovery
- Normalization
- Deduplication
- Pricing-model classification
- Startup association

Supported pricing models include:

- FREE
- FREEMIUM
- PAID
- ENTERPRISE

Output: `data/processed/products.json`

### Data Schemas

The project uses Pydantic models to keep records consistent across different crawlers.

Schema definitions are located at: `src/schemas/models.py`

Supported entity types include:

- RESEARCH_PAPER
- NEWS
- JOB
- STARTUP
- PRODUCT

Each record follows a structured format containing normalized content and metadata.

### Entity Resolution

Entity resolution is implemented in: `src/entity/resolver.py`

The resolver adds normalized entity metadata such as:

- `entityType`
- `entityName`
- `entityKey`

This provides a consistent way to identify records across the pipeline.

### Text Chunking

Text chunking is implemented in: `src/llm/chunker.py`

The `TextChunker` provides deterministic overlapping chunks.

Default configuration:

- Chunk size: 1000 characters
- Overlap: 100 characters

Chunking allows larger pieces of text to be processed safely by an LLM while preserving contextual overlap between consecutive chunks.

### LLM Processing

The LLM layer is located in:

```
src/llm/
├── chunker.py
├── orchestrator.py
└── providers.py
```

#### LLM Orchestrator

The orchestrator separates prompt construction and processing from the underlying LLM provider.

This allows the pipeline to work with different providers without changing the main pipeline logic.

#### Ollama

The project was tested with:

- Ollama
- qwen2.5:7b

The model runs locally through Ollama. This avoids requiring a cloud API for the LLM processing stage.

### Pipeline Runner

The complete pipeline is coordinated by: `src/pipeline/runner.py`

The processing flow is:

```
Input JSON
    ↓
Entity Resolution
    ↓
Text Chunking
    ↓
LLM Orchestration
    ↓
LLM Response
    ↓
Output JSON
```

## Testing

The project includes automated tests using pytest.

Test modules cover:

- Text chunking
- GitHub processing
- Job processing
- LLM orchestration
- LLM providers
- Entity resolution
- Retry utilities
- Pipeline runner
- Data schemas

The current test suite passes completely:

```
82 passed
```

Run the tests with:

```bash
pytest
```

## Project Structure

```
ai-engineer-demo/
│
├── data/
│   └── processed/
│       ├── research_papers.json
│       ├── news.json
│       ├── jobs.json
│       ├── startups.json
│       ├── products.json
│       └── llm_results.json
│
├── docs/
│
├── src/
│   ├── crawlers/
│   │   ├── github.py
│   │   ├── jobs.py
│   │   ├── news.py
│   │   ├── products.py
│   │   ├── research.py
│   │   └── startups.py
│   │
│   ├── entity/
│   │   └── resolver.py
│   │
│   ├── llm/
│   │   ├── chunker.py
│   │   ├── orchestrator.py
│   │   └── providers.py
│   │
│   ├── pipeline/
│   │   └── runner.py
│   │
│   ├── schemas/
│   │   └── models.py
│   │
│   └── utils/
│       ├── dates.py
│       ├── logging.py
│       ├── retry.py
│       ├── storage.py
│       └── urls.py
│
├── tests/
│   ├── test_chunker.py
│   ├── test_github.py
│   ├── test_jobs.py
│   ├── test_orchestrator.py
│   ├── test_providers.py
│   ├── test_resolver.py
│   ├── test_retry.py
│   ├── test_runner.py
│   └── test_schemas.py
│
├── .gitignore
├── pytest.ini
├── requirements.txt
└── README.md
```

## Installation

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd ai-engineer-demo
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
```

### 3. Activate the environment

macOS / Linux:

```bash
source .venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

## Ollama Setup

Install Ollama and pull the model:

```bash
ollama pull qwen2.5:7b
```

Verify that the model is available:

```bash
ollama list
```

Expected model: `qwen2.5:7b`

## Running the Crawlers

Individual crawlers can be executed as Python modules.

**Startups**
```bash
python -m src.crawlers.startups
```

**Products**
```bash
python -m src.crawlers.products
```

**News**
```bash
python -m src.crawlers.news
```

**Jobs**
```bash
python -m src.crawlers.jobs
```

## Running the Tests

```bash
pytest
```

Expected result:

```
82 passed
```

## Running the LLM Pipeline

The pipeline can process a representative set of records through the local Qwen model.

Example:

```bash
PYTHONPATH=. python /tmp/run_pipeline.py
```

The pipeline loads records from the processed datasets and sends them through:

```
Entity Resolution
        ↓
Chunking
        ↓
LLM Orchestrator
        ↓
Ollama
        ↓
Qwen 2.5 7B
        ↓
JSON Results
```

Results are stored in: `data/processed/llm_results.json`

## Example LLM Output

Example record types processed by the pipeline:

- RESEARCH_PAPER
- NEWS
- JOB
- STARTUP
- PRODUCT

Example output:

```
TYPE: NEWS

INPUT:
Anthropic is turning Claude Code's auto mode on by default

AI RESPONSE:
The article from TechCrunch reports that Anthropic is
enabling auto mode by default for Claude Code...
```

## Reliability and Validation

The project includes validation and defensive handling for:

- Invalid input files
- Missing fields
- Invalid dates
- Empty text
- Duplicate records
- Invalid schemas
- LLM provider errors
- Retryable failures
- Multiple data-source formats

The test suite provides regression coverage across the main components.

## Technologies

- Python
- asyncio
- aiohttp
- Pydantic
- pytest
- feedparser
- Ollama
- Qwen 2.5 7B
- JSON
- RSS
- GitHub APIs / public data sources

## Current Validation

The project has been validated end-to-end with:

- 5 record types
- Multiple external data sources
- Entity resolution
- Text chunking
- Local LLM processing
- JSON output generation
- 82 automated tests passing

## Future Improvements

Possible future improvements include:

- Parallel LLM processing with controlled concurrency
- More comprehensive source coverage
- Persistent pipeline checkpoints
- Better semantic deduplication
- Database storage
- REST API exposure
- Dashboard for processed AI ecosystem data
- Automated scheduled crawling
- More advanced LLM evaluation
- Production deployment

## Author

**Dikshitha Rasineni**

B.Tech — Computer Science and Engineering
Specialization in Artificial Intelligence & Machine Learning