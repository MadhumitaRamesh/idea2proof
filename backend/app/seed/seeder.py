import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.api.v1.plans import ensure_default_plans
from app.core.security import encrypt_field, hash_password, mask_pan, sha256_hex
from app.db.models import (
    Category,
    ComplianceProgress,
    ComplianceRule,
    Document,
    DocumentReview,
    FinancialPlan,
    FounderProfile,
    FraudFlag,
    FundCheck,
    Idea,
    IdeaEvent,
    IdeaVariant,
    PanRecord,
    Partner,
    Payment,
    PitchPack,
    Plan,
    Pledge,
    PriceAnswer,
    Response,
    Subscription,
    TestPlan,
    User,
)
from app.services.compliance import ensure_default_compliance_rules
from app.services.file_storage import ensure_upload_dir
from app.services.financials import ensure_default_cost_benchmarks
from app.services.funding_readiness import compute_funding_readiness
from app.services.idea_lifecycle import ensure_default_categories
from app.services.pdf import generate_pitch_pack_pdf
from app.services.pledge_service import resolve_pledges_on_close
from app.services.rewards import (
    award_points,
    check_and_award_badges,
    ensure_default_badges_and_perks,
)
from app.services.schemes import ensure_default_schemes
from app.services.scoring import recompute_and_store_snapshot
from app.services.settings_service import ensure_default_settings
from app.services.simulator import run_risk_simulation

INDIAN_CITIES = [
    ("Chennai", "Tamil Nadu"),
    ("Bengaluru", "Karnataka"),
    ("Mumbai", "Maharashtra"),
    ("Hyderabad", "Telangana"),
    ("Pune", "Maharashtra"),
    ("Coimbatore", "Tamil Nadu"),
    ("Kochi", "Kerala"),
    ("Ahmedabad", "Gujarat"),
    ("Delhi NCR", "Delhi"),
    ("Jaipur", "Rajasthan"),
]

POSITIVE_COMMENTS = [
    "Love the clean ingredients and glass bottle packaging, I would definitely order this concentrate every month for my morning coffee.",
    "Great Nilgiri roast aroma and authentic cardamom spice notes without refined sugar, the starter bottle price feels very fair.",
    "Finally an Indian food and beverage brand focusing on honest everyday quality instead of syrupy instant mixes, excited to try it.",
    "My family prefers small batch cold brew like this, and the reusable amber glass bottle looks gift worthy too.",
    "Strong value per cup compared to cafe iced coffees and zero preservatives is a huge plus for daily drinkers.",
    "Would happily switch from my regular instant coffee if shelf life and local delivery to Chennai stay consistent.",
]

MIXED_COMMENTS = [
    "Interesting concept and pleasant styling, though the listed price feels slightly steep for a first time trial.",
    "Looks useful for office commuters, would consider buying if a smaller trial size or discount bundle exists.",
    "Nice handmade look and natural dyes, curious how well it holds up after monsoon humidity and washing.",
    "Good idea overall, maybe simplify the packaging to bring the selling price down by fifty rupees.",
]

NEGATIVE_COMMENTS = [
    "Honestly feels overpriced for a kitchen jar tracker when simple labels already solve this problem cheaply.",
    "Too complicated to charge batteries on spice jars every month, I would not buy this at this price.",
    "Interesting gadget but poor practical value for Indian kitchens with heavy steam and frequent washing.",
    "Price is way too high for what it does, hard to justify over standard steel masala boxes.",
]


def _write_demo_pdf(filename: str, label: str) -> str:
    target = ensure_upload_dir("compliance_docs") / filename
    if not target.exists():
        content = (
            f"%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
            f"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n"
            f"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] >>endobj\n"
            f"% Demo Compliance Document: {label}\n%%EOF\n"
        ).encode()
        target.write_bytes(content)
    return f"compliance_docs/{filename}"


def _get_or_create_user(
    db: Session,
    *,
    email: str,
    phone: str,
    full_name: str,
    role: str,
    pw_hash: str,
    city: str = "Chennai",
    state: str = "Tamil Nadu",
    is_demo: bool = True,
) -> User:
    u = db.query(User).filter(User.email == email).first()
    if u:
        return u
    u = User(
        email=email,
        phone=phone,
        full_name=full_name,
        password_hash=pw_hash,
        role=role,
        email_verified=True,
        phone_verified=True,
        city=city,
        state=state,
        is_demo=is_demo,
    )
    db.add(u)
    db.flush()
    return u


