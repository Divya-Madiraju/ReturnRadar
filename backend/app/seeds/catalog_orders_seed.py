"""Deterministic synthetic dataset generator for RBAC users, catalog, customers, and orders.

All generated business records are explicitly flagged as synthetic test/demo data
(`is_synthetic=True` and `SYNTHETIC_TEST_DATA` notes).
"""

import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rbac import ensure_default_roles_and_permissions
from app.core.security import hash_password
from app.models.auth import User
from app.models.catalog import Brand, Inventory, Product, ProductCategory, Supplier, Warehouse
from app.models.operations import ReturnPolicy
from app.models.orders import Customer, Order, OrderItem
from app.services.reason_taxonomy_service import ensure_default_return_reasons

DEMO_ACCOUNTS: list[tuple[str, str, str, str, str]] = [
    ("admin@returnradar.io", "Elena Vance", "admin", "Platform Ops", "AdminPass#2026"),
    (
        "manager@returnradar.io",
        "Marcus Sterling",
        "return_manager",
        "Returns Ops",
        "ManagerPass#2026",
    ),
    ("analyst@returnradar.io", "Priya Nair", "analyst", "BI & ML", "AnalystPass#2026"),
    ("finance@returnradar.io", "David Chen", "finance_analyst", "Finance", "FinancePass#2026"),
    (
        "inspector@returnradar.io",
        "Hannah Brooks",
        "qc_inspector",
        "Quality Control",
        "InspectPass#2026",
    ),
    (
        "logistics@returnradar.io",
        "Carlos Mendez",
        "logistics_coordinator",
        "Reverse Logistics",
        "LogisticsPass#2026",
    ),
    (
        "risk@returnradar.io",
        "Nadia Al-Mansoor",
        "risk_investigator",
        "Trust & Risk",
        "RiskPass#2026",
    ),
]

CATEGORIES_SPEC = [
    ("Apparel", "apparel", 30),
    ("Footwear", "footwear", 30),
    ("Consumer Electronics", "consumer-electronics", 15),
    ("Home & Kitchen", "home-kitchen", 30),
    ("Beauty & Care", "beauty-care", 14),
    ("Accessories", "accessories", 30),
]

BRANDS_SPEC = [
    ("NorthWear", "northwear", "USA", "premium"),
    ("StrideLab", "stridelab", "Germany", "premium"),
    ("VoltTech", "volttech", "Japan", "standard"),
    ("HearthCraft", "hearthcraft", "USA", "standard"),
    ("PureGlow", "pureglow", "France", "premium"),
    ("UrbanEdge", "urbanedge", "UK", "value"),
]

SUPPLIERS_SPEC = [
    ("SUP-APEX", "Apex Precision Mfg", "North America", 5, Decimal("95.50")),
    ("SUP-NORD", "Nordic Loom Textiles", "Europe", 9, Decimal("88.00")),
    ("SUP-KINETIC", "Kinetic MicroElectronics", "Asia-Pacific", 14, Decimal("71.20")),
    ("SUP-VERDANT", "Verdant Glass & Ceramic", "North America", 8, Decimal("79.40")),
    ("SUP-SOLARIS", "Solaris Footwear Works", "Europe", 11, Decimal("84.60")),
    ("SUP-ORBIT", "Orbit Packaging & Goods", "North America", 6, Decimal("91.00")),
]

WAREHOUSES_SPEC = [
    ("WH-NE", "Newark Reverse Hub", "Newark", "Northeast", 25000),
    ("WH-MW", "Chicago Central Hub", "Chicago", "Midwest", 30000),
    ("WH-W", "Reno Fulfillment Center", "Reno", "West", 22000),
    ("WH-S", "Dallas Returns Depot", "Dallas", "South", 20000),
]

