# Implementation Plan - Resolve 4 Architectural & Configuration Inconsistencies

Address and resolve four architectural inconsistencies identified across `services/semantic_search_service.py`, `db/models.py`, `main.py`, and `data/create_readonly_login.sql`.

## User Review Required

> [!IMPORTANT]
> - **Issue 1 (Chroma Distance Metric)**: `services/semantic_search_service.py` will now explicitly pass `metadata={"hnsw:space": "cosine"}` to `get_or_create_collection()`, matching `data/index_chroma.py`.
> - **Issue 2 (ORM Delete Cascade Contradiction)**: Remove `cascade="all, delete-orphan"` from `Region.sales`, `Category.products`, and `Product.sales` in `db/models.py`. This aligns ORM behavior with DB-level `ondelete="NO ACTION"`, protecting historical sales transaction data from accidental cascade deletion.
> - **Issue 3 (CORS Spec Violation)**: Update `CORSMiddleware` in `main.py` to set `allow_credentials=False` when using `allow_origins=["*"]`, adhering to W3C/WHATWG CORS specifications.
> - **Issue 4 (SQL Read-Only Login Policy)**: Update `data/create_readonly_login.sql` to include clear security documentation on `CHECK_POLICY = OFF` for POC vs production environments, and enable `CHECK_POLICY = ON` or document explicit policy requirements.

## Open Questions

None.

## Proposed Changes

### Semantic Search Service (`services/semantic_search_service.py`)

#### [MODIFY] [semantic_search_service.py](file:///d:/Workspace/AdvRAG/services/semantic_search_service.py)
- Pass `metadata={"hnsw:space": "cosine"}` to `self._chroma_client.get_or_create_collection(name=settings.CHROMA_COLLECTION_NAME, metadata={"hnsw:space": "cosine"})`.

---

### Database ORM Models (`db/models.py`)

#### [MODIFY] [models.py](file:///d:/Workspace/AdvRAG/db/models.py)
- Remove `cascade="all, delete-orphan"` from:
  - `Region.sales` relationship
  - `Category.products` relationship
  - `Product.sales` relationship

---

### Core API (`main.py`)

#### [MODIFY] [main.py](file:///d:/Workspace/AdvRAG/main.py)
- Update `CORSMiddleware`: set `allow_credentials=False` alongside `allow_origins=["*"]`.

---

### Database Provisioning Script (`data/create_readonly_login.sql`)

#### [MODIFY] [create_readonly_login.sql](file:///d:/Workspace/AdvRAG/data/create_readonly_login.sql)
- Add explanatory security documentation regarding `CHECK_POLICY = OFF` vs production password complexity policies.

---

### Automated Tests (`test_inconsistencies_fix.py`)

#### [NEW] [test_inconsistencies_fix.py](file:///d:/Workspace/AdvRAG/test_inconsistencies_fix.py)
- Unit tests to verify:
  1. Chroma collection initialization in `SemanticSearchService` configures `hnsw:space = cosine`.
  2. ORM models in `db/models.py` do not contain `delete-orphan` cascades on financial sales data.
  3. `CORSMiddleware` in `main.py` is compliant with standard CORS origin spec (`allow_credentials=False` with wildcard origins).

## Verification Plan

### Automated Tests
- Run `python test_inconsistencies_fix.py` and existing test scripts (`test_bugs_fix.py`, `test_phase4.py`).
