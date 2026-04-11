from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Literal


# ---------------------------------------------------------------------------
# Shipment records
# ---------------------------------------------------------------------------

ShipmentStatus = Literal[
    "Pending",
    "In Transit",
    "At Port",
    "Customs Hold",
    "Out for Delivery",
    "Delivered",
    "Delayed",
]


@dataclass
class Shipment:
    tracking_id: str
    po_number: str
    origin: str
    destination: str
    carrier: str
    status: ShipmentStatus
    eta: str  # ISO date string
    weight_kg: float
    commodity: str
    customer: str
    delay_reason: str | None = None
    customs_notes: str | None = None


SHIPMENTS: dict[str, Shipment] = {
    "SHP-1001": Shipment(
        tracking_id="SHP-1001",
        po_number="PO-88421",
        origin="Shanghai, CN",
        destination="Los Angeles, US",
        carrier="Maersk",
        status="In Transit",
        eta="2026-04-18",
        weight_kg=4200,
        commodity="Electronic Components",
        customer="Nexus Corp",
    ),
    "SHP-1002": Shipment(
        tracking_id="SHP-1002",
        po_number="PO-88500",
        origin="Rotterdam, NL",
        destination="New York, US",
        carrier="MSC",
        status="Customs Hold",
        eta="2026-04-22",
        weight_kg=9800,
        commodity="Automotive Parts",
        customer="Delta Motors",
        customs_notes="HS code mismatch on line items 3 and 7 — broker engaged.",
    ),
    "SHP-1003": Shipment(
        tracking_id="SHP-1003",
        po_number="PO-87999",
        origin="Mumbai, IN",
        destination="Chicago, US",
        carrier="Evergreen",
        status="Delayed",
        eta="2026-04-30",
        weight_kg=3100,
        commodity="Textile Goods",
        customer="Luxe Fashion",
        delay_reason="Port congestion at Nhava Sheva — vessel missed cut-off.",
    ),
    "SHP-1004": Shipment(
        tracking_id="SHP-1004",
        po_number="PO-89012",
        origin="Hamburg, DE",
        destination="Houston, US",
        carrier="Hapag-Lloyd",
        status="Out for Delivery",
        eta="2026-04-12",
        weight_kg=6700,
        commodity="Industrial Machinery",
        customer="Apex Manufacturing",
    ),
    "SHP-1005": Shipment(
        tracking_id="SHP-1005",
        po_number="PO-89100",
        origin="Shenzhen, CN",
        destination="Seattle, US",
        carrier="COSCO",
        status="At Port",
        eta="2026-04-14",
        weight_kg=2500,
        commodity="Consumer Electronics",
        customer="TechBridge Inc",
    ),
}


def get_shipment(identifier: str) -> Shipment | None:
    """Look up by tracking ID or PO number (case-insensitive)."""
    identifier = identifier.strip().upper()
    if identifier in SHIPMENTS:
        return SHIPMENTS[identifier]
    for s in SHIPMENTS.values():
        if s.po_number.upper() == identifier:
            return s
    return None


# ---------------------------------------------------------------------------
# Vendor / supplier catalog
# ---------------------------------------------------------------------------


@dataclass
class VendorProduct:
    sku: str
    description: str
    list_price: float  # USD per unit
    floor_price: float  # minimum we'll accept during negotiation
    moq: int  # minimum order quantity
    lead_time_days: int


@dataclass
class Vendor:
    vendor_id: str
    name: str
    contact: str
    country: str
    reliability_score: float  # 0–1
    products: dict[str, VendorProduct] = field(default_factory=dict)


