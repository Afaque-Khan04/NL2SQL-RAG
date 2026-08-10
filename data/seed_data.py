"""
Seed Script: Populates synthetic data into SQL Server (regions, categories, products, sales)
using Faker and syncs product descriptions into Chroma vector store.
"""

import random
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
import sys

# Add project root directory to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

# pyrefly: ignore [missing-import]
from faker import Faker
# pyrefly: ignore [missing-import]
from sqlalchemy import create_engine
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import sessionmaker

from config import settings
from db.models import Base, Region, Category, Product, Sale

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seed_data")

fake = Faker()

REGIONS = ["Northern Region", "Southern Region", "Eastern Region", "Western Region", "Central Region"]
CATEGORIES = ["Electronics", "Office Supplies", "Furniture", "Apparel", "Hardware"]

PRODUCT_TEMPLATES = {
    "Electronics": [
        ("Ultra-Noise Canceling Wireless Headphones", "Premium over-ear headphones with 30-hour battery life and spatial audio."),
        ("4K Ultra HD Smart Monitor 32-inch", "High resolution display with HDR10 support and USB-C connectivity."),
        ("Ergonomic Mechanical Keyboard", "Custom tactile switches with RGB backlighting and wrist rest."),
        ("Portable Bluetooth Speaker", "Waterproof IPX7 outdoor speaker with deep bass boost.")
    ],
    "Office Supplies": [
        ("Premium Leather Executive Planner", "Refillable notebook with calendar, task lists, and pen holder."),
        ("Gel Ink Rollerball Pens (Pack of 12)", "Smooth writing 0.5mm fine tip pens with quick-dry ink."),
        ("Heavy-Duty Adjustable Hole Punch", "Steel construction capable of punching up to 30 sheets.")
    ],
    "Furniture": [
        ("Ergonomic Mesh Office Chair", "Adjustable lumbar support, 3D armrests, and breathable mesh back."),
        ("Motorized Electric Standing Desk", "Dual-motor height adjustable desk with memory presets."),
        ("Under-Desk Walking Pad Treadmill", "Compact flat treadmill with remote control for home office.")
    ],
    "Apparel": [
        ("All-Weather Waterproof Jacket", "Breathable windproof shell jacket designed for hiking and commuting."),
        ("Merino Wool Crew Neck Sweater", "Lightweight temperature-regulating sweater made of 100% merino wool.")
    ],
    "Hardware": [
        ("Smart Digital Torque Wrench", "Precision electronic wrench with LED indicator and memory storage."),
        ("Cordless Compact Drill Driver Kit", "20V brushless motor drill with two lithium-ion batteries.")
    ]
}


def seed_database():
    engine = create_engine(settings.database_url)
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        logger.info("Seeding regions...")
        region_objs = []
        for r_name in REGIONS:
            region = session.query(Region).filter_by(name=r_name).first()
            if not region:
                region = Region(name=r_name, description=f"Operations and sales in {r_name}")
                session.add(region)
            region_objs.append(region)
        session.commit()

        logger.info("Seeding categories...")
        cat_objs = {}
        for c_name in CATEGORIES:
            cat = session.query(Category).filter_by(name=c_name).first()
            if not cat:
                cat = Category(name=c_name, description=f"Products belonging to {c_name}")
                session.add(cat)
            cat_objs[c_name] = cat
        session.commit()

        logger.info("Seeding products...")
        product_objs = []
        for cat_name, items in PRODUCT_TEMPLATES.items():
            cat = cat_objs[cat_name]
            for p_name, p_desc in items:
                prod = session.query(Product).filter_by(name=p_name).first()
                if not prod:
                    price = Decimal(str(round(random.uniform(25.0, 850.0), 2)))
                    prod = Product(
                        name=p_name,
                        category_id=cat.id,
                        price=price,
                        description=p_desc
                    )
                    session.add(prod)
                product_objs.append(prod)
        session.commit()

        logger.info("Seeding sales fact table...")
        start_date = datetime.now() - timedelta(days=180)
        sales_count = 0

        for prod in product_objs:
            for _ in range(random.randint(15, 40)):
                reg = random.choice(region_objs)
                s_date = (start_date + timedelta(days=random.randint(0, 180))).date()
                qty = random.randint(1, 10)
                unit_p = prod.price
                total = Decimal(str(round(float(unit_p) * qty, 2)))

                sale = Sale(
                    product_id=prod.id,
                    region_id=reg.id,
                    sale_date=s_date,
                    quantity=qty,
                    unit_price=unit_p,
                    total_amount=total
                )
                session.add(sale)
                sales_count += 1

        session.commit()
        logger.info(f"Database seeded successfully! Created {sales_count} sale records.")

    except Exception as e:
        session.rollback()
        logger.error(f"Error seeding database: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed_database()
