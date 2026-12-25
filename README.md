# Bundesliga Match Intelligence

## Labmentix Internship Project

An end-to-end football analytics project focused on German Bundesliga 1 (BL1) and Bundesliga 2 (BL2), covering 16 seasons from 2010/11 to 2025/26.

## Project Overview

This project uses football match and goal data from OpenLigaDB to analyse team performance, match outcomes, goals, Elo ratings, and league standings.

## Technologies Used

- Python
- PostgreSQL
- SQL
- Pandas
- SQLAlchemy
- Streamlit
- Pytest

## Dataset Summary

| Metric | Count |
|---|---:|
| Leagues | 2 |
| Teams | 55 |
| Venues | 244 |
| Matches | 9,792 |
| Goal records | 27,983 |
| Elo history records | 19,584 |

## Main Components

- Data extraction from OpenLigaDB
- PostgreSQL database and relational tables
- ETL pipeline
- Data quality validation
- Elo rating calculations
- Match prediction and season simulation
- SQL-based football analysis
- Streamlit dashboard
- Automated tests

## Project Structure

- `app/` – Streamlit dashboard
- `data/` – Raw and processed data
- `docs/` – Project documentation
- `logs/` – Pipeline logs
- `sql/` – SQL queries and schema
- `src/` – Python source code
- `tests/` – Automated tests

## Validation

- 12 automated tests passed.
- 12 data quality checks passed.
- Full pipeline execution recorded as successful.

## Setup

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure your local database credentials using `.env`. Refer to `.env.example` for the required variables. Never upload your actual `.env` file.

Run the dashboard:

```bash
python -m streamlit run app/app.py
```

## Internship

**Organization:** Labmentix  
**Project:** Bundesliga Match Intelligence

**Author:** Vaibhav BL
