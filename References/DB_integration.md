# Database Integration & Migration Guide

A comprehensive, step-by-step manual for migrating or connecting the **Advanced RAG System (SQL-based)** to a new relational database (e.g., PostgreSQL, MySQL, Snowflake, Oracle, or a different SQL Server database) and updating vector store embeddings.

---

## 1. Architectural Overview of Database Touchpoints

When connecting a new database, the following 5 subsystems in the codebase interact with it:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                New Target Database                                     │
│                (PostgreSQL / MySQL / SQL Server 2022 / Snowflake / etc.)               │
└──────────────┬─────────────────────────┬───────────────────────────────┬───────────────┘
               │                         │                               │
    [1. Connection & Config]   [2. NL2SQL Schema Reflection]    [3. ChromaDB Vector Store]
       - config.py                - services/nl2sql_service.py     - data/index_chroma.py
       - .env                     - Prompt Dialect Rules           - Text / Catalog extraction
               │                         │                               │
    [4. Defense-in-Depth Guard]          └───────────────┬───────────────┘
       - services/sql_guard.py                           │
       - Read-only user role                   [5. Frontend Presets]
                                                  - frontend/src/components/QueryInput.jsx
                                                  - frontend/src/components/Sidebar.jsx
```

---

## 2. Step-by-Step Migration Walkthrough

---

### Step 1: Database Drivers & Connection Configuration

#### 1.1. Install Required Python Driver (if switching dialect)
Depending on your target database engine, ensure the appropriate Python DBAPI / SQLAlchemy driver is installed in your virtual environment:

| Target Database | Python Driver Package | SQLAlchemy Connection Format |
|---|---|---|
| **SQL Server (Current)** | `pyodbc` | `mssql+pyodbc://user:pass@host/dbname?driver=ODBC+Driver+18+for+SQL+Server` |
| **PostgreSQL** | `psycopg2-binary` or `asyncpg` | `postgresql+psycopg2://user:pass@host:5432/dbname` |
| **MySQL / MariaDB** | `pymysql` or `cryptography` | `mysql+pymysql://user:pass@host:3306/dbname` |
| **Oracle** | `oracledb` | `oracle+oracledb://user:pass@host:1521/?service_name=dbname` |
| **Snowflake** | `snowflake-sqlalchemy` | `snowflake://user:pass@account/dbname/schema?warehouse=wh` |

*Example command for PostgreSQL:*
```bash
pip install psycopg2-binary
```

---

#### 1.2. Update Environment Variables (`.env`)
Modify your `.env` file with the connection parameters for the new database:

```ini
# Database Connection Settings
SQL_SERVER_HOST=localhost
SQL_SERVER_DB=YourNewDatabaseName
SQL_SERVER_USER=sa
SQL_SERVER_PASSWORD=YourStrongPassword123!
USE_WINDOWS_AUTH=False
SQL_SERVER_DRIVER=ODBC Driver 18 for SQL Server

# Read-Only Safety Credentials
SQL_SERVER_READONLY_USER=rag_readonly
SQL_SERVER_READONLY_PASSWORD=ReadOnlyPassword123!
```

---

