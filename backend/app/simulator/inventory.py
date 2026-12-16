from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class PurchaseOrder:
    po_id: str
    material_id: str
    supplier_id: str
    quantity: float
    ordered_at_hr: float
    expected_arrival_hr: float
    expedited: bool = False
    total_cost: float = 0.0
    delivered: bool = False


@dataclass
class MaterialStock:
    material_id: str
    name: str
    unit: str
    on_hand: float
    reorder_level: float
    reorder_quantity: float
    unit_cost: float
    holding_cost_per_unit_hr: float
    supplier_id: str
    reserved: float = 0.0
    consumed_total: float = 0.0
    shortage_events: int = 0
    open_pos: List[PurchaseOrder] = field(default_factory=list)

    @property
    def available(self) -> float:
        return max(0.0, self.on_hand - self.reserved)

    def can_reserve(self, qty: float) -> bool:
        return qty >= 0.0 and self.available >= (qty - 1e-6)

    def reserve(self, qty: float) -> tuple[bool, str]:
        if qty < 0:
            return False, "Reservation quantity cannot be negative"
        if not self.can_reserve(qty):
            self.shortage_events += 1
            return (
                False,
                f"Insufficient available {self.material_id}: need {qty:.2f}, available {self.available:.2f}",
            )
        self.reserved += qty
        return True, "OK"

    def release_reservation(self, qty: float) -> None:
        self.reserved = max(0.0, self.reserved - qty)

    def consume_reserved(self, qty: float) -> tuple[bool, str]:
        if qty < 0:
            return False, "Consumption quantity cannot be negative"
        if self.on_hand < (qty - 1e-6):
            return False, f"Hard constraint violation prevented: {self.material_id} stock cannot go negative"
        self.on_hand = max(0.0, self.on_hand - qty)
        self.reserved = max(0.0, self.reserved - qty)
        self.consumed_total += qty
        return True, "OK"

    def receive_delivery(self, qty: float) -> None:
        if qty > 0:
            self.on_hand += qty

    def to_dict(self) -> Dict[str, Any]:
        return {
            "material_id": self.material_id,
            "name": self.name,
            "unit": self.unit,
            "on_hand": round(self.on_hand, 2),
            "reserved": round(self.reserved, 2),
            "available": round(self.available, 2),
            "reorder_level": self.reorder_level,
            "reorder_quantity": self.reorder_quantity,
            "unit_cost": self.unit_cost,
            "consumed_total": round(self.consumed_total, 2),
            "shortage_events": self.shortage_events,
            "below_reorder": self.available <= self.reorder_level,
            "open_pos": [
                {
                    "po_id": po.po_id,
                    "quantity": po.quantity,
                    "ordered_at_hr": round(po.ordered_at_hr, 2),
                    "expected_arrival_hr": round(po.expected_arrival_hr, 2),
                    "expedited": po.expedited,
                    "delivered": po.delivered,
                }
                for po in self.open_pos
                if not po.delivered
            ],
        }


class InventoryManager:
    def __init__(self, materials: Dict[str, MaterialStock], suppliers: Dict[str, Dict[str, Any]]):
        self.materials = materials
        self.suppliers = suppliers
        self.po_counter = 0
        self.total_procurement_cost = 0.0
        self.total_holding_cost = 0.0
        self.reserved_by_order: Dict[str, Dict[str, float]] = {}

    def check_bom_availability(self, bom: List[Dict[str, Any]], quantity: int) -> tuple[bool, List[str]]:
        missing = []
        for item in bom:
            mat_id = item["material_id"]
            req = item["qty_per_unit"] * quantity
            stock = self.materials.get(mat_id)
            if not stock or not stock.can_reserve(req):
                avail = stock.available if stock else 0.0
                missing.append(f"{mat_id} (need {req:.1f}, avail {avail:.1f})")
        return len(missing) == 0, missing

    def reserve_for_order(self, order_id: str, bom: List[Dict[str, Any]], quantity: int) -> tuple[bool, str]:
        if order_id in self.reserved_by_order:
            return True, "Materials already reserved for order"
        ok, missing = self.check_bom_availability(bom, quantity)
        if not ok:
            # Record shortage on missing items
            for item in bom:
                mat = self.materials.get(item["material_id"])
                if mat and not mat.can_reserve(item["qty_per_unit"] * quantity):
                    mat.shortage_events += 1
            return False, f"Insufficient raw materials for {order_id}: {', '.join(missing)}"

        reserved_map: Dict[str, float] = {}
        for item in bom:
            mat_id = item["material_id"]
            req = item["qty_per_unit"] * quantity
            self.materials[mat_id].reserve(req)
            reserved_map[mat_id] = req
        self.reserved_by_order[order_id] = reserved_map
        return True, "Materials reserved successfully"

    def consume_for_order(self, order_id: str) -> tuple[bool, str]:
        reserved_map = self.reserved_by_order.get(order_id)
        if not reserved_map:
            return False, f"No material reservation found for order {order_id}"
        for mat_id, req in reserved_map.items():
            ok, msg = self.materials[mat_id].consume_reserved(req)
            if not ok:
                return False, msg
        return True, "OK"

    def create_purchase_order(
        self, material_id: str, quantity: Optional[float], sim_time_hr: float, expedited: bool = False
    ) -> tuple[bool, str, Optional[PurchaseOrder]]:
        mat = self.materials.get(material_id)
        if not mat:
            return False, f"Unknown material {material_id}", None
        qty = float(quantity if quantity and quantity > 0 else mat.reorder_quantity)
        sup = self.suppliers[mat.supplier_id]
        lead_time = sup["expedited_lead_time_hr"] if expedited else sup["standard_lead_time_hr"]
        surcharge = sup["expedite_surcharge"] if expedited else 0.0
        cost = qty * mat.unit_cost + surcharge

        self.po_counter += 1
        po = PurchaseOrder(
            po_id=f"PO-{self.po_counter:04d}",
            material_id=material_id,
            supplier_id=mat.supplier_id,
            quantity=qty,
            ordered_at_hr=sim_time_hr,
            expected_arrival_hr=sim_time_hr + lead_time,
            expedited=expedited,
            total_cost=cost,
        )
        mat.open_pos.append(po)
        self.total_procurement_cost += cost
        return True, f"Created {po.po_id} for {qty} {mat.unit} of {material_id} (ETA +{lead_time:.1f}h)", po

    def accrue_holding_cost(self, delta_hr: float) -> None:
        if delta_hr <= 0:
            return
        for mat in self.materials.values():
            self.total_holding_cost += mat.on_hand * mat.holding_cost_per_unit_hr * delta_hr

    def total_shortage_events(self) -> int:
        return sum(m.shortage_events for m in self.materials.values())
