# Pipeline Architecture Overview & Rationale

## Core Concept

The Advanced RAG System provides natural language querying over business data without requiring users to write SQL.

Because natural language queries vary between precise analytical calculations (*"highest sales in the northern region"*) and qualitative conceptual searches (*"ergonomic products for working from home"*), classic single-vector RAG is insufficient.

## Dual-Path Architecture

```
                       ┌──────────────────────┐
                       │  User Query (Text/   │
                       │   Microphone Audio)  │
                       └──────────┬───────────┘
                                  │
                                  ▼
                       ┌──────────────────────┐
                       │    Intent Router     │
                       │   (Groq LLM Model)   │
                       └─────┬──────────┬─────┘
                             │          │
             Structured Path │          │ Semantic Path
                             ▼          ▼
             ┌─────────────────┐      ┌─────────────────┐
             │ LlamaIndex      │      │ Chroma Vector   │
             │ NLSQL Engine    │      │ Store Search    │
             └────────┬────────┘      └────────┬────────┘
                      │                        │
                      ▼                        ▼
             ┌─────────────────┐      ┌─────────────────┐
             │ SQL Server 2022 │      │ Description     │
             │ Read-Only Login │      │ Vector Embeds   │
             └────────┬────────┘      └────────┬────────┘
                      │                        │
                      └──────────┬─────────────┘
                                 │
                                 ▼
                      ┌────────────────────┐
                      │ Response Synthesis │
                      │  (Groq LLM Model)  │
                      └────────────────────┘
```

## Security & Defense in Depth

To prevent SQL injection or data mutation through natural language:
1. **Code Level:** `services/sql_guard.py` enforces that every generated query starts with `SELECT` or `WITH`, and contains zero destructive DML/DDL keywords or comments.
2. **Database Level:** NL2SQL queries execute exclusively under the `rag_readonly` SQL Server login, which has strictly `db_datareader` permissions.
