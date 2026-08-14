"""
Sales_Demo Database Setup Script
Creates the Sales_Demo database on local SQLEXPRESS, creates all 7 tables,
and bulk-loads data from CSV files in the Dataset/ folder.

Usage: python setup_sales_demo_db.py
"""

import os
import sys
import time

# pyrefly: ignore [missing-import]
import pyodbc
import pandas as pd
# pyrefly: ignore [missing-import]
from sqlalchemy import create_engine, text as sa_text

# ── Configuration ──────────────────────────────────────────────────────────────
SERVER = r".\SQLEXPRESS"
DATABASE = "Sales_Demo"
DRIVER = "ODBC Driver 18 for SQL Server"
DATASET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Dataset")

CONN_STR_MASTER = (
    f"DRIVER={{{DRIVER}}};"
    f"SERVER={SERVER};"
    f"DATABASE=master;"
    f"Trusted_Connection=yes;"
    f"TrustServerCertificate=yes;"
)

CONN_STR_DB = (
    f"DRIVER={{{DRIVER}}};"
    f"SERVER={SERVER};"
    f"DATABASE={DATABASE};"
    f"Trusted_Connection=yes;"
    f"TrustServerCertificate=yes;"
)

SQLALCHEMY_URL = (
    f"mssql+pyodbc://@{SERVER}/{DATABASE}"
    f"?driver={DRIVER.replace(' ', '+')}"
    f"&Trusted_Connection=yes"
    f"&TrustServerCertificate=yes"
)