PRODUCTS_SPEC = [
    # (sku, name, cat_slug, brand_slug, sup_code, batch, price, cost, rating, desc_acc, has_chart)
    (
        "NW-JKT-01",
        "Alpine Weatherproof Jacket",
        "apparel",
        "northwear",
        "SUP-NORD",
        "B-APP-26Q3",
        "168.00",
        "62.00",
        "4.3",
        "0.78",
        False,
    ),
    (
        "NW-DRS-02",
        "Merino Tailored Midi Dress",
        "apparel",
        "northwear",
        "SUP-NORD",
        "B-APP-26Q4",
        "134.00",
        "45.00",
        "4.0",
        "0.74",
        False,
    ),
    (
        "UE-DNM-03",
        "Slim Selvedge Denim Jeans",
        "apparel",
        "urbanedge",
        "SUP-NORD",
        "B-APP-26Q4",
        "88.00",
        "29.00",
        "3.9",
        "0.76",
        True,
    ),
    (
        "UE-HDY-04",
        "Heavyweight Fleece Hoodie",
        "apparel",
        "urbanedge",
        "SUP-APEX",
        "B-APP-26Q4",
        "74.00",
        "24.00",
        "4.6",
        "0.94",
        True,
    ),
    (
        "NW-SWT-05",
        "Cashmere Crewneck Sweater",
        "apparel",
        "northwear",
        "SUP-APEX",
        "B-APP-26Q4",
        "195.00",
        "72.00",
        "4.7",
        "0.95",
        True,
    ),
    (
        "SL-RUN-06",
        "Velocity Carbon Runner",
        "footwear",
        "stridelab",
        "SUP-SOLARIS",
        "B-FTW-26Q4",
        "155.00",
        "52.00",
        "4.1",
        "0.80",
        False,
    ),
    (
        "SL-TRL-07",
        "Summit Gore Trail Boot",
        "footwear",
        "stridelab",
        "SUP-SOLARIS",
        "B-FTW-26Q4",
        "185.00",
        "68.00",
        "4.5",
        "0.91",
        True,
    ),
    (
        "UE-SNK-08",
        "Metro Canvas Sneaker",
        "footwear",
        "urbanedge",
        "SUP-SOLARIS",
        "B-FTW-26Q3",
        "79.00",
        "25.00",
        "3.8",
        "0.79",
        False,
    ),
    (
        "SL-LOF-09",
        "Heritage Suede Loafer",
        "footwear",
        "stridelab",
        "SUP-APEX",
        "B-FTW-26Q4",
        "145.00",
        "54.00",
        "4.6",
        "0.93",
        True,
    ),
    (
        "UE-SND-10",
        "Cork Footbed Recovery Sandal",
        "footwear",
        "urbanedge",
        "SUP-APEX",
        "B-FTW-26Q4",
        "58.00",
        "18.00",
        "4.5",
        "0.92",
        True,
    ),
    (
        "VT-ANC-11",
        "VoltTech ANC Studio Headphones",
        "consumer-electronics",
        "volttech",
        "SUP-KINETIC",
        "B-EL-DEFECT9",
        "249.00",
        "88.00",
        "3.5",
        "0.82",
        True,
    ),
    (
        "VT-HUB-12",
        "USB-C 10-in-1 Pro Dock",
        "consumer-electronics",
        "volttech",
        "SUP-KINETIC",
        "B-EL-DEFECT9",
        "119.00",
        "38.00",
        "3.6",
        "0.68",
        True,
    ),
    (
        "VT-CAM-13",
        "4K Smart Home Security Cam",
        "consumer-electronics",
        "volttech",
        "SUP-KINETIC",
        "B-EL-26Q3",
        "139.00",
        "46.00",
        "3.9",
        "0.84",
        True,
    ),
    (
        "VT-SSD-14",
        "NVMe Pocket Drive 2TB",
        "consumer-electronics",
        "volttech",
        "SUP-APEX",
        "B-EL-26Q4",
        "179.00",
        "76.00",
        "4.8",
        "0.96",
        True,
    ),
    (
        "VT-KEY-15",
        "Low-Profile Mechanical Keyboard",
        "consumer-electronics",
        "volttech",
        "SUP-APEX",
        "B-EL-26Q4",
        "149.00",
        "54.00",
        "4.7",
        "0.95",
        True,
    ),
    (
        "HC-GLS-16",
        "Borosilicate Carafe & Glass Set",
        "home-kitchen",
        "hearthcraft",
        "SUP-VERDANT",
        "B-HM-FRAG1",
        "68.00",
        "21.00",
        "3.8",
        "0.86",
        True,
    ),
    (
        "HC-ESP-17",
        "Artisan Ceramic Espresso Duo",
        "home-kitchen",
        "hearthcraft",
        "SUP-VERDANT",
        "B-HM-FRAG1",
        "54.00",
        "16.00",
        "4.0",
        "0.88",
        True,
    ),
    (
        "HC-PAN-18",
        "Tri-Ply Stainless Skillet 12in",
        "home-kitchen",
        "hearthcraft",
        "SUP-APEX",
        "B-HM-26Q4",
        "128.00",
        "44.00",
        "4.8",
        "0.96",
        True,
    ),
    (
        "HC-BLD-19",
        "High-Torque Countertop Blender",
        "home-kitchen",
        "hearthcraft",
        "SUP-KINETIC",
        "B-HM-26Q4",
        "199.00",
        "72.00",
        "3.7",
        "0.83",
        True,
    ),
    (
        "HC-KNV-20",
        "Forged Chef Knife 8in",
        "home-kitchen",
        "hearthcraft",
        "SUP-APEX",
        "B-HM-26Q4",
        "112.00",
        "39.00",
        "4.8",
        "0.97",
        True,
    ),
    (
        "PG-SRM-21",
        "Botanical Vitamin C Serum",
        "beauty-care",
        "pureglow",
        "SUP-VERDANT",
        "B-BT-26Q4",
        "64.00",
        "14.00",
        "4.2",
        "0.85",
        True,
    ),
    (
        "PG-CRM-22",
        "Barrier Repair Night Cream",
        "beauty-care",
        "pureglow",
        "SUP-ORBIT",
        "B-BT-26Q4",
        "52.00",
        "12.00",
        "4.6",
        "0.93",
        True,
    ),
    (
        "PG-CLN-23",
        "Micellar Gel Cleanser 250ml",
        "beauty-care",
        "pureglow",
        "SUP-ORBIT",
        "B-BT-26Q4",
        "34.00",
        "8.00",
        "4.5",
        "0.92",
        True,
    ),
    (
        "PG-OIL-24",
        "Cold-Pressed Rosehip Oil",
        "beauty-care",
        "pureglow",
        "SUP-VERDANT",
        "B-BT-26Q3",
        "48.00",
        "11.00",
        "4.1",
        "0.87",
        True,
    ),
    (
        "UE-BAG-25",
        "Commuter Rolltop Backpack",
        "accessories",
        "urbanedge",
        "SUP-ORBIT",
        "B-AC-26Q4",
        "105.00",
        "34.00",
        "4.4",
        "0.90",
        True,
    ),
    (
        "UE-BLT-26",
        "Full-Grain Reversible Belt",
        "accessories",
        "urbanedge",
        "SUP-NORD",
        "B-AC-26Q4",
        "49.00",
        "15.00",
        "4.2",
        "0.84",
        False,
    ),
    (
        "UE-WLT-27",
        "RFID Slim Leather Wallet",
        "accessories",
        "urbanedge",
        "SUP-ORBIT",
        "B-AC-26Q4",
        "44.00",
        "12.00",
        "4.6",
        "0.94",
        True,
    ),
    (
        "NW-GLV-28",
        "Touchscreen Merino Gloves",
        "accessories",
        "northwear",
        "SUP-NORD",
        "B-AC-26Q4",
        "42.00",
        "14.00",
        "4.1",
        "0.85",
        True,
    ),
    (
        "VT-CHG-29",
        "GaN 100W Travel Adapter",
        "accessories",
        "volttech",
        "SUP-APEX",
        "B-AC-26Q4",
        "69.00",
        "23.00",
        "4.7",
        "0.95",
        True,
    ),
    (
        "HC-THR-30",
        "Insulated Steel Flask 32oz",
        "accessories",
        "hearthcraft",
        "SUP-ORBIT",
        "B-AC-26Q4",
        "38.00",
        "11.00",
        "4.7",
        "0.96",
        True,
    ),
]


