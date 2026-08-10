"""
Chroma Vector Indexer: Fetches product records from SQL Server (AdvRAG_DB),
embeds name & description using BAAI/bge-base-en-v1.5 via sentence-transformers,
and indexes vectors into local ChromaDB storage.
"""

import sys
import logging
from pathlib import Path

# Add project root directory to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

# pyrefly: ignore [missing-import]
from sqlalchemy import create_engine
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import sessionmaker

from config import settings
from db.models import Product, Category
from services.embedding_service import LocalEmbeddingService
# pyrefly: ignore [missing-import]
import chromadb

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("index_chroma")


def sync_products_to_chroma():
    """Index all products from SQL Server into Chroma vector store."""
    logger.info("Connecting to SQL Server database...")
    engine = create_engine(settings.database_url)
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        products = session.query(Product).all()
        if not products:
            logger.warning("No products found in SQL Server database. Run seed_data.py first.")
            return

        logger.info(f"Fetched {len(products)} products from database.")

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

        for p in products:
            doc_text = f"{p.name}: {p.description or ''}"
            ids.append(str(p.id))
            documents.append(doc_text)
            metadatas.append({
                "product_id": p.id,
                "product_name": p.name,
                "category_id": p.category_id,
                "price": float(p.price)
            })

        logger.info("Generating embeddings with sentence-transformers (BAAI/bge-base-en-v1.5)...")
        embeddings = embedding_service.embed_documents(documents)

        logger.info("Upserting vectors and metadata into Chroma collection...")
        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas
        )

        logger.info(f"Successfully indexed {len(ids)} product descriptions into ChromaDB!")

    except Exception as e:
        logger.error(f"Error indexing products to ChromaDB: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    sync_products_to_chroma()
