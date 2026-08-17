"""
Chroma Vector Indexer: Fetches full product descriptions and specifications from AdventureWorks2022,
embeds them using BAAI/bge-base-en-v1.5 via sentence-transformers,
and indexes vectors into local ChromaDB storage for high-precision semantic search.
"""

import sys
import logging
from pathlib import Path
# pyrefly: ignore [missing-import]
import pyodbc

# Add project root directory to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import settings
from services.embedding_service import LocalEmbeddingService
# pyrefly: ignore [missing-import]
import chromadb

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("index_chroma")


def sync_adventureworks_to_chroma():
    """Index all 294+ English product descriptions from AdventureWorks2022 into Chroma vector store."""
    logger.info("Connecting to SQL Server AdventureWorks2022 database...")
    
    conn_str = (
        f"DRIVER={{ODBC Driver 18 for SQL Server}};"
        f"SERVER={settings.SQL_SERVER_HOST};"
        f"DATABASE={settings.SQL_SERVER_DB};"
        f"Trusted_Connection=yes;"
        f"TrustServerCertificate=yes;"
    )

    sql = """
    SELECT DISTINCT
        p.ProductID,
        p.Name AS ProductName,
        p.ProductNumber,
        ISNULL(p.Color, 'N/A') AS Color,
        CAST(p.ListPrice AS FLOAT) AS ListPrice,
        ISNULL(pc.Name, 'General') AS CategoryName,
        ISNULL(sc.Name, 'General') AS SubcategoryName,
        ISNULL(pm.Name, p.Name) AS ModelName,
        pd.Description
    FROM Production.Product AS p
    JOIN Production.ProductModel AS pm 
        ON p.ProductModelID = pm.ProductModelID
    JOIN Production.ProductModelProductDescriptionCulture AS pmpdc 
        ON pm.ProductModelID = pmpdc.ProductModelID AND pmpdc.CultureID = 'en'
    JOIN Production.ProductDescription AS pd 
        ON pmpdc.ProductDescriptionID = pd.ProductDescriptionID
    LEFT JOIN Production.ProductSubcategory AS sc 
        ON p.ProductSubcategoryID = sc.ProductSubcategoryID
    LEFT JOIN Production.ProductCategory AS pc 
        ON sc.ProductCategoryID = pc.ProductCategoryID
    WHERE pd.Description IS NOT NULL AND LEN(pd.Description) > 5;
    """

    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()
    cursor.execute(sql)
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        logger.warning("No product descriptions found in AdventureWorks2022.")
        return

    logger.info(f"Fetched {len(rows)} product description records from AdventureWorks2022.")

    embedding_service = LocalEmbeddingService()
    
    logger.info(f"Initializing Persistent ChromaDB client at: {settings.CHROMA_PERSIST_DIRECTORY}")
    chroma_client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIRECTORY)
    collection = chroma_client.get_or_create_collection(
        name=settings.CHROMA_COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )

    ids = []
    documents = []
    metadatas = []

    for r in rows:
        pid, name, pnum, color, price, cat, subcat, model, desc = r
        doc_text = (
            f"Product: {name} | Model: {model} | Category: {cat} > {subcat} | "
            f"Color: {color} | Price: ${price:.2f} | Description: {desc}"
        )
        ids.append(str(pid))
        documents.append(doc_text)
        metadatas.append({
            "product_id": int(pid),
            "product_name": str(name),
            "product_number": str(pnum),
            "color": str(color),
            "category": str(cat),
            "subcategory": str(subcat),
            "model_name": str(model),
            "price": float(price),
            "description": str(desc)
        })

    logger.info("Generating embeddings with sentence-transformers (BAAI/bge-base-en-v1.5)...")
    embeddings = embedding_service.embed_documents(documents)

    logger.info(f"Upserting {len(ids)} vectors and rich metadata into Chroma collection '{settings.CHROMA_COLLECTION_NAME}'...")
    collection.upsert(
        ids=ids,
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas
    )

    logger.info(f"Successfully indexed {len(ids)} AdventureWorks2022 product descriptions into ChromaDB!")


if __name__ == "__main__":
    sync_adventureworks_to_chroma()
