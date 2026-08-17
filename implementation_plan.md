# Implementation Plan - React + Vite + Tailwind CSS + AG-Grid UI

Build a modern, high-performance web frontend (**"Natural Language SQL Studio"**) using **React, Vite, Tailwind CSS, and AG Grid** connected directly to the FastAPI backend (`http://localhost:8000`).

---

## User Review Required

> [!IMPORTANT]
> - The new React app will be created inside a dedicated directory: `d:\Workspace\AdvRAG\frontend`.
> - It runs independently via `npm run dev` (typically on `http://localhost:5173`) while FastAPI runs on `http://localhost:8000`.
> - The existing Streamlit prototype in `app.py` remains intact and unaffected as a fallback.
> - As per requirements, the React UI focuses entirely on the **Tabular SQL Data Grid** and **T-SQL inspection**, omitting conversational text synthesis.

---

## Proposed Architecture & UI Layout

```
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│  [ Top Bar ]: 🤖 Advanced RAG System (SQL-based) | 🟢 API Connected (Port 8000) | SQL Server 2022       │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│  [ Search & Voice Bar ]:                                                                                 │
│  [ 🔍 "List the top 5 most expensive products by list price"                               ] [ 🎙️ ] [Run] │
│  Presets: [📊 Top 5 Accessories] [📑 Revenue in 2013] [🗂️ Stock Quantity] [🔍 Touring Bikes]            │
├────────────────────────────┬─────────────────────────────────────────────────────────────────────────────┤
│  [ Left Sidebar ]          │  [ Execution Status Bar ]:                                                  │
│  • Recent Query History    │  [Badge: SQL STRUCTURED] [⏱️ 2.4s] [📋 10 Rows] [💾 Export CSV] [📋 Copy SQL]│
│  • Preset Categories       ├─────────────────────────────────────────────────────────────────────────────┤
│    - Sales & Revenue       │  [ T-SQL Query Inspector ] (Collapsible Code Block with Syntax Highlighting)│
│    - Inventory & Stock     │  SELECT TOP 5 p.Name, p.ListPrice FROM Production.Product ...               │
│    - Purchasing & Vendors  ├─────────────────────────────────────────────────────────────────────────────┤
│    - Semantic Catalog      │  [ AG-Grid Tabular Data Studio ]                                            │
│  • Database Info           │  ┌────────────┬──────────────────┬──────────────┬──────────────┐            │
│    - AdventureWorks2022    │  │ ProductID  │ ProductName      │ ProductNum   │ ListPrice    │            │
│    - ChromaDB (294 items)  │  ├────────────┼──────────────────┼──────────────┼──────────────┤            │
│                            │  │ 753        │ Road-150 Red, 56 │ BK-R93R-56   │ $3,578.27    │            │
│                            │  │ 793        │ Road-250 Blk, 44 │ BK-R89B-44   │ $2,443.35    │            │
│                            │  │ ...        │ ...              │ ...          │ ...          │            │
│                            │  └────────────┴──────────────────┴──────────────┴──────────────┘            │
│                            │  Pagination: Page 1 of 1 | Rows: 1 - 5 of 5                                 │
└────────────────────────────┴─────────────────────────────────────────────────────────────────────────────┘
```

---

## Proposed Changes

### Frontend Subsystem (`frontend/`)

#### [NEW] [package.json](file:///d:/Workspace/AdvRAG/frontend/package.json)
- Project dependencies: `react`, `react-dom`, `ag-grid-react`, `ag-grid-community`, `lucide-react`, `tailwindcss`, `postcss`, `autoprefixer`, `vite`.

#### [NEW] [vite.config.js](file:///d:/Workspace/AdvRAG/frontend/vite.config.js)
- Configures Vite build and dev server with proxy to `http://localhost:8000` to avoid any CORS friction.

#### [NEW] [tailwind.config.js](file:///d:/Workspace/AdvRAG/frontend/tailwind.config.js) & [src/index.css](file:///d:/Workspace/AdvRAG/frontend/src/index.css)
- Slate/Dark developer studio theme with AG Grid dark theme (`ag-theme-quartz-dark`) and custom glassmorphism styles.

#### [NEW] Components:
- **`src/components/Navbar.jsx`**: Header bar with system branding and live FastAPI `/health` indicator.
- **`src/components/QueryInput.jsx`**: Natural language input with voice recording (Web Audio / MediaRecorder) and preset query chips.
- **`src/components/SqlInspector.jsx`**: Collapsible syntax-highlighted T-SQL statement viewer with 1-click clipboard copy.
- **`src/components/DataGrid.jsx`**: AG Grid integration with dynamic columns auto-generated from backend JSON, custom number/currency formatting, multi-column sorting, column resizing, and 1-click CSV export.
- **`src/components/Sidebar.jsx`**: History of recent queries with 1-click re-run and organized database presets.
- **`src/services/api.js`**: API service layer mapping to `/query`, `/query_audio`, and `/health`.

---

## Verification Plan

### Automated & Build Verification
- Initialize project with non-interactive `npm create vite@latest frontend -- --template react`.
- Install dependencies (`ag-grid-react`, `ag-grid-community`, `lucide-react`, `tailwindcss`).
- Verify production build compiles without errors: `npm run build`.

### Manual & Interactive Testing
1. **Health Check Integration:** Verify backend connection status reflects live state.
2. **Text Query Test (Structured):** Run `"What are the top 5 most popular accessories?"` ➔ Verify AG Grid renders 5 rows with columns: `ProductName`, `TotalQuantitySold`.
3. **Complex Aggregation Query Test:** Run `"Total sales revenue for all orders placed in 2013"` ➔ Verify single aggregated result row.
4. **Semantic Vector Query Test:** Run `"What products are good for long distance touring and travel?"` ➔ Verify AG Grid displays retrieved catalog items with metadata.
5. **AG Grid Interactivity Test:** Test column sorting, column resizing, column filtering, and CSV export download.
6. **Voice Recording Test:** Record microphone query and verify `/query_audio` pipeline execution.
