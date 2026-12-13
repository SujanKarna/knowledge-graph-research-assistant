# OpenAlex Knowledge Graph Research Assistant

A small research-oriented project that collects academic publication metadata from OpenAlex, prepares the data, and stores selected research information in a Neo4j knowledge graph.

The project explores how a knowledge graph can support the discovery and exploration of research papers, authors, topics, and citation relationships. The longer-term goal is to build an interactive research assistant that allows users to ask questions about the collected research data.

## Project Status

**Current stage: Initial knowledge graph construction completed.**

The project currently includes:

- OpenAlex publication data collection.
- Data validation and preliminary relevance assessment.
- Data preprocessing and conversion into structured Parquet files.
- Local Neo4j database setup.
- Graph schema constraints.
- Import of processed data into Neo4j.

The LangGraph-based assistant and user interface are planned extensions. They have not yet been implemented.

## 1. Project Overview

Research publications contain useful connections between papers, authors, research topics, and citations. Exploring these connections through individual publications can be difficult.

This project uses a knowledge graph to represent these relationships in a structured format.

The current data comes from [OpenAlex](https://openalex.org/), an open catalog of scholarly publications and research entities.

The initial dataset focuses on research related to:

- Knowledge Graph fundamentals
- Knowledge Graph reasoning
- Knowledge Graph embeddings
- Knowledge Graphs and Large Language Models
- GraphRAG
- Knowledge Graphs and AI agents
- Knowledge Graph applications

## 2. Current Data Pipeline

The project follows a multi-stage data pipeline:

```text
OpenAlex API
     |
     v
Data Collection
     |
     v
Raw Publication Data
     |
     v
Data Validation
     |
     v
Relevance Assessment
     |
     v
Data Preprocessing
     |
     v
Processed Parquet Files
     |
     v
Neo4j Knowledge Graph
```

### Data collection

Publication metadata is collected from OpenAlex using configurable search queries.

The current collection configuration uses:

- Publication years: 2018–2026
- Language: English
- Open Access publications only
- Work types: articles, conference papers, preprints, and reviews
- Seven research-related search queries
- A maximum of 100 results per query

Search results are deduplicated using OpenAlex publication identifiers.

Note: The 2026 publication period is incomplete because the collection was performed during December 2026.

### Data validation

The validation stage checks the collected records for:

- Required metadata fields
- Valid OpenAlex identifiers
- Publication titles and years
- Publication types
- Abstract availability
- Author and topic information
- DOI availability
- Duplicate records and malformed data

Missing optional metadata is reported rather than automatically treating every incomplete record as invalid.

### Relevance assessment

A configurable, keyword-based assessment identifies publications related to the project's research scope.

The current assessment assigns preliminary decisions:

- `relevant`
- `needs_review`
- `not_relevant`

It also assigns research labels, such as `GraphRAG`, `KG Reasoning`, and `KG + LLM`.

This is a rule-based keyword assessment, not a trained machine-learning classifier or a scientific evaluation of publication relevance.

### Data preprocessing

The preprocessing stage converts the assessed OpenAlex records into structured datasets.

It currently handles:

- Reconstruction of abstracts from OpenAlex inverted-index data.
- Extraction of paper metadata.
- Extraction and deduplication of authors.
- Extraction of research topics and topic hierarchy.
- Creation of authorship relationships.
- Creation of paper-topic relationships.
- Extraction of citation relationships between selected papers.

The processed datasets are stored in Parquet format.

## 3. Current Dataset

The latest successful collection and processing run produced the following results:

| Dataset | Records |
|---|---:|
| Publications selected as relevant | 631 |
| Unique authors | 2,444 |
| Unique topics | 167 |
| Authorship relationships | 2,847 |
| Paper-topic relationships | 1,893 |
| Citation relationships | 2,350 |

The original collection contained 662 unique publications. Of these, 631 were selected by the preliminary relevance assessment for the initial graph.

The remaining records are retained in the intermediate assessment data rather than being included in the initial graph.

Some selected publications do not have abstracts. These records are still included because other publication metadata may be useful.

## 4. Knowledge Graph Structure

The current Neo4j graph uses four node types:

| Node | Description |
|---|---|
| `Paper` | Research publication and its metadata |
| `Author` | Author information |
| `Topic` | Research topic and its hierarchy |
| `ResearchLabel` | Project-defined research categories |

The graph currently contains four relationship types:

| Relationship | Description |
|---|---|
| `WRITTEN_BY` | Connects a paper to its authors |
| `HAS_TOPIC` | Connects a paper to its research topics |
| `HAS_LABEL` | Connects a paper to its assigned research labels |
| `CITES` | Connects a paper to another selected paper it references |

Conceptually:

```text
                  ┌──────────────┐
                  │    Author    │
                  └──────▲───────┘
                         │
                      WRITTEN_BY
                         │
┌──────────────┐    ┌────┴─────┐    ┌──────────────┐
│ ResearchLabel│◄───│   Paper  │───►│    Topic     │
└──────────────┘ HAS_LABEL     HAS_TOPIC └──────────────┘
                         │
                       CITES
                         │
                         ▼
                    ┌────────┐
                    │ Paper  │
                    └────────┘
```

Unique constraints have been created for the OpenAlex identifiers of papers, authors, and topics, and for research label names.

## 5. Current Graph Statistics

The initial graph import completed successfully.

| Graph element | Count |
|---|---:|
| Paper nodes | 631 |
| Author nodes | 2,444 |
| Topic nodes | 167 |
| ResearchLabel nodes | 7 |
| **Total nodes** | **3,249** |
| WRITTEN_BY relationships | 2,847 |
| HAS_TOPIC relationships | 1,893 |
| HAS_LABEL relationships | 1,131 |
| CITES relationships | 2,350 |
| **Total relationships** | **8,221** |

These counts describe the current local graph import.

## 6. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Data collection and processing |
| OpenAlex API | Scholarly publication metadata |
| Pandas | Tabular data processing |
| PyArrow / Parquet | Processed dataset storage |
| Neo4j | Knowledge graph database |
| Cypher | Graph querying |
| python-dotenv | Environment configuration |
| PyYAML | Configuration management |

Potential technologies for future development:

| Technology | Planned purpose |
|---|---|
| LangGraph | Orchestrating an LLM-based research assistant |
| LLM API or Ollama | Natural-language understanding and answer generation |
| Streamlit | Interactive user interface |

These are planned components, not yet part of the completed implementation.

## 7. Project Structure

The current project is organized into configuration, scripts, graph, preprocessing, data, and test modules.

```text
knowledge-graph-research-assistant/
│
├── config/
│   ├── paths.yaml
│   ├── paths.py
│   ├── search_config.json
│   ├── validation_config.json
│   └── relevance_config.json
│
├── data/
│   ├── raw/
│   ├── interim/
│   └── processed/
│
├── scripts/
│   ├── download_openalex.py
│   ├── validate_openalex.py
│   └── assess_relevance.py
│
├── graph/
│   ├── connection.py
│   ├── schema.py
│   └── importer.py
│
├── src/
│   └── kg_agent/
│       └── preprocessing/
│           └── openalex_processor.py
│
├── tests/
│   ├── test_neo4j_connection.py
│   ├── test_graph_connection.py
│   ├── validate_processed_data.py
│   └── inspect_processed_schema.py
│
├── main.py
├── requirements.txt
├── environment.yml
├── .env.example
└── README.md
```

This is a simplified overview; additional files and modules may exist in the repository.

## 8. Running the Project Locally

### Prerequisites

- Python
- Conda or another Python environment manager
- Neo4j Desktop
- An OpenAlex API key for running the collection stage

### Environment setup

Clone the repository:

```bash
git clone <repository-url>
cd knowledge-graph-research-assistant
```

Create and activate the project environment using the provided environment file:

```bash
conda env create -f environment.yml
conda activate kg-agent
```

Alternatively, install the Python dependencies:

```bash
pip install -r requirements.txt
```

### Environment variables

Create a `.env` file in the project root using `.env.example` as a reference.

Configure the OpenAlex and Neo4j credentials:

```env
OPENALEX_API_KEY=your_openalex_api_key
OPENALEX_MAILTO=your_email@example.com

NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_neo4j_password
NEO4J_DATABASE=neo4j
```

Keep `.env` out of version control. Never commit API keys or database passwords.

### Start Neo4j

1. Open Neo4j Desktop.
2. Start your local DBMS.
3. Confirm that the configured database is online.
4. Check that the URI and credentials match your `.env` configuration.

### Run the data pipeline

From the project root:

```bash
python main.py
```

The pipeline checks whether the expected outputs exist and runs the required stages when necessary.

To force a complete pipeline run:

```bash
python main.py --force
```

A forced run also recollects data from OpenAlex. Use it when you intentionally want to refresh the collection or rerun the complete pipeline.

### Run preprocessing

```bash
python -m src.kg_agent.preprocessing.openalex_processor
```

### Validate processed data

```bash
python -m tests.validate_processed_data
```

### Create graph constraints

```bash
python -m graph.schema
```

### Import data into Neo4j

```bash
python -m graph.importer
```

The importer uses the processed Parquet datasets to create graph nodes and relationships.

## 9. Current Limitations

The current implementation is an initial research-data knowledge graph, with some important limitations:

- Publication selection is based on configurable keyword rules.
- The collected metadata is not equivalent to full-text access to every publication.
- Abstracts are unavailable for some records.
- Citation relationships are restricted to publications included in the selected graph dataset.
- The initial graph covers a limited research scope and is not intended to represent all Knowledge Graph literature.
- The graph has been imported into a local Neo4j instance; cloud deployment has not yet been configured.
- Natural-language interaction and automated research assistance are not implemented yet.

## 10. Planned Next Steps

The next development stages are intended to extend the existing graph into an interactive research assistant.

1. **Graph exploration and verification:** Check graph counts, inspect relationships, and test representative Cypher queries.
2. **Graph query tools:** Implement reusable functions for searching papers, retrieving paper details, and exploring relationships.
3. **LangGraph integration:** Connect the query functions to an LLM-based agent that can select and combine tools to answer user questions.
4. **Interactive frontend:** Develop a Streamlit interface for asking research questions and exploring graph results.
5. **Deployment exploration:** Investigate suitable hosting and database options for making the demonstration accessible to others.

## Project Goal

The goal is to explore how structured scholarly metadata and knowledge graph relationships can support research discovery through natural-language interaction.

The current implementation establishes the data pipeline and initial Neo4j knowledge graph. Further development will focus on connecting this graph to an LLM-based assistant and an interactive interface.