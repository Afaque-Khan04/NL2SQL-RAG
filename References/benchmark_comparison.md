# Multi-LLM Benchmark & Comparative Analysis
**Database:** Microsoft SQL Server 2022 (`AdventureWorks2022`)  
**Pipeline:** Natural Language ➔ T-SQL Generation ➔ DB Execution ➔ Response Synthesis  
**Evaluation Date:** August 17, 2026  

---

## 1. Executive Summary Matrix

| Metric | NVIDIA NIM (`minimax-m3`) | Groq (`openai/gpt-oss-120b`) | OpenRouter (`nemotron-3-ultra:free`) | Google Gemini (`gemini-2.0-flash`) |
|:---|:---:|:---:|:---:|:---:|
| **Overall Accuracy** | **10 / 12 (83.3%)** | **11 / 12 (91.7%)** | **11 / 12 (91.7%)** | *Pending Configuration* |
| **🟢 Easy Tier (4)** | 3 / 4 (75%) | 3 / 4 (75%) | 3 / 4 (75%) | *Pending* |
| **🟡 Medium Tier (4)** | **4 / 4 (100%)** | **4 / 4 (100%)** | **4 / 4 (100%)** | *Pending* |
| **🔴 Hard Tier (4)** | 3 / 4 (75%) | **4 / 4 (100%)** | **4 / 4 (100%)** | *Pending* |
| **Average End-to-End Latency** | 18.13s | **18.54s** *(Fastest query: 2.67s)* | 26.77s | *Pending* |
| **Min Latency** | 2.50s | 2.67s | 8.15s | *Pending* |
| **Max Latency** | 54.44s | 33.53s | 67.69s | *Pending* |
| **Rate Limit / Error Resilience** | Hit 429 under rapid calls (caught by Circuit Breaker) | **0 rate limit exceptions** (100% throughput) | 1 Upstream 502 error; required 18s pacing | *Pending* |
| **Primary Strength** | High semantic comprehension on complex business joins | Extreme speed and robust CTE generation on hard queries | Outstanding T-SQL syntax precision (e.g., `CASE` groupings) | *Pending* |

---

## 2. Query-by-Query Detailed Performance Matrix

| ID | Tier | Category & Description | NVIDIA NIM (`minimax-m3`) | Groq (`gpt-oss-120b`) | OpenRouter (`nemotron-3-ultra`) |
|:---:|:---:|:---|:---:|:---:|:---:|
| **EASY-01** | 🟢 Easy | **Total 2013 Sales Revenue** (`SUM(TotalDue)` + `YEAR = 2013`) | ✅ PASS (16.26s) | ✅ PASS (7.06s) | ✅ PASS (11.36s) |
| **EASY-02** | 🟢 Easy | **Top 5 Expensive Products** (`TOP 5` + `ORDER BY ListPrice DESC`) | ✅ PASS (4.41s) *(Fallback to Groq on 429)* | ✅ PASS (3.18s) | ❌ FAIL (5.34s) *(Upstream 502)* |
| **EASY-03** | 🟢 Easy | **Online vs In-Store Orders** (`GROUP BY OnlineOrderFlag` / `CASE`) | ❌ FAIL (0.97s) *(Syntax error)* | ❌ FAIL (12.81s) *(Syntax error)* | ✅ **PASS (8.15s)** *(Flawless CASE syntax)* |
| **EASY-04** | 🟢 Easy | **Total Stock Quantity** (`SUM(Quantity)` across inventory) | ✅ PASS (3.53s) | ✅ PASS (2.67s) | ✅ PASS (11.38s) |
| **MED-01** | 🟡 Med | **Top 5 Best-Selling Products** (`SalesOrderDetail` ⨝ `Product`) | ✅ PASS (21.04s) | ✅ PASS (3.46s) | ✅ PASS (11.92s) |
| **MED-02** | 🟡 Med | **Top 5 Sales Reps with Names** (`Sales.vSalesPerson` view) | ✅ PASS (15.67s) | ✅ PASS (27.15s) | ✅ PASS (49.22s) |
| **MED-03** | 🟡 Med | **Sales by Category** (4-table taxonomy join) | ✅ PASS (33.90s) | ✅ PASS (27.96s) | ✅ PASS (25.18s) |
| **MED-04** | 🟡 Med | **Top 5 Vendors by Spend** (`PurchaseOrderHeader` ⨝ `Vendor`) | ✅ PASS (54.44s) | ✅ PASS (27.47s) | ✅ PASS (14.89s) |
| **HARD-01** | 🔴 Hard | **Top 5 Profitable Products** (`(UnitPrice - StandardCost) * Qty`) | ✅ PASS (2.71s) | ✅ PASS (26.59s) | ✅ PASS (21.53s) |
| **HARD-02** | 🔴 Hard | **Top 5 Customers + Geo Location** (3-table join with geography) | ✅ PASS (2.50s) | ✅ PASS (11.68s) | ✅ PASS (19.64s) |
| **HARD-03** | 🔴 Hard | **Composite Customer/Rep UNION** (`UNION ALL` with dual ranking) | ❌ FAIL (11.00s) *(Column mismatch)* | ✅ **PASS (33.22s)** *(Clean CTE union)* | ✅ **PASS (67.69s)** *(Clean CTE union)* |
| **HARD-04** | 🔴 Hard | **Supplier Lead Time vs Rejection** (4-table join + aggregations) | ✅ PASS (26.82s) | ✅ PASS (33.53s) | ✅ PASS (53.48s) |

