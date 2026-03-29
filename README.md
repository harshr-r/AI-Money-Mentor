# AI Money Mentor

![Python Version](https://img.shields.io/badge/Python-3.13-blue?style=for-the-badge&logo=python)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-0052CC?style=for-the-badge)
![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)

## Overview

**AI Money Mentor** is an intelligent, multi-agent financial planning system tailored for the Indian personal finance ecosystem. The platform leverages a Directed Acyclic Graph (DAG) architecture to orchestrate domain-specific AI agents. It combines the natural language understanding of Large Language Models (LLMs) with the precision of deterministic Python modules to provide accurate, compliance-aware financial guidance.

## Problem Statement

Standard LLM-based chatbots struggle with financial planning due to their propensity to hallucinate mathematical calculations and misunderstand complex, region-specific tax regulations. Furthermore, generic AI models lack the necessary compliance guardrails, stateful memory, and deterministic reasoning required for safe and actionable financial advisory.

## Solution

This project utilizes a multi-agent orchestration framework (LangGraph) to decouple language processing from mathematical computation. LLMs are used exclusively for intent classification, unstructured data extraction, and response synthesis. All financial arithmetic—such as tax slab calculations, compound interest, and portfolio overlap—is executed by deterministic, hardcoded Python tools. This guarantees 100% mathematical accuracy while maintaining conversational flexibility.

## Features

- **FIRE Planning:** Computes Financial Independence, Retire Early (FIRE) corpus requirements, monthly SIP targets, and asset glide paths.
- **Tax Optimization (India):** Compares Old vs. New Income Tax regimes side-by-side using actual slab mathematics, Section 80C/80D/80CCD deductions, and HRA exemptions.
- **Portfolio Analysis (MF X-Ray):** Evaluates mutual fund portfolios for sector overlap, asset allocation splits, and weighted expense ratios.
- **Financial Health Scoring:** Assesses user financial wellness across six dimensions (Emergency Fund, Insurance, Debt-to-Income, Diversification, Tax Efficiency, and Retirement Readiness).
- **Stateful Memory:** Maintains conversational context and progressively builds a validated user financial profile via SQLite and Pydantic.
- **Compliance Guardrails:** Enforces mandatory SEBI disclaimers, blocks Personally Identifiable Information (PII) sharing, and prevents specific security recommendations.

## Tech Stack

- **Frontend:** Streamlit
- **Orchestration:** LangGraph, LangChain Core
- **LLM Provider:** OpenRouter API
- **Data Validation:** Pydantic
- **State Persistence:** SQLite

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/ai-money-mentor.git
cd ai-money-mentor
```

### 2. Configure API Key

The repository requires an OpenRouter API key to function.

1. Navigate to the `.streamlit` directory (create it if it doesn't exist).
2. Open or create the `secrets.toml` file.
3. Insert your API key as follows:

```toml
# .streamlit/secrets.toml
OPENROUTER_API_KEY = "sk-or-v1-your-api-key-here"
```

### 3. Install Dependencies

Ensure you are in the root directory of the project, then install the required Python packages:

```bash
pip install -r requirements.txt
```

### 4. Run the Application

Start the Streamlit server using Python 3.13:

```bash
py -3.13 -m streamlit run app.py
```

The application will automatically launch in your default web browser at `http://localhost:8501`.

## Usage

The application interface consists of a primary chat window alongside domain-specific visual dashboards (FIRE Plan, Health Score, Tax Wizard, Life Events, MF X-Ray).

Users interact with the system via natural language. For example:

> *"I am 30 years old, earn 18 lakh annually, invest 1.5 lakh in ELSS, and pay 20,000 monthly rent. Calculate my tax."*

The orchestrator classifies the intent, extracts the variables into a Pydantic schema, routes the data to the deterministic tax calculator, and updates both the chat response and the specific visual tab simultaneously.

## System Architecture

```mermaid
graph TD
    User[Streamlit UI] --> Orchestrator[Supervisor Agent]
    Orchestrator --> Extractor[Data Extractor]

    Extractor --> Quant[Deterministic Math Tools]

    Quant -->|FIRE Plan| Compliance[Compliance Node]
    Quant -->|Tax Calc| Compliance
    Quant -->|Health Score| Compliance

    Orchestrator -->|General Chat| General[Chat Agent] --> Compliance
    Orchestrator -->|Life Event| Life[Life Event Agent] --> Compliance
    Orchestrator -->|MF X-Ray| MF[MF X-Ray Agent] --> Compliance

    Compliance --> Output[State Update & UI Render]
```

## Project Structure

```
ai-money-mentor/
├── .streamlit/
│   └── secrets.toml         # API key configuration (git-ignored)
├── agents/                  # Domain-specific AI specialists
│   ├── compliance.py        # Enforces SEBI disclaimers & formatting
│   ├── extractor.py         # Parses unstructured text into JSON/Pydantic
│   ├── supervisor.py        # Intent classification router
│   └── ...                  # Task-specific agents (tax, health, mf_xray)
├── core/                    # Application state and orchestration
│   ├── orchestrator.py      # LangGraph state graph compiler
│   ├── state.py             # Pydantic schemas and TypedDict states
│   └── memory.py            # SQLite session checkpointer
├── tools/                   # Deterministic python calculators
│   ├── fire_math.py
│   ├── health_math.py
│   └── tax_math.py
├── images/                  # Architecture and documentation assets
├── app.py                   # Streamlit Frontend application
└── requirements.txt         # Dependency declarations
```

## Future Improvements

- **Document OCR Integration:** Support for automated parsing of Form 16 (for taxes) and CAMS Consolidated Account Statements (for mutual fund portfolios).
- **Live Market Data:** Replace static Mutual Fund classification mappings with real-time API integrations (e.g., AMFI/SEBI) for live Expense Ratios and NAVs.
- **Advanced Tax Scenarios:** Expand tax logic to support Hindu Undivided Family (HUF) optimizations and capital gains calculations.
- **Session Export:** Enable users to export their compiled financial profiles and calculation outputs as formatted PDF reports.
