"""
SQLAlchemy ORM models for Advanced RAG POC.

Defines the normalized database schema:
- regions (reference table)
- categories (reference table)
- products (catalog table; description used for Chroma semantic embeddings)
- sales (fact table; stores transaction history and aggregations)

This file is the single source of truth for database table definitions,
introspected by LlamaIndex's NLSQLTableQueryEngine.
"""

from datetime import datetime, date
from decimal import Decimal
from typing import List, Optional

# pyrefly: ignore [missing-import]
from sqlalchemy import (
    Integer,
    String,
    Text,
    Numeric,
    Date,
    DateTime,
    ForeignKey,
)
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""
    pass


class Region(Base):
    """Reference table for geographic regions."""
    __tablename__ = "regions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    sales: Mapped[List["Sale"]] = relationship(
        "Sale", back_populates="region", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Region(id={self.id}, name='{self.name}')>"


class Category(Base):
    """Reference table for product categories."""
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    products: Mapped[List["Product"]] = relationship(
        "Product", back_populates="category", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Category(id={self.id}, name='{self.name}')>"


class Product(Base):
    """Catalog table for products.
    
    The description field serves as the primary text source embedded into Chroma
    for the semantic search path.
    """
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("categories.id", ondelete="NO ACTION"), nullable=False, index=True
    )
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    # Relationships
    category: Mapped["Category"] = relationship("Category", back_populates="products")
    sales: Mapped[List["Sale"]] = relationship(
        "Sale", back_populates="product", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Product(id={self.id}, name='{self.name}', price={self.price})>"


class Sale(Base):
    """Fact table recording product sales transactions across regions."""
    __tablename__ = "sales"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="NO ACTION"), nullable=False, index=True
    )
    region_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("regions.id", ondelete="NO ACTION"), nullable=False, index=True
    )
    sale_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    # Relationships
    product: Mapped["Product"] = relationship("Product", back_populates="sales")
    region: Mapped["Region"] = relationship("Region", back_populates="sales")

    def __repr__(self) -> str:
        return (
            f"<Sale(id={self.id}, product_id={self.product_id}, "
            f"region_id={self.region_id}, total_amount={self.total_amount})>"
        )