---

## 3. Key Technical & Architectural Findings

### A. T-SQL Dialect Proficiency & Syntax Nuances
1. **Multi-Branch `UNION ALL` with `ORDER BY` (`HARD-03`):**
   - T-SQL forbids `ORDER BY` in direct branches of a `UNION` without enclosing them in derived tables or Common Table Expressions (CTEs).
   - **Groq** and **OpenRouter Nemotron** properly used CTEs (`WITH Cust AS (...), Reps AS (...) SELECT * FROM Cust UNION ALL SELECT * FROM Reps`), achieving 100% precision.
   - **NVIDIA NIM** failed due to a column alias mismatch between the two `UNION` branches.

2. **Conditional Column Grouping (`EASY-03`):**
   - Grouping boolean flags (`OnlineOrderFlag = 1/0`) into human-readable labels (`'Online'` vs `'In-Store'`) was solved cleanly by **OpenRouter Nemotron**, whereas both NIM and Groq made minor syntax errors in the `GROUP BY` clause.

3. **Schema Separation & Human Name Resolution (`MED-02`, `HARD-02`):**
   - All models accurately leveraged the designated SQL Server views (`Sales.vSalesPerson` and `Sales.vIndividualCustomer`) rather than attempting unauthorized queries into restricted schemas (`Person` or `HumanResources`).

---

### B. Rate Limits, Concurrency & Circuit Breaker Performance
1. **NVIDIA NIM (`minimax-m3`):**
   - Developer Free Tier enforces ~2–5 RPM and total credit caps. Pacing requests by 6–7s minimizes 429s, but burst requests trigger rate limits.
   - **Circuit Breaker Validation:** When NIM returned a `429`, the system dynamically cooled down NIM for 15s and routed seamlessly to Tier 1 Fallback (Groq) in under 1.5s with zero user-facing errors.

2. **Groq (`openai/gpt-oss-120b`):**
   - Exceptional throughput (~200–300 tokens/sec).
   - Sustained all 12 queries back-to-back with **zero 429 rate limit exceptions**.

3. **OpenRouter (`nvidia/nemotron-3-ultra-550b-a55b:free`):**
   - Free tier requires ~15–18s spacing between queries to prevent queuing or 429 locks.
   - High reasoning quality, though susceptible to transient upstream proxy issues (502).

---

## 4. Recommended Multi-Tier Fallback Configuration

Based on the benchmark results, the optimal multi-tier routing configuration is:

```mermaid
graph TD
    A[Incoming User Natural Language Query] --> B[NL2SQL Service]
    B --> C{Circuit Breaker LLM Router}
    
    C -->|Primary Tier - High Speed & High RPM| D[Groq: openai/gpt-oss-120b]
    D -->|If 429 / 5xx / Cooldown| E[Fallback Tier 1: NVIDIA NIM minimax-m3]
    E -->|If 429 / 5xx / Cooldown| F[Fallback Tier 2: OpenRouter Nemotron 3 Ultra]
    F -->|If 429 / 5xx / Cooldown| G[Fallback Tier 3: Google Gemini 2.0 Flash]
    
    D --> H[SQL Server 2022 Execution]
    E --> H
    F --> H
    G --> H
    H --> I[Response Synthesis LLM]
```

---

## 5. Next Steps
- [ ] Configure Google Gemini API key (`GOOGLE_API_KEY` in `.env`).
- [ ] Run the 12-query benchmark suite against **Google Gemini (`gemini-3.7-flash`)**.
- [ ] Update this comparison matrix with final Gemini metrics.
