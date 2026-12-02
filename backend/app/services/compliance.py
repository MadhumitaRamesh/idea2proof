from datetime import date

from sqlalchemy.orm import Session

from app.db.models import Category, ComplianceRule

VERIFIED_DATE = date(2026, 12, 2)

DEFAULT_COMPLIANCE_RULES = [
    # Applies to all categories (category_slug=None)
    {
        "category_slug": None,
        "licence_name": "Udyam MSME Registration",
        "why_needed": "Official Government of India MSME certificate required to access priority bank loans, CGTMSE guarantees, and government subsidies.",
        "where_to_apply": "Ministry of MSME — Udyam Registration Portal",
        "official_url": "https://udyamregistration.gov.in",
        "typical_cost": "Free (government portal)",
        "typical_time": "Instant to 3 working days",
        "renewal_cycle": "One-time registration (update details annually)",
        "source_url": "https://udyamregistration.gov.in",
        "last_verified_date": VERIFIED_DATE,
        "is_verified": True,
        "is_mandatory": True,
        "sort_order": 1,
    },
    {
        "category_slug": None,
        "licence_name": "GST Registration",
        "why_needed": "Required if annual goods turnover exceeds ₹40 lakh (₹20 lakh in select states) or for inter-state online/marketplace sales.",
        "where_to_apply": "Goods and Services Tax Common Portal",
        "official_url": "https://www.gst.gov.in",
        "typical_cost": "Free on official portal (optional CA fee)",
        "typical_time": "7 to 15 working days",
        "renewal_cycle": "No expiry; monthly or quarterly GST returns",
        "source_url": "https://www.gst.gov.in",
        "last_verified_date": VERIFIED_DATE,
        "is_verified": True,
        "is_mandatory": False,
        "sort_order": 2,
    },
    {
        "category_slug": None,
        "licence_name": "Legal Metrology (Packaged Commodities Rules)",
        "why_needed": "Mandatory labelling (MRP, net quantity, manufacturer address, consumer care, manufacturing date) and Packer/Importer registration for pre-packaged retail goods.",
        "where_to_apply": "Department of Consumer Affairs — Legal Metrology / State Controller",
        "official_url": "https://lm.doca.gov.in",
        "typical_cost": "Varies by state (typically ₹500 to ₹5,000)",
        "typical_time": "15 to 30 working days",
        "renewal_cycle": "As per state LM certificate (typically 1–5 years)",
        "source_url": "https://emaap.gov.in",
        "last_verified_date": VERIFIED_DATE,
        "is_verified": True,
        "is_mandatory": True,
        "sort_order": 3,
    },
    {
        "category_slug": None,
        "licence_name": "Trademark Registration (Brand & Logo)",
        "why_needed": "Protects your product name and logo nationwide; helpful before scaling retail or online marketplaces.",
        "where_to_apply": "Controller General of Patents, Designs and Trade Marks (IP India)",
        "official_url": "https://ipindia.gov.in",
        "typical_cost": "₹4,500 e-filing fee (individual/startup/MSME per class)",
        "typical_time": "Filing immediate; registration typically 6–18 months",
        "renewal_cycle": "Every 10 years",
        "source_url": "https://tmrsearch.ipindia.gov.in",
        "last_verified_date": VERIFIED_DATE,
        "is_verified": True,
        "is_mandatory": False,
        "sort_order": 4,
    },
    {
        "category_slug": None,
        "licence_name": "State Shops & Establishments / Local Municipal Trade Licence",
        "why_needed": "Local commercial premise permission required by municipal corporations or state labour departments.",
        "where_to_apply": "Respective State Labour / Municipal Portal",
        "official_url": "https://www.myscheme.gov.in",
        "typical_cost": "Varies by state and city",
        "typical_time": "7 to 30 working days",
        "renewal_cycle": "Annual or 3–5 years depending on state",
        "source_url": "https://www.myscheme.gov.in",
        "last_verified_date": None,
        "is_verified": False,
        "is_mandatory": False,
        "sort_order": 5,
    },
    # Food & Beverage
    {
        "category_slug": "food-and-beverage",
        "licence_name": "FSSAI Basic Registration / State Food Licence",
        "why_needed": "Mandatory for every food business operator in India. Basic Registration up to ₹12 lakh annual turnover; State Licence from ₹12 lakh to ₹20 crore.",
        "where_to_apply": "FSSAI FoSCoS Portal",
        "official_url": "https://foscos.fssai.gov.in",
        "typical_cost": "₹100/year (Basic) or ₹2,000–₹5,000/year (State Licence)",
        "typical_time": "7 to 30 working days",
        "renewal_cycle": "1 to 5 years (choose validity at filing)",
        "source_url": "https://www.fssai.gov.in",
        "last_verified_date": VERIFIED_DATE,
        "is_verified": True,
        "is_mandatory": True,
        "sort_order": 10,
    },
    # Bakery
    {
        "category_slug": "bakery",
        "licence_name": "FSSAI Food Registration / Bakery Manufacturing Licence",
        "why_needed": "Required for home bakers, cloud kitchens, and packaged bakery units selling to the public.",
        "where_to_apply": "FSSAI FoSCoS Portal",
        "official_url": "https://foscos.fssai.gov.in",
        "typical_cost": "₹100/year (Basic) or ₹2,000–₹5,000/year (State Licence)",
        "typical_time": "7 to 30 working days",
        "renewal_cycle": "1 to 5 years",
        "source_url": "https://www.fssai.gov.in",
        "last_verified_date": VERIFIED_DATE,
        "is_verified": True,
        "is_mandatory": True,
        "sort_order": 10,
    },
    # Cosmetics
    {
        "category_slug": "cosmetics",
        "licence_name": "CDSCO SUGAM / State Cosmetic Manufacturing Licence (Form COS-8)",
        "why_needed": "Mandatory under the Cosmetics Rules, 2020 before manufacturing or marketing skincare, soap, or beauty products in India.",
        "where_to_apply": "CDSCO SUGAM Portal & State Licensing Authority",
        "official_url": "https://cdscoonline.gov.in",
        "typical_cost": "Varies by state licensing authority & product count",
        "typical_time": "30 to 90 working days",
        "renewal_cycle": "Retention fee every 5 years (verify exact state schedule)",
        "source_url": "https://cdscoonline.gov.in",
        "last_verified_date": VERIFIED_DATE,
        "is_verified": True,
        "is_mandatory": True,
        "sort_order": 10,
    },
    # Electronics
    {
        "category_slug": "electronics",
        "licence_name": "BIS Compulsory Registration Scheme (CRS) Certification",
        "why_needed": "Required for notified electronic and IT goods sold in India to certify electrical safety through BIS-recognised labs.",
        "where_to_apply": "Bureau of Indian Standards — CRS Portal",
        "official_url": "https://www.crsbis.in/BIS",
        "typical_cost": "Lab testing + BIS filing fee (verify latest schedule on portal)",
        "typical_time": "30 to 60 working days",
        "renewal_cycle": "Every 2 years",
        "source_url": "https://www.crsbis.in/BIS",
        "last_verified_date": VERIFIED_DATE,
        "is_verified": True,
        "is_mandatory": True,
        "sort_order": 10,
    },
    # Handmade & Craft
    {
        "category_slug": "handmade-and-craft",
        "licence_name": "Artisan / GI & Packaging Disclosure Verification",
        "why_needed": "Verify Geographical Indication (GI) usage rights if referencing regional craft names, plus standard packaging disclosures.",
        "where_to_apply": "IP India Geographical Indications Registry",
        "official_url": "https://ipindia.gov.in",
        "typical_cost": "Check current official fee schedule",
        "typical_time": "Varies",
        "renewal_cycle": "Verify on official site",
        "source_url": "https://ipindia.gov.in",
        "last_verified_date": None,
        "is_verified": False,
        "is_mandatory": False,
        "sort_order": 10,
    },
]


def ensure_default_compliance_rules(db: Session) -> None:
    if db.query(ComplianceRule).count() > 0:
        return
    cats = {c.slug: c.id for c in db.query(Category).all()}
    for item in DEFAULT_COMPLIANCE_RULES:
        data = dict(item)
        slug = data.pop("category_slug")
        data["category_id"] = cats.get(slug) if slug else None
        db.add(ComplianceRule(**data))
    db.commit()