def seed_users_and_policies(db: Session) -> dict[str, User]:
    """Seed RBAC roles, permissions, demo operator accounts, return reasons, and base policies."""
    roles = ensure_default_roles_and_permissions(db)
    ensure_default_return_reasons(db)

    users: dict[str, User] = {}
    for email, full_name, role_name, dept, pwd in DEMO_ACCOUNTS:
        existing = db.scalar(select(User).where(User.email == email))
        if existing is None:
            existing = User(
                email=email,
                full_name=full_name,
                password_hash=hash_password(pwd),
                role_id=roles[role_name].id,
                department=dept,
                is_active=True,
            )
            db.add(existing)
            db.flush()
        users[role_name] = existing

    if db.scalar(select(ReturnPolicy).where(ReturnPolicy.name == "Global Standard 30-Day")) is None:
        db.add(
            ReturnPolicy(
                name="Global Standard 30-Day",
                scope="global",
                return_window_days=30,
                allow_refund=True,
                allow_exchange=True,
                allow_replacement=True,
                restocking_fee_pct=Decimal("0.00"),
                required_condition="original_packaging",
                active_version=1,
                is_active=True,
            )
        )
    db.commit()
    return users


def seed_catalog_and_warehouses(db: Session) -> dict[str, object]:
    """Idempotently seed categories, brands, suppliers, warehouses, SKUs, and inventory."""
    categories: dict[str, ProductCategory] = {}
    for name, slug, win_days in CATEGORIES_SPEC:
        cat = db.scalar(select(ProductCategory).where(ProductCategory.slug == slug))
        if cat is None:
            cat = ProductCategory(
                name=name,
                slug=slug,
                default_return_window_days=win_days,
                description=f"{get_settings().synthetic_data_label}: {name} catalog category",
            )
            db.add(cat)
            db.flush()
        categories[slug] = cat

    brands: dict[str, Brand] = {}
    for name, slug, country, tier in BRANDS_SPEC:
        brand = db.scalar(select(Brand).where(Brand.slug == slug))
        if brand is None:
            brand = Brand(name=name, slug=slug, country=country, quality_tier=tier)
            db.add(brand)
            db.flush()
        brands[slug] = brand

    suppliers: dict[str, Supplier] = {}
    for code, name, region, lead_days, reliability in SUPPLIERS_SPEC:
        sup = db.scalar(select(Supplier).where(Supplier.code == code))
        if sup is None:
            sup = Supplier(
                code=code,
                name=name,
                contact_email=f"quality@{code.lower()}.example.com",
                region=region,
                lead_time_days=lead_days,
                reliability_score=reliability,
                notes=get_settings().synthetic_data_label,
            )
            db.add(sup)
            db.flush()
        suppliers[code] = sup

    warehouses: list[Warehouse] = []
    for code, name, city, region, cap in WAREHOUSES_SPEC:
        wh = db.scalar(select(Warehouse).where(Warehouse.code == code))
        if wh is None:
            wh = Warehouse(code=code, name=name, city=city, region=region, capacity_units=cap)
            db.add(wh)
            db.flush()
        warehouses.append(wh)

    products: list[Product] = []
    rng = random.Random(20261230)
    for (
        sku,
        name,
        cat_slug,
        brand_slug,
        sup_code,
        batch,
        price,
        cost,
        rating,
        desc_acc,
        has_chart,
    ) in PRODUCTS_SPEC:
        prod = db.scalar(select(Product).where(Product.sku == sku))
        if prod is None:
            prod = Product(
                sku=sku,
                name=name,
                category_id=categories[cat_slug].id,
                brand_id=brands[brand_slug].id,
                supplier_id=suppliers[sup_code].id,
                batch_code=batch,
                unit_price=Decimal(price),
                unit_cost=Decimal(cost),
                average_rating=Decimal(rating),
                rating_count=rng.randint(35, 420),
                weight_kg=Decimal(f"{rng.uniform(0.25, 3.8):.3f}"),
                description_accuracy_score=Decimal(desc_acc),
                has_sizing_chart=has_chart,
                is_returnable=True,
                launch_date=(datetime.now(UTC) - timedelta(days=rng.randint(45, 540))).date(),
                description=f"[{get_settings().synthetic_data_label}] Synthetic product record",
            )
            db.add(prod)
            db.flush()
            for wh in warehouses:
                db.add(
                    Inventory(
                        product_id=prod.id,
                        warehouse_id=wh.id,
                        available_qty=rng.randint(60, 400),
                        reserved_qty=rng.randint(2, 25),
                        quarantine_qty=rng.randint(0, 6),
                        damaged_qty=rng.randint(0, 4),
                        last_restocked_at=datetime.now(UTC) - timedelta(days=rng.randint(1, 20)),
                    )
                )
        products.append(prod)

    db.commit()
    return {
        "categories": categories,
        "brands": brands,
        "suppliers": suppliers,
        "warehouses": warehouses,
        "products": products,
    }