# ── Table DDL (creation order respects FK dependencies) ────────────────────────
TABLE_DDL = {
    "categories": """
        IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'categories')
        CREATE TABLE categories (
            CategoryID   INT           NOT NULL PRIMARY KEY,
            CategoryName NVARCHAR(200) NOT NULL
        );
    """,

    "countries": """
        IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'countries')
        CREATE TABLE countries (
            CountryID    INT           NOT NULL PRIMARY KEY,
            CountryName  NVARCHAR(200) NOT NULL,
            CountryCode  NVARCHAR(10)  NULL
        );
    """,

    "cities": """
        IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'cities')
        CREATE TABLE cities (
            CityID      INT           NOT NULL PRIMARY KEY,
            CityName    NVARCHAR(200) NOT NULL,
            Zipcode     NVARCHAR(20)  NOT NULL,
            CountryID   INT           NOT NULL,
            CONSTRAINT FK_cities_countries FOREIGN KEY (CountryID) REFERENCES countries(CountryID)
        );
    """,

    "cities_ix": """
        IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_cities_CountryID')
        CREATE INDEX IX_cities_CountryID ON cities(CountryID);
    """,

    "products": """
        IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'products')
        CREATE TABLE products (
            ProductID    INT            NOT NULL PRIMARY KEY,
            ProductName  NVARCHAR(300)  NOT NULL,
            Price        DECIMAL(10,4)  NOT NULL,
            CategoryID   INT            NOT NULL,
            Class        NVARCHAR(50)   NULL,
            ModifyDate   DATETIME       NULL,
            Resistant    NVARCHAR(50)   NULL,
            IsAllergic   NVARCHAR(50)   NULL,
            VitalityDays DECIMAL(10,2)  NULL,
            CONSTRAINT FK_products_categories FOREIGN KEY (CategoryID) REFERENCES categories(CategoryID)
        );
    """,

    "products_ix": """
        IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_products_CategoryID')
        CREATE INDEX IX_products_CategoryID ON products(CategoryID);
    """,

    "employees": """
        IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'employees')
        CREATE TABLE employees (
            EmployeeID    INT           NOT NULL PRIMARY KEY,
            FirstName     NVARCHAR(100) NOT NULL,
            MiddleInitial NVARCHAR(5)   NULL,
            LastName      NVARCHAR(100) NOT NULL,
            BirthDate     DATETIME      NULL,
            Gender        NVARCHAR(5)   NULL,
            CityID        INT           NOT NULL,
            HireDate      DATETIME      NULL,
            CONSTRAINT FK_employees_cities FOREIGN KEY (CityID) REFERENCES cities(CityID)
        );
    """,

    "employees_ix": """
        IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_employees_CityID')
        CREATE INDEX IX_employees_CityID ON employees(CityID);
    """,

    "customers": """
        IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'customers')
        CREATE TABLE customers (
            CustomerID    INT           NOT NULL PRIMARY KEY,
            FirstName     NVARCHAR(100) NOT NULL,
            MiddleInitial NVARCHAR(5)   NULL,
            LastName      NVARCHAR(100) NOT NULL,
            CityID        INT           NOT NULL,
            Address       NVARCHAR(300) NULL,
            CONSTRAINT FK_customers_cities FOREIGN KEY (CityID) REFERENCES cities(CityID)
        );
    """,

    "customers_ix": """
        IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_customers_CityID')
        CREATE INDEX IX_customers_CityID ON customers(CityID);
    """,

    "sales": """
        IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'sales')
        CREATE TABLE sales (
            SalesID           INT            NOT NULL PRIMARY KEY,
            SalesPersonID     INT            NOT NULL,
            CustomerID        INT            NOT NULL,
            ProductID         INT            NOT NULL,
            Quantity          INT            NOT NULL,
            Discount          DECIMAL(5,2)   NOT NULL DEFAULT 0,
            TotalPrice        DECIMAL(12,2)  NOT NULL DEFAULT 0,
            SalesDate         DATETIME       NULL,
            TransactionNumber NVARCHAR(50)   NULL,
            CONSTRAINT FK_sales_employees FOREIGN KEY (SalesPersonID) REFERENCES employees(EmployeeID),
            CONSTRAINT FK_sales_customers FOREIGN KEY (CustomerID)    REFERENCES customers(CustomerID),
            CONSTRAINT FK_sales_products  FOREIGN KEY (ProductID)     REFERENCES products(ProductID)
        );
    """,

    "sales_ix1": """
        IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_sales_SalesPersonID')
        CREATE INDEX IX_sales_SalesPersonID ON sales(SalesPersonID);
    """,
    "sales_ix2": """
        IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_sales_CustomerID')
        CREATE INDEX IX_sales_CustomerID ON sales(CustomerID);
    """,
    "sales_ix3": """
        IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_sales_ProductID')
        CREATE INDEX IX_sales_ProductID ON sales(ProductID);
    """,
    "sales_ix4": """
        IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_sales_SalesDate')
        CREATE INDEX IX_sales_SalesDate ON sales(SalesDate);
    """,
    "sales_ix5": """
        IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_sales_TransactionNumber')
        CREATE INDEX IX_sales_TransactionNumber ON sales(TransactionNumber);
    """,
}

# ── CSV → Table mapping (load order respects FK dependencies) ──────────────────
CSV_TABLE_MAP = [
    ("categories.csv", "categories"),
    ("countries.csv",  "countries"),
    ("cities.csv",     "cities"),
    ("products.csv",   "products"),
    ("employees.csv",  "employees"),
    ("customers.csv",  "customers"),
    ("sales.csv",      "sales"),
]


def create_database():
    """Create the Sales_Demo database if it doesn't exist."""
    print(f"[1/3] Creating database '{DATABASE}' on {SERVER}...")
    conn = pyodbc.connect(CONN_STR_MASTER, autocommit=True)
    cursor = conn.cursor()
    cursor.execute(f"""
        IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = '{DATABASE}')
            CREATE DATABASE [{DATABASE}];
    """)
    cursor.close()
    conn.close()
    print(f"  ✓ Database '{DATABASE}' ready.")


def create_tables():
    """Create all 7 tables with proper schema, FKs, and indexes."""
    print(f"\n[2/3] Creating tables in '{DATABASE}'...")
    conn = pyodbc.connect(CONN_STR_DB, autocommit=True)
    cursor = conn.cursor()

    for name, ddl in TABLE_DDL.items():
        try:
            cursor.execute(ddl.strip())
            label = name.replace("_ix", " index").replace("_ix1", " index").replace("_ix2", " index")
            print(f"  ✓ {label} created/verified.")
        except pyodbc.Error as e:
            if "already exists" in str(e):
                print(f"  ✓ {name} already exists (skipped).")
            else:
                print(f"  ✗ Error creating {name}: {e}")
                raise

    cursor.close()
    conn.close()
    print("  ✓ All tables and indexes ready.")