#### 1.3. Update Connection URL Builder in `config.py`
Open [**`config.py`**](file:///d:/Workspace/AdvRAG/config.py) and adjust `database_url` and `readonly_database_url` if changing database dialect:

```python
# In config.py
@property
def readonly_database_url(self) -> str:
    # Example for PostgreSQL:
    # return f"postgresql+psycopg2://{self.SQL_SERVER_READONLY_USER}:{self.SQL_SERVER_READONLY_PASSWORD}@{self.SQL_SERVER_HOST}:5432/{self.SQL_SERVER_DB}"

    # Example for SQL Server (Default):
    return (
        f"mssql+pyodbc://{self.SQL_SERVER_READONLY_USER}:{self.SQL_SERVER_READONLY_PASSWORD}@"
        f"{self.SQL_SERVER_HOST}/{self.SQL_SERVER_DB}?driver={self.SQL_SERVER_DRIVER}&TrustServerCertificate=yes"
    )
```

---

### Step 2: Database Security & Read-Only User Setup

Always create a dedicated database user restricted strictly to `SELECT` permissions to ensure defense-in-depth safety.

#### For SQL Server:
```sql
USE [YourNewDatabaseName];
CREATE LOGIN [rag_readonly] WITH PASSWORD = 'ReadOnlyPassword123!', CHECK_POLICY = OFF;
CREATE USER [rag_readonly] FOR LOGIN [rag_readonly];
ALTER ROLE [db_datareader] ADD MEMBER [rag_readonly];
DENY INSERT, UPDATE, DELETE, EXECUTE TO [rag_readonly];
```

#### For PostgreSQL:
```sql
CREATE USER rag_readonly WITH PASSWORD 'ReadOnlyPassword123!';
GRANT CONNECT ON DATABASE your_new_database TO rag_readonly;
GRANT USAGE ON SCHEMA public TO rag_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO rag_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO rag_readonly;
```

---

### Step 3: Configure Universal NL2SQL Schema Reflection

The NL2SQL engine ([**`services/nl2sql_service.py`**](file:///d:/Workspace/AdvRAG/services/nl2sql_service.py)) dynamically inspects tables, columns, data types, primary keys, and foreign keys at runtime.

#### 3.1. Update Allowed Schemas & Table Filter
Open [**`services/nl2sql_service.py`**](file:///d:/Workspace/AdvRAG/services/nl2sql_service.py) (Lines 18–20 and 62–74):

```python
# 1. Schemas to introspect (e.g. for PostgreSQL: ("public",) or ("sales", "analytics"))
ALLOWED_SCHEMAS = ("Sales", "Purchasing", "Production")  # <-- Change to your target schemas

# 2. Skip internal/temporary/audit tables
SKIP_TABLES = {
    "AuditLogs", "TempTable", "MigrationHistory", "__EFMigrationsHistory"
}

# 3. High-Value Views for human-friendly names (optional)
ALLOWED_VIEWS = [
    ("public", "v_active_customers"), 
    ("public", "v_monthly_sales_summary")
]
```

#### 3.2. Adapt the NL2SQL Prompt Dialect Rules
In [**`services/nl2sql_service.py`**](file:///d:/Workspace/AdvRAG/services/nl2sql_service.py), update the `UNIVERSAL_NL2SQL_PROMPT` rules to match the SQL dialect of your target engine:

* **For SQL Server:** Use `TOP N`, `YEAR(OrderDate) = 2023`, `LIKE '%term%'`.
* **For PostgreSQL:** Use `LIMIT N`, `EXTRACT(YEAR FROM order_date) = 2023`, `ILIKE '%term%'`.
* **For MySQL:** Use `LIMIT N`, `YEAR(order_date) = 2023`, `LIKE '%term%'`.

---

### Step 4: Update SQL Guard Safety Validation

Open [**`services/sql_guard.py`**](file:///d:/Workspace/AdvRAG/services/sql_guard.py):
Review the blacklisted destructive keywords to add any engine-specific dangerous commands:

```python
FORBIDDEN_KEYWORDS = [
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE",
    "CREATE", "GRANT", "REVOKE", "EXEC", "EXECUTE", "MERGE",
    "XP_CMDSHELL", "SHUTDOWN",
    # PostgreSQL specifics (if applicable):
    "COPY", "PG_SLEEP", "PG_READ_FILE", "DO"
]
```

---

### Step 5: Re-Index the ChromaDB Vector Store

ChromaDB stores qualitative/descriptive documents (such as product marketing copy, support knowledge, or catalog descriptions) to enable semantic vector retrieval.

#### 5.1. Customize the Extraction Script
Open [**`data/index_chroma.py`**](file:///d:/Workspace/AdvRAG/data/index_chroma.py) and update the query in `sync_adventureworks_to_chroma()` (lines 45–70) to extract the textual catalog tables from your new database:

```python
def sync_database_to_chroma():
    # Example SQL extracting product descriptions from your new database
    query = """
    SELECT 
        p.product_id,
        p.product_name,
        p.category_name,
        p.price,
        p.long_description AS description
    FROM catalog.products p
    WHERE p.is_active = 1
    """
    
    with engine.connect() as conn:
        records = conn.execute(text(query)).fetchall()
        
    documents = []
    metadatas = []
    ids = []
    
    for r in records:
        text_content = f"{r.product_name} - {r.category_name}. {r.description}"
        documents.append(text_content)
        metadatas.append({
            "product_id": str(r.product_id),
            "product_name": str(r.product_name),
            "price": float(r.price or 0.0),
            "description": str(r.description or "")
        })
        ids.append(f"doc_{r.product_id}")
        
    # Generate BAAI/bge-base-en-v1.5 embeddings & upsert
    embeddings = embedding_service.embed_documents(documents)
    collection.upsert(ids=ids, embeddings=embeddings, documents=documents, metadatas=metadatas)
```

#### 5.2. Run the Indexer Script
Execute the indexer script to populate `./data/chroma_db`:
```bash
python data/index_chroma.py
```

---

### Step 6: Update Dynamic Intent Router

Open [**`services/intent_router.py`**](file:///d:/Workspace/AdvRAG/services/intent_router.py):
Update domain-specific analytical keywords in `strict_structured_markers`:

```python
strict_structured_markers = [
    "top ", "highest", "lowest", "total sales", "revenue", "count",
    "how many", "quantity", "orders placed", "list price", "average",
    # Add new domain keywords (e.g., for healthcare or logistics):
    # "patients", "shipments", "tracking", "claims"
]
```

---

### Step 7: Update Frontend Preset Queries & Branding

Update the user-facing preset queries so they showcase questions relevant to your new database domain:

1. **[frontend/src/components/QueryInput.jsx](file:///d:/Workspace/AdvRAG/frontend/src/components/QueryInput.jsx):**
   Update `PRESETS` array (lines 4–10) with 4–5 sample natural language questions.
2. **[frontend/src/components/Sidebar.jsx](file:///d:/Workspace/AdvRAG/frontend/src/components/Sidebar.jsx):**
   Update `CATEGORIES` array (lines 4–35) with your new database query categories (e.g., Financial Metrics, Customer Analytics, Product Inventory).
3. **[frontend/src/components/Navbar.jsx](file:///d:/Workspace/AdvRAG/frontend/src/components/Navbar.jsx):**
   Update the database name badge (`<span>YourNewDatabase</span>`).

---

## 3. Migration Checklist Summary

| Task | File(s) to Modify | Verification Command |
|---|---|---|
| **1. Driver & `.env`** | [`.env`](file:///d:/Workspace/AdvRAG/.env), [`config.py`](file:///d:/Workspace/AdvRAG/config.py) | `curl http://localhost:8000/health` |
| **2. Read-Only DB User** | Target Database (SQL Server / Postgres / MySQL) | Test connection with `rag_readonly` |
| **3. Schema Introspection** | [`services/nl2sql_service.py`](file:///d:/Workspace/AdvRAG/services/nl2sql_service.py) | Run sample text query via `/query` |
| **4. SQL Guard Safety** | [`services/sql_guard.py`](file:///d:/Workspace/AdvRAG/services/sql_guard.py) | Run test mutations (verify `DROP`/`INSERT` blocked) |
| **5. ChromaDB Ingestion** | [`data/index_chroma.py`](file:///d:/Workspace/AdvRAG/data/index_chroma.py) | Run `python data/index_chroma.py` |
| **6. Intent Router** | [`services/intent_router.py`](file:///d:/Workspace/AdvRAG/services/intent_router.py) | Verify structured vs semantic classification |
| **7. Frontend Presets** | [`frontend/src/components/QueryInput.jsx`](file:///d:/Workspace/AdvRAG/frontend/src/components/QueryInput.jsx), [`Sidebar.jsx`](file:///d:/Workspace/AdvRAG/frontend/src/components/Sidebar.jsx) | Open `http://localhost:5173` |
