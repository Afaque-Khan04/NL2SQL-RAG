"""
SQLAlchemy ORM models for AdventureWorks2022 database.

Covers the three active schemas: Sales, Purchasing, Production.
This file is the single source of truth for database table definitions,
introspected by the NL2SQL service's dynamic schema inspector.

Note: Only the most commonly queried tables are modeled here.
The NL2SQL service introspects the full schema dynamically at runtime.
"""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

# pyrefly: ignore [missing-import]
from sqlalchemy import (
    Integer,
    SmallInteger,
    String,
    Numeric,
    DateTime,
    Boolean,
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


# ─── Production Schema ───────────────────────────────────────────────────────

class ProductCategory(Base):
    """Production.ProductCategory – top-level product taxonomy."""
    __tablename__ = "ProductCategory"
    __table_args__ = {"schema": "Production"}

    ProductCategoryID: Mapped[int] = mapped_column(Integer, primary_key=True)
    Name: Mapped[str] = mapped_column(String(50), nullable=False)

    subcategories: Mapped[List["ProductSubcategory"]] = relationship(
        "ProductSubcategory", back_populates="category", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<ProductCategory(ID={self.ProductCategoryID}, Name='{self.Name}')>"


class ProductSubcategory(Base):
    """Production.ProductSubcategory – mid-level product taxonomy."""
    __tablename__ = "ProductSubcategory"
    __table_args__ = {"schema": "Production"}

    ProductSubcategoryID: Mapped[int] = mapped_column(Integer, primary_key=True)
    ProductCategoryID: Mapped[int] = mapped_column(
        Integer, ForeignKey("Production.ProductCategory.ProductCategoryID"), nullable=False
    )
    Name: Mapped[str] = mapped_column(String(50), nullable=False)

    category: Mapped["ProductCategory"] = relationship("ProductCategory", back_populates="subcategories")
    products: Mapped[List["Product"]] = relationship(
        "Product", back_populates="subcategory", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<ProductSubcategory(ID={self.ProductSubcategoryID}, Name='{self.Name}')>"


class Product(Base):
    """Production.Product – product catalog (504 rows)."""
    __tablename__ = "Product"
    __table_args__ = {"schema": "Production"}

    ProductID: Mapped[int] = mapped_column(Integer, primary_key=True)
    Name: Mapped[str] = mapped_column(String(50), nullable=False)
    ProductNumber: Mapped[str] = mapped_column(String(25), nullable=False)
    Color: Mapped[Optional[str]] = mapped_column(String(15), nullable=True)
    StandardCost: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    ListPrice: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    Size: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    Weight: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    ProductSubcategoryID: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("Production.ProductSubcategory.ProductSubcategoryID"), nullable=True
    )
    SellStartDate: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    SellEndDate: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    subcategory: Mapped[Optional["ProductSubcategory"]] = relationship("ProductSubcategory", back_populates="products")

    def __repr__(self) -> str:
        return f"<Product(ID={self.ProductID}, Name='{self.Name}', ListPrice={self.ListPrice})>"


# ─── Sales Schema ────────────────────────────────────────────────────────────

class SalesTerritory(Base):
    """Sales.SalesTerritory – geographic sales regions."""
    __tablename__ = "SalesTerritory"
    __table_args__ = {"schema": "Sales"}

    TerritoryID: Mapped[int] = mapped_column(Integer, primary_key=True)
    Name: Mapped[str] = mapped_column(String(50), nullable=False)
    CountryRegionCode: Mapped[str] = mapped_column(String(3), nullable=False)
    Group: Mapped[str] = mapped_column(String(50), nullable=False)
    SalesYTD: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    SalesLastYear: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)

    def __repr__(self) -> str:
        return f"<SalesTerritory(ID={self.TerritoryID}, Name='{self.Name}', Group='{self.Group}')>"


class Customer(Base):
    """Sales.Customer – customer dimension (19,820 rows)."""
    __tablename__ = "Customer"
    __table_args__ = {"schema": "Sales"}

    CustomerID: Mapped[int] = mapped_column(Integer, primary_key=True)
    PersonID: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    StoreID: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    TerritoryID: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("Sales.SalesTerritory.TerritoryID"), nullable=True
    )
    AccountNumber: Mapped[str] = mapped_column(String(10), nullable=False)

    def __repr__(self) -> str:
        return f"<Customer(ID={self.CustomerID}, AccountNumber='{self.AccountNumber}')>"


