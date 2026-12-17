import json
from pathlib import Path
from typing import Any, Dict
from sqlalchemy.orm import Session

from app.config import DATA_DIR
from app.models.db_models import (
    BOMItem,
    EmployeeRoster,
    EmployeeShift,
    FactorySettingsRecord,
    InventoryItem,
    MachineConfig,
    Product,
    ProductionLine,
    ProductionOrderRecord,
    Supplier,
    User,
)
from app.services.auth_service import hash_password


def load_json_file(relative_path: str) -> Dict[str, Any]:
    path = DATA_DIR / relative_path
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def seed_initial_database(db: Session, *, demo: bool = True) -> None:
    # Seed demo users if none exist; also ensure client demo user exists
    existing_emails = {u.email for u in db.query(User).all()}
    demo_users = [
        ("client@mx1-factory.local", "Client Plant Manager", "client", "MX1Client!2026"),
        ("operator@mx1-factory.local", "Plant Control Operator", "operator", "MX1Control!2026"),
        ("admin@mx1-factory.local", "Factory Operations Director", "admin", "MX1Admin!2026"),
    ]
    for email, full_name, role, pwd in (demo_users if demo else []):
        if email not in existing_emails:
            db.add(
                User(
                    email=email,
                    full_name=full_name,
                    role=role,
                    password_hash=hash_password(pwd),
                )
            )
    db.flush()

    if db.query(FactorySettingsRecord).count() == 0:
        db.add(
            FactorySettingsRecord(
                id=1,
                company_name="MX1 Precision Manufacturing" if demo else "",
                defect_hold_threshold_pct=6.0,
                initial_quality_alerts=[],
            )
        )
        db.flush()

    if db.query(ProductionLine).count() == 0:
        machines_data = load_json_file("synthetic/machines_config.json")
        for line in machines_data["lines"]:
            db.add(
                ProductionLine(
                    line_id=line["line_id"],
                    name=line["name"],
                    description=line.get("description", ""),
                )
            )
        db.flush()
        for m in machines_data["machines"]:
            db.add(MachineConfig(**m))
        db.flush()

    if db.query(Supplier).count() == 0:
        mat_data = load_json_file("synthetic/materials_suppliers.json")
        for s in mat_data["suppliers"]:
            db.add(Supplier(**s))
        db.flush()
        for mat in mat_data["materials"]:
            if not demo:
                mat["initial_stock"] = 0
            db.add(InventoryItem(**mat))
        db.flush()

    if db.query(Product).count() == 0:
        prod_data = load_json_file("synthetic/products_bom.json")
        for p in prod_data["products"]:
            prod = Product(
                product_id=p["product_id"],
                name=p["name"],
                quality_tier=p["quality_tier"],
                preferred_line=p["preferred_line"],
                alternate_line=p.get("alternate_line"),
                cycle_time_multiplier=p["cycle_time_multiplier"],
                unit_revenue=p["unit_revenue"],
                late_penalty_per_hr=p["late_penalty_per_hr"],
                scrap_cost_per_unit=p["scrap_cost_per_unit"],
                rework_cost_per_unit=p["rework_cost_per_unit"],
            )
            db.add(prod)
            db.flush()
            for b in p["bom"]:
                db.add(
                    BOMItem(
                        product_id=p["product_id"],
                        material_id=b["material_id"],
                        qty_per_unit=b["qty_per_unit"],
                    )
                )
        db.flush()

    if db.query(EmployeeShift).count() == 0:
        roster_data = load_json_file("synthetic/employee_rosters.json")
        for sh in roster_data["shifts"]:
            db.add(EmployeeShift(**sh))
        db.flush()
        for emp in roster_data["employees"]:
            db.add(EmployeeRoster(**emp))
        db.flush()

    if demo and db.query(ProductionOrderRecord).count() == 0:
        order_data = load_json_file("synthetic/orders.json")
        for o in order_data["orders"]:
            db.add(ProductionOrderRecord(**o))
        db.flush()

    db.commit()