def seed_customers_and_orders(
    db: Session,
    *,
    products: list[Product],
    warehouses: list[Warehouse],
    num_customers: int = 160,
    num_orders: int = 750,
    days_back: int = 180,
) -> tuple[list[Customer], list[Order]]:
    """Generate realistic multi-month synthetic customers and orders."""
    existing_orders = db.scalars(select(Order).where(Order.is_synthetic.is_(True))).all()
    if len(existing_orders) >= num_orders:
        existing_custs = db.scalars(select(Customer).where(Customer.is_synthetic.is_(True))).all()
        return list(existing_custs), list(existing_orders)

    rng = random.Random(20261231)
    first_names = [
        "Liam",
        "Olivia",
        "Noah",
        "Emma",
        "Ava",
        "Ethan",
        "Sophia",
        "Mason",
        "Isabella",
        "Lucas",
        "Mia",
        "Logan",
        "Amelia",
        "James",
        "Harper",
        "Benjamin",
    ]
    last_names = [
        "Carter",
        "Patel",
        "Kim",
        "Rivera",
        "Nguyen",
        "Bennett",
        "Walker",
        "Rossi",
        "Brooks",
        "Hayes",
        "Singh",
        "Foster",
        "Reed",
        "Morales",
        "Chen",
        "Diaz",
    ]
    regions = ["Northeast", "Midwest", "West", "South"]
    channels = ["web_store", "mobile_app", "marketplace", "retail_pos"]
    carriers = ["FastShip", "MetroCourier", "PrimeParcel", "EcoFreight"]
    sizes = ["XS", "S", "M", "L", "XL"]
    colors = ["Black", "Navy", "Slate", "Sand", "Forest"]

    customers: list[Customer] = []
    for i in range(num_customers):
        ref = f"SYN-CUST-{i + 1:04d}"
        cust = db.scalar(select(Customer).where(Customer.external_ref == ref))
        if cust is None:
            fn = first_names[i % len(first_names)]
            ln = last_names[(i * 7) % len(last_names)]
            if i < 12:
                segment = "frequent_returner"
            elif i < 42:
                segment = "vip"
            elif i > 130:
                segment = "new"
            else:
                segment = "regular"
            cust = Customer(
                external_ref=ref,
                email=f"synthetic.{fn.lower()}.{ln.lower()}.{i + 1}@synthetic.returnradar.test",
                full_name=f"{fn} {ln}",
                phone=f"+1-555-{100 + (i % 899):03d}-{1000 + (i * 13) % 8999:04d}",
                region=regions[i % len(regions)],
                segment=segment,
                acquisition_channel=rng.choice(["organic", "paid_social", "referral", "email"]),
                lifetime_value=Decimal("0.00"),
                account_age_days=rng.randint(12, 950) if segment != "new" else rng.randint(2, 45),
                is_synthetic=True,
            )
            db.add(cust)
            db.flush()
        customers.append(cust)

    now = datetime.now(UTC)
    orders: list[Order] = []
    for idx in range(num_orders):
        order_num = f"SYN-ORD-{idx + 1:05d}"
        existing = db.scalar(select(Order).where(Order.order_number == order_num))
        if existing is not None:
            orders.append(existing)
            continue

        # Weight recent 45 days slightly higher to model festival/holiday surge
        day_offset = int(rng.triangular(0, days_back, 18))
        order_dt = now - timedelta(days=day_offset, hours=rng.randint(0, 23))
        carrier = rng.choice(carriers)
        base_transit = 5 if carrier == "EcoFreight" else rng.randint(1, 4)
        delivery_days = base_transit + (2 if rng.random() < 0.14 else 0)
        shipped_dt = order_dt + timedelta(hours=rng.randint(4, 28))
        delivered_dt = order_dt + timedelta(days=delivery_days)

        cust = customers[idx % len(customers)] if idx < len(customers) else rng.choice(customers)
        wh = rng.choice(warehouses)
        line_count = 1 if rng.random() < 0.72 else 2
        chosen_products = rng.sample(products, k=line_count)

        order_items: list[OrderItem] = []
        total_amt = Decimal("0.00")
        total_disc = Decimal("0.00")
        for prod in chosen_products:
            qty = 1 if rng.random() < 0.84 else 2
            disc = (
                (prod.unit_price * Decimal("0.10")).quantize(Decimal("0.01"))
                if rng.random() < 0.2
                else Decimal("0.00")
            )
            line_total = max(Decimal("0.00"), prod.unit_price * qty - disc)
            total_amt += line_total
            total_disc += disc
            order_items.append(
                OrderItem(
                    product_id=prod.id,
                    quantity=qty,
                    unit_price=prod.unit_price,
                    discount_amount=disc,
                    line_total=line_total,
                    size_ordered=rng.choice(sizes),
                    color_ordered=rng.choice(colors),
                )
            )

        order = Order(
            order_number=order_num,
            customer_id=cust.id,
            warehouse_id=wh.id,
            sales_channel=rng.choice(channels),
            shipping_carrier=carrier,
            order_date=order_dt,
            shipped_at=shipped_dt,
            delivered_at=delivered_dt,
            delivery_duration_days=delivery_days,
            total_amount=total_amt,
            discount_amount=total_disc,
            shipping_cost=Decimal(f"{rng.uniform(4.95, 14.50):.2f}"),
            status="delivered",
            payment_method=rng.choice(["card", "apple_pay", "paypal", "klarna"]),
            is_synthetic=True,
            items=order_items,
        )
        cust.lifetime_value = Decimal(cust.lifetime_value) + total_amt
        db.add(order)
        orders.append(order)

    db.commit()
    return customers, orders