class SalesOrderHeader(Base):
    """Sales.SalesOrderHeader – order-level header (31,465 rows)."""
    __tablename__ = "SalesOrderHeader"
    __table_args__ = {"schema": "Sales"}

    SalesOrderID: Mapped[int] = mapped_column(Integer, primary_key=True)
    OrderDate: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    DueDate: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ShipDate: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    Status: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    OnlineOrderFlag: Mapped[bool] = mapped_column(Boolean, nullable=False)
    SalesOrderNumber: Mapped[str] = mapped_column(String(25), nullable=False)
    CustomerID: Mapped[int] = mapped_column(
        Integer, ForeignKey("Sales.Customer.CustomerID"), nullable=False
    )
    SalesPersonID: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    TerritoryID: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("Sales.SalesTerritory.TerritoryID"), nullable=True
    )
    SubTotal: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    TaxAmt: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    Freight: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    TotalDue: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)

    details: Mapped[List["SalesOrderDetail"]] = relationship(
        "SalesOrderDetail", back_populates="order", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<SalesOrderHeader(ID={self.SalesOrderID}, OrderDate={self.OrderDate}, TotalDue={self.TotalDue})>"


class SalesOrderDetail(Base):
    """Sales.SalesOrderDetail – order line items (121,317 rows)."""
    __tablename__ = "SalesOrderDetail"
    __table_args__ = {"schema": "Sales"}

    SalesOrderID: Mapped[int] = mapped_column(
        Integer, ForeignKey("Sales.SalesOrderHeader.SalesOrderID"), primary_key=True
    )
    SalesOrderDetailID: Mapped[int] = mapped_column(Integer, primary_key=True)
    OrderQty: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    ProductID: Mapped[int] = mapped_column(
        Integer, ForeignKey("Production.Product.ProductID"), nullable=False
    )
    UnitPrice: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    UnitPriceDiscount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    LineTotal: Mapped[Decimal] = mapped_column(Numeric(38, 6), nullable=False)

    order: Mapped["SalesOrderHeader"] = relationship("SalesOrderHeader", back_populates="details")

    def __repr__(self) -> str:
        return f"<SalesOrderDetail(OrderID={self.SalesOrderID}, DetailID={self.SalesOrderDetailID}, LineTotal={self.LineTotal})>"


# ─── Purchasing Schema ───────────────────────────────────────────────────────

class Vendor(Base):
    """Purchasing.Vendor – supplier/vendor dimension (104 rows)."""
    __tablename__ = "Vendor"
    __table_args__ = {"schema": "Purchasing"}

    BusinessEntityID: Mapped[int] = mapped_column(Integer, primary_key=True)
    AccountNumber: Mapped[str] = mapped_column(String(15), nullable=False)
    Name: Mapped[str] = mapped_column(String(50), nullable=False)
    CreditRating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    ActiveFlag: Mapped[bool] = mapped_column(Boolean, nullable=False)

    def __repr__(self) -> str:
        return f"<Vendor(ID={self.BusinessEntityID}, Name='{self.Name}')>"


class PurchaseOrderHeader(Base):
    """Purchasing.PurchaseOrderHeader – purchase orders (4,012 rows)."""
    __tablename__ = "PurchaseOrderHeader"
    __table_args__ = {"schema": "Purchasing"}

    PurchaseOrderID: Mapped[int] = mapped_column(Integer, primary_key=True)
    RevisionNumber: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    Status: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    EmployeeID: Mapped[int] = mapped_column(Integer, nullable=False)
    VendorID: Mapped[int] = mapped_column(
        Integer, ForeignKey("Purchasing.Vendor.BusinessEntityID"), nullable=False
    )
    OrderDate: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ShipDate: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    SubTotal: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    TaxAmt: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    Freight: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    TotalDue: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)

    details: Mapped[List["PurchaseOrderDetail"]] = relationship(
        "PurchaseOrderDetail", back_populates="order", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<PurchaseOrderHeader(ID={self.PurchaseOrderID}, OrderDate={self.OrderDate}, TotalDue={self.TotalDue})>"


class PurchaseOrderDetail(Base):
    """Purchasing.PurchaseOrderDetail – purchase order line items (8,845 rows)."""
    __tablename__ = "PurchaseOrderDetail"
    __table_args__ = {"schema": "Purchasing"}

    PurchaseOrderID: Mapped[int] = mapped_column(
        Integer, ForeignKey("Purchasing.PurchaseOrderHeader.PurchaseOrderID"), primary_key=True
    )
    PurchaseOrderDetailID: Mapped[int] = mapped_column(Integer, primary_key=True)
    OrderQty: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    ProductID: Mapped[int] = mapped_column(
        Integer, ForeignKey("Production.Product.ProductID"), nullable=False
    )
    UnitPrice: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    LineTotal: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    ReceivedQty: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    RejectedQty: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    StockedQty: Mapped[Decimal] = mapped_column(Numeric(9, 2), nullable=False)

    order: Mapped["PurchaseOrderHeader"] = relationship("PurchaseOrderHeader", back_populates="details")

    def __repr__(self) -> str:
        return f"<PurchaseOrderDetail(OrderID={self.PurchaseOrderID}, DetailID={self.PurchaseOrderDetailID})>"
