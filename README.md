# PG Lead Generator Agent

An autonomous B2B lead-generation AI agent built with **LangGraph**, **Google Gemini (`gemini-2.0-flash`)**, and **SerpApi**. It discovers underperforming Paying Guest (PG) accommodations in a target locality on Google Maps, analyzes their lowest-rated customer reviews to pinpoint operational pain points, proposes tailored software/AI automation pitches, scores lead urgency, and exports qualified leads to Excel (`pg_leads.xlsx`).

![Python](https://img.shields.io/badge/Python-3.14%2B-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Agentic%20Workflow-1C3C3C)
![Gemini](https://img.shields.io/badge/Gemini-2.0%20Flash-4285F4?logo=google&logoColor=white)
![SerpApi](https://img.shields.io/badge/SerpApi-Google%20Maps-00A67E)

---

## Table of Contents

- [How It Works](#how-it-works)
- [Architecture](#architecture)
- [Lead Output Schema](#lead-output-schema)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Customizing the Search & Model](#customizing-the-search--model)
- [Current Scope & Notes](#current-scope--notes)

---

## How It Works

1. **Discovery (`create_lead` tool)** — Queries Google Maps via SerpApi (`engine="google_maps"`) for `"Paying guest accomodation:<location>"` and filters listings with an average rating at or below `max_rating` (default `4.3`), up to `max_places` (default `10`).
2. **Review Mining (`fetch_reviews`)** — For each matched listing, fetches up to `10` lowest-rated reviews (`engine="google_maps_reviews"`, `sort_by="ratingLow"`, `hl="en"`) to surface real tenant complaints.
3. **Agentic Research Loop (`research_agent`)** — Uses `gemini-2.0-flash` with bound tools in a LangGraph ReAct-style loop to gather underperforming PG listings and inspect their reviews.
4. **Structured Extraction & Export (`extract_and_export`)** — Converts tool findings into a validated `PgLeadBatch` Pydantic schema (explicitly avoiding fabricated contact emails or bed counts when absent) and writes results to `pg_leads.xlsx`.

---

## Architecture

The workflow is defined in [`main.py`](main.py) as a compiled LangGraph `StateGraph` backed by `AgentState`:

```mermaid
flowchart TD
    A([START]) --> B[research_agent]
    B -->|tools_condition: tools| C[tools: create_lead]
    C -->|SerpApi Google Maps + Reviews| B
    B -->|tools_condition: __end__| D[extract_and_export]
    D -->|Writes pg_leads.xlsx| E([END])
```

### Graph State (`AgentState`)

| Key | Type | Description |
| :--- | :--- | :--- |
| `target_location` | `str` | City or locality to search (e.g., `"Ghatkopar, Mumbai"`). |
| `messages` | `Annotated[list, add_messages]` | Conversation and tool-call message history across graph nodes. |
| `qualified_leads` | `Annotated[list[PgLead], operator.add]` | Accumulated structured leads extracted by `extract_leads`. |

---

## Lead Output Schema

Each row exported to `pg_leads.xlsx` follows the `PgLead` Pydantic model:

| Field | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `pg_name` | `str` | Required | Name of the PG accommodation. |
| `location` | `str` | Required | Address or locality of the PG. |
| `contact_num` | `str` | `None` | Contact phone number from Google Maps (if available). |
| `contact_mail` | `str` | `None` | Owner email address (only populated if found; never guessed). |
| `number_beds` | `int` | `None` | Operating bed count (only populated if found; never guessed). |
| `rating` | `float` | Required | Average Google Maps review rating. |
| `pain_points` | `str` | Required | Specific service or operational complaints extracted from reviews. |
| `automation_angle` | `str` | Required | Recommended software/AI automation solution tailored to the complaints. |
| `urgency_score` | `int` | Required | Priority score from `1` to `10` indicating need for automation. |

---

## Project Structure

```text
lead generator agent/
├── main.py                              # LangGraph agent, SerpApi scraper, Pydantic schemas, Excel export
├── pyproject.toml                       # Project metadata and uv build configuration
├── requirements.txt                     # Pip requirements list
├── uv.lock                              # Locked dependency graph
├── .python-version                      # Target Python version (3.14)
├── .gitignore                           # Git ignore rules
├── README.md                            # Project documentation
└── src/
    └── lead_generator_agent/
        ├── __init__.py                  # Package entrypoint stub
        └── .env                         # Local environment variables (keep private)
```

---

## Prerequisites

- **Python 3.14+** (as specified in [`.python-version`](.python-version) and [`pyproject.toml`](pyproject.toml))
- **[uv](https://docs.astral.sh/uv/)** (recommended) or `pip`
- **Google Gemini API Key** (`GOOGLE_API_KEY`) — for `ChatGoogleGenerativeAI` (`gemini-2.0-flash`)
- **SerpApi API Key** (`SERPAPI_API_KEY`) — for Google Maps search and review extraction

---

## Installation

### Option 1: Using `uv` (Recommended)

```bash
uv sync
```

Ensure the runtime packages imported by [`main.py`](main.py) (including Gemini integration and Excel export support) are also installed in your environment:

```bash
uv add langchain-google-genai pandas openpyxl
```

### Option 2: Using `pip`

```bash
python -m venv .venv
```

Activate the virtual environment:

- **Windows (PowerShell):**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ```
- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```

Install dependencies:

```bash
pip install -r requirements.txt
pip install langchain-google-genai pandas openpyxl
```

---

## Configuration

[`main.py`](main.py) reads `GOOGLE_API_KEY` and `SERPAPI_API_KEY` directly from `os.environ`.

Set them in your shell before running:

- **Windows (PowerShell):**
  ```powershell
  $env:GOOGLE_API_KEY = "your-google-api-key"
  $env:SERPAPI_API_KEY = "your-serpapi-api-key"
  ```
- **macOS / Linux:**
  ```bash
  export GOOGLE_API_KEY="your-google-api-key"
  export SERPAPI_API_KEY="your-serpapi-api-key"
  ```

> [!TIP]
> A `.env` file exists at `src/lead_generator_agent/.env`. If you want `main.py` to load it automatically on startup, add `from dotenv import load_dotenv; load_dotenv("src/lead_generator_agent/.env")` at the top of `main.py` and add `.env` to `.gitignore` so secrets are never committed.

---

## Usage

Run the agent from the project root:

```bash
uv run python main.py
```

Or with an activated virtual environment:

```bash
python main.py
```

By default, [`main.py`](main.py) targets `"Ghatkopar, Mumbai"`, prints the total lead count to stdout:

```text
Done! Found <N> leads.
```

and saves the structured leads table to `pg_leads.xlsx` in the current working directory (when one or more leads are extracted).

---

## Customizing the Search & Model

All configuration currently lives in [`main.py`](main.py):

- **Target Location** — Update the `target_location` passed to `graph.invoke(...)` near the bottom of `main.py`:
  ```python
  result = graph.invoke({"target_location": "Koramangala, Bangalore"})
  ```
- **Rating Threshold & Result Limits** — Adjust `max_rating` (default `4.3` / `4.30`) and `max_places` (default `10`) in `search()` / `create_lead()`, or `limit` (default `10` reviews per PG) in `fetch_reviews()`.
- **LLM Model** — Change `model="gemini-2.0-flash"` or `temperature=0` in the `ChatGoogleGenerativeAI(...)` initialization.

---

## Current Scope & Notes

- **Dependency sync:** `pyproject.toml` and `requirements.txt` do not yet list `langchain-google-genai`, `pandas`, or `openpyxl` (and `requirements.txt` contains `serapi` instead of `google-search-results`), so install those extra packages manually as shown in [Installation](#installation).
- **Package entrypoint:** `src/lead_generator_agent/__init__.py` currently holds the default starter stub; the active agent pipeline lives in root [`main.py`](main.py).
- **Execution guard:** `graph.invoke(...)` runs at module import time in [`main.py`](main.py). Wrap it in `if __name__ == "__main__":` if you plan to import `graph` from another module.
