"""
SQLAlchemy ORM models for Sales_Demo database.

Defines the normalized database schema (7 tables):
- categories (reference table)
- countries (reference table)
- cities (FK → countries)
- products (FK → categories)
- employees (FK → cities)
- customers (FK → cities)
- sales (fact table; FK → employees, customers, products)

This file is the single source of truth for database table definitions,
introspected by the NL2SQL service's dynamic schema inspector.
"""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

# pyrefly: ignore [missing-import]
from sqlalchemy import (
    Integer,
    String,
    Numeric,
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


class Category(Base):
    """Reference table for product categories."""
    __tablename__ = "categories"

    CategoryID: Mapped[int] = mapped_column(Integer, primary_key=True)
    CategoryName: Mapped[str] = mapped_column(String(200), nullable=False)

    # Relationships
    products: Mapped[List["Product"]] = relationship(
        "Product", back_populates="category", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Category(CategoryID={self.CategoryID}, CategoryName='{self.CategoryName}')>"


class Country(Base):
    """Reference table for countries."""
    __tablename__ = "countries"

    CountryID: Mapped[int] = mapped_column(Integer, primary_key=True)
    CountryName: Mapped[str] = mapped_column(String(200), nullable=False)
    CountryCode: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)

    # Relationships
    cities: Mapped[List["City"]] = relationship(
        "City", back_populates="country", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Country(CountryID={self.CountryID}, CountryName='{self.CountryName}')>"


class City(Base):
    """Geographic cities, linked to countries."""
    __tablename__ = "cities"

    CityID: Mapped[int] = mapped_column(Integer, primary_key=True)
    CityName: Mapped[str] = mapped_column(String(200), nullable=False)
    Zipcode: Mapped[str] = mapped_column(String(20), nullable=False)
    CountryID: Mapped[int] = mapped_column(
        Integer, ForeignKey("countries.CountryID", ondelete="NO ACTION"), nullable=False, index=True
    )

    # Relationships
    country: Mapped["Country"] = relationship("Country", back_populates="cities")
    employees: Mapped[List["Employee"]] = relationship(
        "Employee", back_populates="city", passive_deletes=True
    )
    customers: Mapped[List["Customer"]] = relationship(
        "Customer", back_populates="city", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<City(CityID={self.CityID}, CityName='{self.CityName}')>"


class Product(Base):
    """Product catalog with category linkage."""
    __tablename__ = "products"

    ProductID: Mapped[int] = mapped_column(Integer, primary_key=True)
    ProductName: Mapped[str] = mapped_column(String(300), nullable=False)
    Price: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    CategoryID: Mapped[int] = mapped_column(
        Integer, ForeignKey("categories.CategoryID", ondelete="NO ACTION"), nullable=False, index=True
    )
    Class: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    ModifyDate: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    Resistant: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    IsAllergic: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    VitalityDays: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)

    # Relationships
    category: Mapped["Category"] = relationship("Category", back_populates="products")
    sales: Mapped[List["Sale"]] = relationship(
        "Sale", back_populates="product", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Product(ProductID={self.ProductID}, ProductName='{self.ProductName}', Price={self.Price})>"


class Employee(Base):
    """Employee / sales person records."""
    __tablename__ = "employees"

    EmployeeID: Mapped[int] = mapped_column(Integer, primary_key=True)
    FirstName: Mapped[str] = mapped_column(String(100), nullable=False)
    MiddleInitial: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    LastName: Mapped[str] = mapped_column(String(100), nullable=False)
    BirthDate: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    Gender: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    CityID: Mapped[int] = mapped_column(
        Integer, ForeignKey("cities.CityID", ondelete="NO ACTION"), nullable=False, index=True
    )
    HireDate: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    city: Mapped["City"] = relationship("City", back_populates="employees")
    sales: Mapped[List["Sale"]] = relationship(
        "Sale", back_populates="salesperson", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Employee(EmployeeID={self.EmployeeID}, Name='{self.FirstName} {self.LastName}')>"


class Customer(Base):
    """Customer records linked to cities."""
    __tablename__ = "customers"

    CustomerID: Mapped[int] = mapped_column(Integer, primary_key=True)
    FirstName: Mapped[str] = mapped_column(String(100), nullable=False)
    MiddleInitial: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    LastName: Mapped[str] = mapped_column(String(100), nullable=False)
    CityID: Mapped[int] = mapped_column(
        Integer, ForeignKey("cities.CityID", ondelete="NO ACTION"), nullable=False, index=True
    )
    Address: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)

    # Relationships
    city: Mapped["City"] = relationship("City", back_populates="customers")
    sales: Mapped[List["Sale"]] = relationship(
        "Sale", back_populates="customer", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Customer(CustomerID={self.CustomerID}, Name='{self.FirstName} {self.LastName}')>"


class Sale(Base):
    """Fact table recording sales transactions."""
    __tablename__ = "sales"

    SalesID: Mapped[int] = mapped_column(Integer, primary_key=True)
    SalesPersonID: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.EmployeeID", ondelete="NO ACTION"), nullable=False, index=True
    )
    CustomerID: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.CustomerID", ondelete="NO ACTION"), nullable=False, index=True
    )
    ProductID: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.ProductID", ondelete="NO ACTION"), nullable=False, index=True
    )
    Quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    Discount: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    TotalPrice: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    SalesDate: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)
    TransactionNumber: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Relationships
    salesperson: Mapped["Employee"] = relationship("Employee", back_populates="sales")
    customer: Mapped["Customer"] = relationship("Customer", back_populates="sales")
    product: Mapped["Product"] = relationship("Product", back_populates="sales")

    def __repr__(self) -> str:
        return (
            f"<Sale(SalesID={self.SalesID}, SalesPersonID={self.SalesPersonID}, "
            f"CustomerID={self.CustomerID}, TotalPrice={self.TotalPrice})>"
        )