def _populate_synthetic_responses(
    db: Session,
    *,
    idea: Idea,
    voters: list[User],
    count: int,
    profile: str,
    rng: random.Random,
) -> int:
    """Insert `count` realistic seeded responses while idea is live."""
    existing_uids = {
        r[0] for r in db.query(Response.user_id).filter(Response.idea_id == idea.id).all()
    }
    pool = [v for v in voters if v.id not in existing_uids]
    rng.shuffle(pool)
    chosen = pool[:count]
    variants = idea.variants
    now = datetime.now(UTC)

    viewer_mult = 5 if profile == "go" else (8 if profile == "tweak" else 14)
    for k in range(max(len(chosen) * viewer_mult, 20)):
        db.add(IdeaEvent(idea_id=idea.id, device_id=f"demo-view-{idea.id}-{k}", event_type="view"))
    save_share_n = int(
        len(chosen) * (0.45 if profile == "go" else 0.18 if profile == "tweak" else 0.04)
    )
    for k in range(save_share_n):
        db.add(
            IdeaEvent(
                idea_id=idea.id,
                user_id=chosen[k % max(1, len(chosen))].id if chosen else None,
                event_type="save" if k % 2 == 0 else "share",
            )
        )

    base_p = idea.listed_price_inr
    inserted = 0
    for idx, voter in enumerate(chosen):
        if profile == "go":
            intent = rng.choices(["yes", "maybe", "no"], weights=[0.76, 0.19, 0.05])[0]
            rating = rng.choices([5, 4, 3], weights=[0.62, 0.30, 0.08])[0]
            do_pledge = rng.random() < 0.32
            comment = rng.choice(POSITIVE_COMMENTS) if idx % 2 == 0 else None
            tc = int(base_p * rng.uniform(0.45, 0.60))
            bg = int(base_p * rng.uniform(0.75, 0.92))
            ge = int(base_p * rng.uniform(1.08, 1.32))
            te = int(base_p * rng.uniform(1.36, 1.68))
            var = variants[0] if (len(variants) > 1 and rng.random() < 0.68) else variants[-1]
        elif profile == "tweak":
            intent = rng.choices(["yes", "maybe", "no"], weights=[0.38, 0.42, 0.20])[0]
            rating = rng.choices([4, 3, 2], weights=[0.35, 0.45, 0.20])[0]
            do_pledge = rng.random() < 0.11
            comment = rng.choice(MIXED_COMMENTS) if idx % 2 == 0 else None
            tc = int(base_p * rng.uniform(0.35, 0.50))
            bg = int(base_p * rng.uniform(0.60, 0.78))
            ge = int(base_p * rng.uniform(0.82, 1.04))
            te = int(base_p * rng.uniform(1.06, 1.28))
            var = rng.choice(variants)
        else:  # stop
            intent = rng.choices(["yes", "maybe", "no"], weights=[0.10, 0.22, 0.68])[0]
            rating = rng.choices([3, 2, 1], weights=[0.20, 0.40, 0.40])[0]
            do_pledge = rng.random() < 0.02
            comment = rng.choice(NEGATIVE_COMMENTS) if idx % 2 == 0 else None
            tc = int(base_p * rng.uniform(0.20, 0.32))
            bg = int(base_p * rng.uniform(0.35, 0.50))
            ge = int(base_p * rng.uniform(0.55, 0.72))
            te = int(base_p * rng.uniform(0.75, 0.92))
            var = rng.choice(variants)

        bg = max(tc, bg)
        ge = max(bg, ge)
        te = max(ge, te)

        resp = Response(
            idea_id=idea.id,
            user_id=voter.id,
            variant_id=var.id if variants else None,
            buy_intent=intent,
            rating=rating,
            comment=comment,
            is_spam=False,
            is_flagged=False,
            trust_weight=round(rng.uniform(1.0, 1.35), 2),
            device_id=f"demo-dev-{voter.id}",
            ip_hash=sha256_hex(f"10.0.{voter.id // 255}.{voter.id % 255}"),
            editable_until=now + timedelta(hours=24),
            is_demo=True,
        )
        db.add(resp)
        db.flush()

        db.add(
            PriceAnswer(
                response_id=resp.id,
                idea_id=idea.id,
                too_cheap=tc,
                bargain=bg,
                getting_expensive=ge,
                too_expensive=te,
            )
        )

        if do_pledge:
            qty = rng.randint(1, 3)
            db.add(
                Pledge(
                    idea_id=idea.id,
                    user_id=voter.id,
                    response_id=resp.id,
                    quantity=qty,
                    unit_price_inr=base_p,
                    total_inr=base_p * qty,
                    status="pledged",
                    is_demo=True,
                )
            )
        inserted += 1

    db.commit()
    return inserted