def load_csv_data():
    """Load CSV data into tables using pandas with fast_executemany for bulk performance."""
    print(f"\n[3/3] Loading CSV data into '{DATABASE}'...")

    engine = create_engine(SQLALCHEMY_URL, fast_executemany=True)

    for csv_file, table_name in CSV_TABLE_MAP:
        csv_path = os.path.join(DATASET_DIR, csv_file)
        if not os.path.exists(csv_path):
            print(f"  ✗ CSV file not found: {csv_path}")
            sys.exit(1)

        # Check if table already has data (skip on re-run)
        with engine.connect() as conn:
            row_count = conn.execute(sa_text(f"SELECT COUNT(*) FROM {table_name}")).scalar()
            if row_count > 0:
                print(f"  ⊘ '{table_name}' already has {row_count:,} rows — skipping.")
                continue

        start = time.time()
        file_size_mb = os.path.getsize(csv_path) / (1024 * 1024)

        if file_size_mb > 50:
            # Large file: chunked loading to control memory
            print(f"  ⏳ Loading '{csv_file}' ({file_size_mb:.1f} MB) into '{table_name}' in chunks...")
            total_rows = 0
            chunk_size = 100_000
            for i, chunk in enumerate(pd.read_csv(csv_path, chunksize=chunk_size)):
                chunk.to_sql(table_name, engine, if_exists="append", index=False)
                total_rows += len(chunk)
                elapsed = time.time() - start
                rate = total_rows / elapsed if elapsed > 0 else 0
                print(f"      Chunk {i+1}: {total_rows:,} rows loaded ({rate:,.0f} rows/sec)")
            elapsed = time.time() - start
            print(f"  ✓ '{table_name}': {total_rows:,} rows loaded in {elapsed:.1f}s")
        else:
            # Small file: load entire CSV at once
            print(f"  ⏳ Loading '{csv_file}' ({file_size_mb:.1f} MB) into '{table_name}'...")
            df = pd.read_csv(csv_path)
            df.to_sql(table_name, engine, if_exists="append", index=False)
            elapsed = time.time() - start
            print(f"  ✓ '{table_name}': {len(df):,} rows loaded in {elapsed:.1f}s")

    # Ensure TotalPrice is computed (Quantity * Price * (1 - Discount))
    with engine.connect() as conn:
        zero_total_count = conn.execute(sa_text("SELECT COUNT(*) FROM sales WHERE TotalPrice = 0")).scalar()
        if zero_total_count > 0:
            print(f"  ⏳ Computing TotalPrice for {zero_total_count:,} sales transactions...")
            start_update = time.time()
            conn.execute(sa_text(
                "UPDATE sales SET TotalPrice = ROUND(sales.Quantity * products.Price * (1.0 - sales.Discount), 2) "
                "FROM sales JOIN products ON sales.ProductID = products.ProductID"
            ))
            conn.commit()
            print(f"  ✓ TotalPrice computed in {time.time() - start_update:.1f}s")

    # Final verification
    print(f"\n{'='*50}")
    print("Final Row Count Verification:")
    print(f"{'='*50}")
    with engine.connect() as conn:
        for _, table_name in CSV_TABLE_MAP:
            count = conn.execute(sa_text(f"SELECT COUNT(*) FROM {table_name}")).scalar()
            print(f"  {table_name:15s} -> {count:>10,} rows")


if __name__ == "__main__":
    print("=" * 50)
    print("Sales_Demo Database Setup")
    print("=" * 50)
    overall_start = time.time()

    create_database()
    create_tables()
    load_csv_data()

    total_elapsed = time.time() - overall_start
    print(f"\n Done! Setup complete in {total_elapsed:.1f}s")