VENDORS: dict[str, Vendor] = {
    "VND-ACME": Vendor(
        vendor_id="VND-ACME",
        name="ACME Supply Co",
        contact="procurement@acmesupply.example",
        country="USA",
        reliability_score=0.92,
        products={
            "SKU-A100": VendorProduct(
                "SKU-A100", "Industrial Bolts M12 (box/500)", 45.00, 36.00, 100, 7
            ),
            "SKU-A200": VendorProduct(
                "SKU-A200", "Steel Cable 6mm 100m reel", 180.00, 145.00, 50, 10
            ),
        },
    ),
    "VND-GLOBEX": Vendor(
        vendor_id="VND-GLOBEX",
        name="Globex Materials",
        contact="sales@globexmaterials.example",
        country="Germany",
        reliability_score=0.88,
        products={
            "SKU-G300": VendorProduct(
                "SKU-G300", "Aluminium Sheet 2mm 1x2m", 95.00, 78.00, 200, 14
            ),
            "SKU-G400": VendorProduct(
                "SKU-G400", "Precision Bearing 6205-2RS", 12.50, 9.50, 500, 21
            ),
        },
    ),
    "VND-APEX": Vendor(
        vendor_id="VND-APEX",
        name="Apex Industrial",
        contact="rfq@apexind.example",
        country="China",
        reliability_score=0.79,
        products={
            "SKU-AP500": VendorProduct(
                "SKU-AP500", "Hydraulic Cylinder 80mm", 220.00, 175.00, 20, 30
            ),
            "SKU-AP600": VendorProduct(
                "SKU-AP600", 'Pneumatic Valve 1/4"', 38.00, 30.00, 100, 18
            ),
        },
    ),
}


def get_vendor(vendor_id: str) -> Vendor | None:
    return VENDORS.get(vendor_id.strip().upper())


def get_product_for_vendor(vendor_id: str, sku: str) -> VendorProduct | None:
    vendor = get_vendor(vendor_id)
    if vendor:
        return vendor.products.get(sku.strip().upper())
    return None


# ---------------------------------------------------------------------------
# Sales / regional metrics
# ---------------------------------------------------------------------------


@dataclass
class RegionMetrics:
    region: str
    open_shipments: int
    delayed: int
    on_time_rate: float  # 0–1
    revenue_at_risk_usd: float
    top_issue: str
    recommended_action: str


REGION_METRICS: dict[str, RegionMetrics] = {
    "EAST": RegionMetrics(
        region="East Coast",
        open_shipments=18,
        delayed=3,
        on_time_rate=0.83,
        revenue_at_risk_usd=142_000,
        top_issue="Customs holds at NY port due to new FDA documentation requirements.",
        recommended_action="Engage customs broker proactively for all food/pharma shipments; pre-file ISF 72h before vessel departure.",
    ),
    "WEST": RegionMetrics(
        region="West Coast",
        open_shipments=24,
        delayed=5,
        on_time_rate=0.79,
        revenue_at_risk_usd=310_000,
        top_issue="LA/LB port congestion — average dwell time up 40% this week.",
        recommended_action="Re-route high-value cargo via Seattle POE; arrange inland chassis pool pre-booking.",
    ),
    "CENTRAL": RegionMetrics(
        region="Central",
        open_shipments=11,
        delayed=1,
        on_time_rate=0.91,
        revenue_at_risk_usd=28_000,
        top_issue="Single delayed shipment (SHP-1003) due to origin port congestion.",
        recommended_action="Customer notification sent; alternative air freight quote being prepared.",
    ),
    "INTL": RegionMetrics(
        region="International",
        open_shipments=31,
        delayed=7,
        on_time_rate=0.77,
        revenue_at_risk_usd=520_000,
        top_issue="Red Sea re-routing adding 12–18 days on Asia-Europe lanes.",
        recommended_action="Update all ETAs for affected lanes; offer spot rate lock-in to key accounts.",
    ),
}


def get_region_metrics(region: str) -> RegionMetrics | None:
    return REGION_METRICS.get(region.strip().upper())


def get_all_region_summary() -> list[RegionMetrics]:
    return list(REGION_METRICS.values())


# ---------------------------------------------------------------------------
# Inquiry ticket store (in-memory for POC)
# ---------------------------------------------------------------------------


@dataclass
class InquiryTicket:
    ticket_id: str
    caller_name: str
    company: str
    inquiry_type: str
    details: str
    priority: str
    created_at: str


_ticket_store: list[InquiryTicket] = []


def create_inquiry_ticket(
    caller_name: str,
    company: str,
    inquiry_type: str,
    details: str,
    priority: str = "Normal",
) -> InquiryTicket:
    ticket = InquiryTicket(
        ticket_id=f"TKT-{str(uuid.uuid4())[:8].upper()}",
        caller_name=caller_name,
        company=company,
        inquiry_type=inquiry_type,
        details=details,
        priority=priority,
        created_at=str(date.today()),
    )
    _ticket_store.append(ticket)
    return ticket