def seed_database(db: Session, *, reset_demo: bool = False, voter_count: int = 300) -> dict:
    rng = random.Random(2026)

    ensure_default_settings(db)
    ensure_default_plans(db)
    ensure_default_categories(db)
    ensure_default_badges_and_perks(db)
    ensure_default_cost_benchmarks(db)
    ensure_default_compliance_rules(db)
    ensure_default_schemes(db)

    if reset_demo:
        # Delete ONLY demo ideas and demo users cleanly, preserving any real user data
        demo_uids = [u[0] for u in db.query(User.id).filter(User.is_demo.is_(True)).all()]
        db.query(Idea).filter(Idea.is_demo.is_(True)).delete(synchronize_session=False)
        if demo_uids:
            db.query(FounderProfile).filter(FounderProfile.verified_by_id.in_(demo_uids)).update(
                {"verified_by_id": None}, synchronize_session=False
            )
            db.query(PanRecord).filter(PanRecord.reviewed_by_id.in_(demo_uids)).update(
                {"reviewed_by_id": None}, synchronize_session=False
            )
            db.query(Partner).filter(Partner.approved_by_id.in_(demo_uids)).update(
                {"approved_by_id": None}, synchronize_session=False
            )
            db.query(Idea).filter(Idea.moderated_by_id.in_(demo_uids)).update(
                {"moderated_by_id": None}, synchronize_session=False
            )
            db.query(Payment).filter(Payment.refunded_by_id.in_(demo_uids)).update(
                {"refunded_by_id": None}, synchronize_session=False
            )
            db.query(DocumentReview).filter(DocumentReview.reviewer_id.in_(demo_uids)).delete(
                synchronize_session=False
            )
            db.query(FraudFlag).filter(FraudFlag.resolved_by_id.in_(demo_uids)).update(
                {"resolved_by_id": None}, synchronize_session=False
            )
            db.query(User).filter(User.id.in_(demo_uids)).delete(synchronize_session=False)
        db.commit()

    # 1. Admins (1 Super Admin, 1 Verifier, 1 Moderator)
    admin_hash = hash_password("AdminProof123")
    verifier_hash = hash_password("VerifierProof123")
    mod_hash = hash_password("ModeratorProof123")
    partner_hash = hash_password("PartnerProof123")
    founder_hash = hash_password("FounderProof123")
    voter_hash = hash_password("VoterProof123")

    super_admin = _get_or_create_user(
        db,
        email="admin@idea2proof.dev",
        phone="+919800000001",
        full_name="Arjun Sundaram (Admin)",
        role="super_admin",
        pw_hash=admin_hash,
    )
    _get_or_create_user(
        db,
        email="verifier@idea2proof.dev",
        phone="+919800000002",
        full_name="Lakshmi Narayan (Verifier)",
        role="verifier",
        pw_hash=verifier_hash,
    )
    _get_or_create_user(
        db,
        email="moderator@idea2proof.dev",
        phone="+919800000003",
        full_name="Karthik Subramanian (Moderator)",
        role="moderator",
        pw_hash=mod_hash,
    )

    # 2. 2 Approved Partners
    partners_spec = [
        (
            "partner1@idea2proof.dev",
            "+919800000011",
            "Rohan Deshmukh",
            "Kaveri Seed Ventures",
            "vc",
            "https://kaveriseed.example.in",
        ),
        (
            "partner2@idea2proof.dev",
            "+919800000012",
            "Nithya Balasubramanian",
            "Madras Craft Incubator",
            "incubator",
            "https://madrascraft.example.in",
        ),
    ]
    for email, phone, name, org, ptype, web in partners_spec:
        pu = _get_or_create_user(
            db, email=email, phone=phone, full_name=name, role="partner", pw_hash=partner_hash
        )
        if not db.query(Partner).filter(Partner.user_id == pu.id).first():
            db.add(
                Partner(
                    user_id=pu.id,
                    org_name=org,
                    partner_type=ptype,
                    website=web,
                    thesis="Backing validated Indian food, craft, and consumer brands with strong unit economics.",
                    min_ticket_inr=200000,
                    max_ticket_inr=5000000,
                    focus_categories=[
                        "food-and-beverage",
                        "bakery",
                        "cosmetics",
                        "handmade-and-craft",
                    ],
                    focus_cities=["Chennai", "Bengaluru", "Mumbai", "Coimbatore"],
                    approval_status="approved",
                    approved_by_id=super_admin.id,
                    approved_at=datetime.now(UTC),
                    is_demo=True,
                )
            )

    # 3. 5 Founders with active Pro plans + verified PAN
    pro_plan = db.query(Plan).filter(Plan.code == "pro").first()
    now = datetime.now(UTC)
    founders_spec = [
        (
            "founder1@idea2proof.dev",
            "+919800000021",
            "Priya Krishnan",
            "Chennai",
            "Tamil Nadu",
            "ABCPK1234F",
            "Nilgiri Craft Roasters",
        ),
        (
            "founder2@idea2proof.dev",
            "+919800000022",
            "Vikram Rao",
            "Bengaluru",
            "Karnataka",
            "BDPVR5678M",
            "Deccan Millet Kitchen",
        ),
        (
            "founder3@idea2proof.dev",
            "+919800000023",
            "Meera Nair",
            "Kochi",
            "Kerala",
            "CFPMN9012K",
            "Malabar Ferments",
        ),
        (
            "founder4@idea2proof.dev",
            "+919800000024",
            "Aarav Patel",
            "Ahmedabad",
            "Gujarat",
            "DGPAP3456L",
            "Kutch Loom Studio",
        ),
        (
            "founder5@idea2proof.dev",
            "+919800000025",
            "Sneha Joshi",
            "Pune",
            "Maharashtra",
            "EHPJS7890N",
            "Sahyadri Home Tech",
        ),
    ]
    founders: list[User] = []
    for idx, (email, phone, name, city, state, pan_val, biz) in enumerate(founders_spec):
        fu = _get_or_create_user(
            db,
            email=email,
            phone=phone,
            full_name=name,
            role="founder",
            pw_hash=founder_hash,
            city=city,
            state=state,
        )
        founders.append(fu)
        fp = db.query(FounderProfile).filter(FounderProfile.user_id == fu.id).first()
        if not fp:
            fp = FounderProfile(
                user_id=fu.id,
                business_name=biz,
                business_stage="prototype",
                city=city,
                state=state,
                verification_status="approved",
                verified_by_id=super_admin.id,
                verified_at=now,
            )
            db.add(fp)
            db.flush()
            db.add(
                PanRecord(
                    founder_profile_id=fp.id,
                    pan_encrypted=encrypt_field(pan_val),
                    pan_masked=mask_pan(pan_val),
                    holder_type="P",
                    name_on_pan=name,
                    name_match_score=100.0,
                    verification_mode="format_only",
                    provider_status="format_valid_sandbox",
                    admin_status="approved",
                    reviewed_by_id=super_admin.id,
                    reviewed_at=now,
                )
            )
        if not db.query(Subscription).filter(Subscription.user_id == fu.id).first():
            sub = Subscription(
                user_id=fu.id,
                plan_id=pro_plan.id,
                status="active",
                starts_at=now - timedelta(days=5),
                ends_at=now + timedelta(days=25),
                is_demo=True,
            )
            db.add(sub)
            db.flush()
            db.add(
                Payment(
                    user_id=fu.id,
                    plan_id=pro_plan.id,
                    subscription_id=sub.id,
                    idempotency_key=f"demo-seed-pay-{idx + 1}",
                    mode="mock",
                    provider_order_id=f"order_demo_{idx + 1}",
                    provider_payment_id=f"pay_demo_{idx + 1}",
                    amount_inr=pro_plan.price_inr,
                    status="paid",
                    is_demo=True,
                )
            )

    # 4. ~300 Voters (idempotent)
    existing_voters = {
        u.email: u
        for u in db.query(User).filter(User.role == "voter", User.is_demo.is_(True)).all()
    }
    voters: list[User] = list(existing_voters.values())
    for i in range(1, voter_count + 1):
        email = f"voter{i:03d}@idea2proof.dev"
        if email in existing_voters:
            continue
        city, state = INDIAN_CITIES[i % len(INDIAN_CITIES)]
        u = User(
            email=email,
            phone=f"+91970000{i:04d}",
            full_name=f"Community Voter {i:03d}",
            password_hash=voter_hash,
            role="voter",
            email_verified=True,
            phone_verified=True,
            city=city,
            state=state,
            is_demo=True,
        )
        db.add(u)
        voters.append(u)
    db.commit()

    v1 = db.query(User).filter(User.email == "voter001@idea2proof.dev").first()
    if v1:
        award_points(
            db,
            user_id=v1.id,
            event_type="response_quality",
            points=10,
            note="Demo welcome activity",
            respect_daily_cap=True,
        )
        check_and_award_badges(db, v1.id)
        db.commit()

    # 5. Flagship Food & Beverage Idea (Gate 5 Funds) + 6 Ideas across all other stages
    cats = {c.slug: c for c in db.query(Category).all()}
    ideas_spec = [
        {
            "slug": "demo-nilgiri-spiced-cold-brew-flagship",
            "founder": founders[0],
            "category": "food-and-beverage",
            "title": "Nilgiri Single-Estate Spiced Cold Brew Concentrate",
            "problem": "Busy Indian coffee lovers want cafe-quality iced filter coffee at home in 15 seconds without sugary bottled drinks or costly espresso machines.",
            "solution": "18-hour cold-steeped Nilgiri Arabica & chicory decoction lightly infused with Idukki green cardamom and palm jaggery in recyclable 500ml amber glass bottles (makes 12 cups).",
            "price": 349,
            "cities": ["Chennai", "Bengaluru", "Coimbatore", "Hyderabad"],
            "variants": [
                (
                    "Classic Nilgiri Roast (500ml)",
                    "Bold single-estate Arabica & 20% roasted chicory, unsweetened",
                    349,
                ),
                (
                    "Cardamom Jaggery Spice (500ml)",
                    "Lightly sweetened with Tirunelveli palm jaggery and green cardamom",
                    379,
                ),
                (
                    "Discovery Duo Pack (2×250ml)",
                    "Both Classic and Cardamom bottles for first-time tasters",
                    399,
                ),
            ],
            "final_state": "funds_check",
            "votes": 148,
            "profile": "go",
            "flagship_gate5": True,
        },
        {
            "slug": "demo-terracotta-planters-draft",
            "founder": founders[3],
            "category": "handmade-and-craft",
            "title": "Handmade Terracotta Self-Watering Balcony Planters",
            "problem": "Busy apartment plant owners lose herbs during summer travel because ordinary plastic pots dry out in two days.",
            "solution": "Hand-thrown porous terracotta inner pots nested inside glazed ceramic water reservoirs that keep soil moist for ten days.",
            "price": 699,
            "cities": ["Ahmedabad", "Mumbai", "Pune"],
            "variants": [
                (
                    "Herb Trio Set",
                    "Three compact 4-inch planters for basil, mint, and coriander",
                    699,
                ),
                ("Single Statement Pot", "7-inch balcony planter with matte sand glaze", 549),
            ],
            "final_state": "draft",
            "votes": 0,
            "profile": "go",
        },
        {
            "slug": "demo-kokum-ginger-kombucha-live-low",
            "founder": founders[2],
            "category": "food-and-beverage",
            "title": "Cold-Brewed Kokum & Ginger Probiotic Kombucha",
            "problem": "Health-conscious Indian diners want a refreshing low-sugar dinner drink instead of syrupy sodas or imported kombucha.",
            "solution": "Small-batch fermented green tea infused with sun-dried Konkan kokum petals, fresh ginger juice, and organic cane jaggery.",
            "price": 160,
            "cities": ["Kochi", "Bengaluru", "Mumbai"],
            "variants": [
                ("Kokum Ginger 250ml", "Tangy Konkan kokum with fresh ginger zing", 160),
                ("Nannari Citrus 250ml", "Cooling sarsaparilla root with lime peel", 160),
            ],
            "final_state": "live",
            "votes": 14,
            "profile": "go",
        },
        {
            "slug": "demo-millet-filter-coffee-cookies-live-strong",
            "founder": founders[1],
            "category": "bakery",
            "title": "Millet Filter Coffee & Palm Jaggery Cookies",
            "problem": "Urban Indian tea and coffee drinkers struggle to find crisp evening biscuits made without refined maida, palm oil, or white sugar.",
            "solution": "Stone-ground ragi and foxtail millet cookies baked with Chikmagalur filter decoction, palm jaggery, and cold-pressed coconut oil.",
            "price": 249,
            "cities": ["Bengaluru", "Chennai", "Hyderabad"],
            "variants": [
                (
                    "Classic Chicory Roast",
                    "Rich South Indian filter coffee blend with palm jaggery",
                    249,
                ),
                (
                    "Cardamom Dark Roast",
                    "Bold roast paired with crushed Idukki green cardamom",
                    279,
                ),
                ("Assorted Taster Box", "12 pieces combining both roasts in a tin", 329),
            ],
            "final_state": "live",
            "votes": 75,
            "profile": "go",
        },
        {
            "slug": "demo-pollachi-hair-elixir-closed-go",
            "founder": founders[1],
            "category": "cosmetics",
            "title": "Pollachi Wood-Pressed Curry Leaf & Hibiscus Hair Elixir",
            "problem": "Most mass-market herbal hair oils are diluted with mineral oil and synthetic fragrance, leaving hair greasy without scalp nourishment.",
            "solution": "Single-origin wood-pressed Pollachi coconut and black sesame oil slow-infused with fresh curry leaves, hibiscus, and bhringraj in UV amber glass.",
            "price": 399,
            "cities": ["Chennai", "Coimbatore", "Bengaluru"],
            "variants": [
                ("100ml Amber Dropper", "Precision scalp applicator bottle for 6 weeks use", 399),
                ("200ml Family Refill", "Value amber glass bottle with pour spout", 699),
            ],
            "final_state": "funding",
            "votes": 110,
            "profile": "go",
            "partner_ready": True,
        },
        {
            "slug": "demo-indigo-laptop-sleeves-closed-tweak",
            "founder": founders[3],
            "category": "apparel",
            "title": "Natural Indigo Ajrakh Block-Printed Laptop Sleeves",
            "problem": "Young professionals want padded laptop sleeves with authentic Indian craft heritage rather than plain black neoprene.",
            "solution": "Organic quilted cotton sleeves hand block-printed by Kutch artisans using natural indigo dyes and brass YKK zippers.",
            "price": 1299,
            "cities": ["Mumbai", "Bengaluru", "Delhi NCR"],
            "variants": [
                ("14-inch Indigo Geometric", "Fits 13–14 inch ultrabooks with cable pocket", 1299),
                ("16-inch Earth Madder", "Fits 15–16 inch laptops with document divider", 1499),
            ],
            "final_state": "verdict_ready",
            "votes": 55,
            "profile": "tweak",
        },
        {
            "slug": "demo-smart-spice-jar-closed-stop",
            "founder": founders[4],
            "category": "electronics",
            "title": "Smart Bluetooth LED Spice Jar Inventory Tracker",
            "problem": "Home cooks occasionally run out of whole spices mid-recipe and forget to add them to grocery apps.",
            "solution": "Battery-powered Bluetooth weight sensor lids for kitchen masala jars that blink and sync low-stock alerts to a mobile app.",
            "price": 2999,
            "cities": ["Pune", "Mumbai", "Bengaluru"],
            "variants": [
                ("4-Jar Starter Kit", "Four Bluetooth sensor lids plus glass jars", 2999),
                ("8-Jar Full Rack", "Eight smart lids with magnetic spice tray", 5499),
            ],
            "final_state": "verdict_ready",
            "votes": 48,
            "profile": "stop",
        },
    ]

    seeded_ideas = 0
    for spec in ideas_spec:
        existing = db.query(Idea).filter(Idea.slug == spec["slug"]).first()
        if existing:
            continue
        start_state = "draft" if spec["final_state"] == "draft" else "live"
        idea = Idea(
            founder_id=spec["founder"].id,
            category_id=cats[spec["category"]].id,
            title=spec["title"],
            slug=spec["slug"],
            problem=spec["problem"],
            solution=spec["solution"],
            target_age_bands=["25-34", "35-44"],
            target_cities=spec["cities"],
            listed_price_inr=spec["price"],
            state=start_state,
            submitted_at=now - timedelta(days=15) if start_state != "draft" else None,
            proof_sha256=sha256_hex(spec["slug"]) if start_state != "draft" else None,
            voting_starts_at=now - timedelta(days=14) if start_state == "live" else None,
            voting_ends_at=(
                now + timedelta(days=10)
                if spec["final_state"] == "live"
                else (now - timedelta(days=1))
            ),
            is_demo=True,
        )
        db.add(idea)
        db.flush()

        for v_idx, (vname, vdesc, vprice) in enumerate(spec["variants"]):
            db.add(
                IdeaVariant(
                    idea_id=idea.id,
                    name=vname,
                    description=vdesc,
                    price_inr=vprice,
                    sort_order=v_idx,
                )
            )
        db.add(
            TestPlan(
                idea_id=idea.id,
                vote_goal=100 if spec.get("flagship_gate5") else 50,
                pledge_goal=25 if spec.get("flagship_gate5") else 15,
                duration_days=14,
                reward_offer_title="20% off first launch batch",
                reward_offer_description="Top 10 community supporters receive an early-bird discount code.",
                reward_top_n=10,
            )
        )
        db.commit()
        db.refresh(idea)

        if spec["votes"] > 0:
            _populate_synthetic_responses(
                db,
                idea=idea,
                voters=voters,
                count=spec["votes"],
                profile=spec["profile"],
                rng=rng,
            )
            recompute_and_store_snapshot(db, idea.id)

        if spec["final_state"] not in ("draft", "live"):
            resolve_pledges_on_close(db, idea)
            idea.closed_at = now - timedelta(days=1)
            idea.state = spec["final_state"]

            if spec.get("flagship_gate5"):
                # Complete Financial Plan + 5,000-run Risk Simulation
                pledge_count = (
                    db.query(Pledge)
                    .filter(
                        Pledge.idea_id == idea.id,
                        Pledge.status.in_(("pledged", "charge_pending", "charged_test")),
                    )
                    .count()
                )
                sim = run_risk_simulation(
                    first_batch_units=350,
                    selling_price=349.0,
                    variable_cost=165.0,
                    fixed_cost=110000.0,
                    reach=4500,
                    pledges_k=pledge_count,
                    voters_n=spec["votes"],
                    loss_threshold=15000.0,
                )
                fin = FinancialPlan(
                    idea_id=idea.id,
                    unit_ingredients_inr=Decimal("78"),
                    unit_packaging_inr=Decimal("32"),
                    unit_labour_inr=Decimal("20"),
                    unit_transport_inr=Decimal("35"),
                    setup_equipment_inr=Decimal("55000"),
                    setup_licences_inr=Decimal("15000"),
                    setup_design_inr=Decimal("15000"),
                    setup_marketing_inr=Decimal("25000"),
                    selling_price_inr=Decimal("349"),
                    first_batch_units=350,
                    safety_buffer_pct=Decimal("20"),
                    monthly_sales_estimate=220,
                    unit_cost_inr=Decimal("165"),
                    unit_margin_inr=Decimal("184"),
                    break_even_units=598,
                    first_batch_cost_inr=Decimal("57750"),
                    total_needed_inr=Decimal("201300"),
                    payback_months=Decimal("4.97"),
                    reach_estimate=4500,
                    risk_results_json=sim,
                )
                db.add(fin)

                # Partial compliance checklist (tick Udyam & FSSAI) + 3 docs in distinct states!
                rules = (
                    db.query(ComplianceRule)
                    .filter(
                        (ComplianceRule.category_id.is_(None))
                        | (ComplianceRule.category_id == idea.category_id)
                    )
                    .all()
                )
                udyam_rule = next((r for r in rules if "Udyam" in r.licence_name), None)
                fssai_rule = next((r for r in rules if "FSSAI" in r.licence_name), None)
                lm_rule = next((r for r in rules if "Legal Metrology" in r.licence_name), None)

                for rule in (udyam_rule, fssai_rule):
                    if rule:
                        db.add(
                            ComplianceProgress(
                                idea_id=idea.id,
                                rule_id=rule.id,
                                is_checked=True,
                                notes="Submitted via official portal",
                            )
                        )

                db.add_all(
                    [
                        Document(
                            idea_id=idea.id,
                            founder_id=spec["founder"].id,
                            rule_id=udyam_rule.id if udyam_rule else None,
                            doc_type="Udyam MSME Registration",
                            stored_filename=_write_demo_pdf(
                                f"demo_flagship_udyam_{idea.id}.pdf", "Udyam Certificate"
                            ),
                            original_name="udyam_nilgiri_roasters.pdf",
                            mime_type="application/pdf",
                            size_bytes=2048,
                            status="approved",
                            reviewer_note="Udyam registration number verified cleanly.",
                        ),
                        Document(
                            idea_id=idea.id,
                            founder_id=spec["founder"].id,
                            rule_id=fssai_rule.id if fssai_rule else None,
                            doc_type="FSSAI Basic Registration / State Food Licence",
                            stored_filename=_write_demo_pdf(
                                f"demo_flagship_fssai_{idea.id}.pdf", "FSSAI Application"
                            ),
                            original_name="fssai_foscos_receipt.pdf",
                            mime_type="application/pdf",
                            size_bytes=2450,
                            status="pending",
                            reviewer_note=None,
                        ),
                        Document(
                            idea_id=idea.id,
                            founder_id=spec["founder"].id,
                            rule_id=lm_rule.id if lm_rule else None,
                            doc_type="Legal Metrology (Packaged Commodities Rules)",
                            stored_filename=_write_demo_pdf(
                                f"demo_flagship_lm_{idea.id}.pdf", "Label Mockup"
                            ),
                            original_name="bottle_label_draft_v1.pdf",
                            mime_type="application/pdf",
                            size_bytes=1890,
                            status="reupload_requested",
                            reviewer_note="Packaging label mockup is blurry — please upload a crisp PDF showing MRP, net quantity (500ml), and FSSAI licence number.",
                        ),
                    ]
                )
                # Leave FundCheck empty so the founder is right at Gate 5 (Funds) ready to run it!

            elif spec.get("partner_ready"):
                fin = FinancialPlan(
                    idea_id=idea.id,
                    unit_ingredients_inr=Decimal("95"),
                    unit_packaging_inr=Decimal("45"),
                    unit_labour_inr=Decimal("25"),
                    unit_transport_inr=Decimal("40"),
                    setup_equipment_inr=Decimal("65000"),
                    setup_licences_inr=Decimal("18000"),
                    setup_design_inr=Decimal("12000"),
                    setup_marketing_inr=Decimal("25000"),
                    selling_price_inr=Decimal("399"),
                    first_batch_units=300,
                    safety_buffer_pct=Decimal("20"),
                    monthly_sales_estimate=180,
                    unit_cost_inr=Decimal("205"),
                    unit_margin_inr=Decimal("194"),
                    break_even_units=619,
                    first_batch_cost_inr=Decimal("61500"),
                    total_needed_inr=Decimal("217800"),
                    payback_months=Decimal("6.24"),
                    reach_estimate=3500,
                )
                db.add(fin)
                db.add(
                    Document(
                        idea_id=idea.id,
                        founder_id=spec["founder"].id,
                        doc_type="Udyam MSME Registration",
                        stored_filename=_write_demo_pdf(
                            f"demo_udyam_{idea.id}.pdf", "Udyam Partner Ready"
                        ),
                        original_name="udyam_certificate_demo.pdf",
                        mime_type="application/pdf",
                        size_bytes=2048,
                        status="approved",
                        reviewer_note="Verified demo document",
                    )
                )
                db.add(
                    FundCheck(
                        idea_id=idea.id,
                        founder_id=spec["founder"].id,
                        mode="aa_mock",
                        available_amount_inr=Decimal("75000"),
                        needed_amount_inr=Decimal("217800"),
                        funding_gap_inr=Decimal("142800"),
                        consent_id=f"AA-MOCK-DEMO{idea.id}",
                        label="Account Aggregator (Sandbox)",
                    )
                )
                db.commit()
                readiness = compute_funding_readiness(db, idea)
                rel_pdf = generate_pitch_pack_pdf(
                    idea_id=idea.id,
                    version=1,
                    data={
                        "title": idea.title,
                        "category": "Cosmetics & Personal Care",
                        "listed_price_inr": idea.listed_price_inr,
                        "target_audience": "Ages 25-44 in Chennai, Coimbatore, Bengaluru",
                        "problem": idea.problem,
                        "solution": idea.solution,
                        "funding_readiness_score": readiness["score"],
                        "available_funds_inr": 75000,
                        "funds_label": "Account Aggregator (Sandbox)",
                        "funding_gap_inr": 142800,
                        "identity_status": "approved",
                        "docs_approved": 1,
                        "docs_total": 1,
                    },
                )
                db.add(
                    PitchPack(
                        idea_id=idea.id,
                        founder_id=spec["founder"].id,
                        version=1,
                        file_path=rel_pdf,
                        funding_readiness_score=readiness["score"],
                        readiness_breakdown_json=readiness["breakdown"],
                    )
                )
            db.commit()
        seeded_ideas += 1

    return {
        "seeded_ideas": seeded_ideas,
        "total_users": db.query(User).count(),
        "total_ideas": db.query(Idea).count(),
        "total_responses": db.query(Response).count(),
    }
