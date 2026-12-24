"""Demo workspace from SRS Appendix I (fictional people). Runs only when SEED_DEMO_DATA is on; safe to repeat."""
from datetime import timedelta
from decimal import Decimal

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rbac
from app.core.crypto import blind_index
from app.core.security import hash_password
from app.models.access import Branch, Membership, Tenant, User
from app.models.analytics import Attribution, Report, SalesTarget, Subscription
from app.models.accounts import Account, Call, Channel, Contact, Site
from app.models.base import utc_now
from app.models.campaigns import Campaign, Recipient, Response, Segment, Template
from app.models.governance import RateCard, RetentionRule, TaxCode
from app.models.integration import Connector
from app.models.privacy import PrivacyRequest, Preference, Proof, Withdrawal
from app.models.quotes import Product, Quote, QuoteLine
from app.models.renewals import Agreement, AgreementMilestone, Handoff, Survey
from app.models.sales import (
    Conversion, Lead, Loss, Meeting, Note, Opportunity, Qualification, Reminder, RoutingRule, Source, Stage, StageEvent, Stakeholder, Task,
)
from app.models.support import Queue, Reply, Target
from app.services import support
from app.services.addresses import index_form, normalize
from app.services.numbering import local_today, next_number
from app.services.outbox import enqueue
from app.services.quotes import reprice
from app.services.tenants import provision

SLUG = "tonle"
# (login, password, role, branch, full name). Keep in step with DEMO_ACCOUNTS on the login page and README.
SEED_USERS = [
    ("admin@tonle.test", "Admin@2026!", rbac.ADMIN, "PP", "Dara Pich"),
    ("steward@tonle.test", "Steward@2026!", rbac.STEWARD, "PP", "Maly Chea"),
    ("seller@tonle.test", "Seller@2026!", rbac.SELLER, "PP", "Chan Sreyneang"),
    ("manager@tonle.test", "Manager@2026!", rbac.MANAGER, "PP", "Vannak Heng"),
    ("marketer@tonle.test", "Marketer@2026!", rbac.MARKETER, "PP", "Bopha Lim"),
    ("agent@tonle.test", "Support@2026!", rbac.AGENT, "PP", "Rithy Nuon"),
    ("auditor@tonle.test", "Auditor@2026!", rbac.AUDITOR, "PP", "Kosal Prak"),
    ("analyst@tonle.test", "Analyst@2026!", rbac.ANALYST, "PP", "Sophea Keo"),
    ("reviewer@tonle.test", "Reviewer@2026!", rbac.STEWARD, "PP", "Sothea Mean"),  # second steward: authorizes erasure
    ("seller.sr@tonle.test", "Seller@2026!", rbac.SELLER, "SR", "Piseth Ros"),
]


async def seed_demo(db: AsyncSession) -> None:
    if (await db.execute(select(Tenant.id).where(Tenant.slug == SLUG))).scalar_one_or_none():
        return
    login, password, _, _, name = SEED_USERS[0]
    await provision(db, SLUG, "Tonle Training", "PP", "Phnom Penh", login, name, password, must_change=False)
    db.add(Branch(branch_code="SR", city="Siem Reap"))
    await db.flush()
    branches = {b.branch_code: b for b in (await db.execute(select(Branch))).scalars()}
    users: dict[str, User] = {}
    for login, password, role, branch, name in SEED_USERS[1:]:
        user = users[login] = User(login_email=login, active=True, full_name=name, password_hash=hash_password(password))
        db.add(user)
        await db.flush()
        db.add(Membership(user_id=user.id, branch_id=branches[branch].id, role=role))

    def account(legal_name: str, owner: str, province: str, street: str, people: list[tuple[str, str, str, bool]]) -> Any:
        return legal_name, users[owner].id, province, street, people

    for legal_name, owner_id, province, street, people in (
        account("Angkor Learning", "seller@tonle.test", "Phnom Penh", "12 Norodom Boulevard", [("Sok Dara", "en", "dara@example.test", True), ("សុខ ដារ៉ា", "km", "sokdara@example.test", False)]),
        account("Mekong Craft Cooperative", "seller@tonle.test", "Kandal", "Road 21, Takhmao", [("Lina Sam", "km", "lina@mekong.test", True)]),
        account("Siem Reap Guides", "seller.sr@tonle.test", "Siem Reap", "Sivutha Street", [("Vuthy Oum", "en", "vuthy@guides.test", True)]),
    ):
        acc = Account(legal_name=legal_name, owner_id=owner_id, province=province)
        db.add(acc)
        await db.flush()
        db.add(Site(account_id=acc.id, street=street, city=province))
        for full_name, language, email, verified in people:
            contact = Contact(account_id=acc.id, full_name=full_name, preferred_language=language)
            db.add(contact)
            await db.flush()
            address = normalize("email", email)
            db.add(Channel(contact_id=contact.id, medium="email", address=address, original_input=email, address_hash=blind_index(index_form("email", address)), verified=verified))
    deal = await _seed_sales(db, users, branches)
    connector = Connector(provider="Demo billing", secret_ref="vault://demo/billing", purpose="BILLING")
    db.add_all([
        connector, RateCard(effective=local_today().replace(month=1, day=1), khr_per_usd=Decimal("4100")),
        TaxCode(label="Exempt", percent=Decimal("0"), effective=local_today().replace(month=1, day=1)),
        TaxCode(label="VAT", percent=Decimal("10"), effective=local_today().replace(month=1, day=1)), RetentionRule(category="notifications", days=365),
    ])
    await db.flush()
    await _seed_offer(db, users, deal)
    await _seed_service(db, users, branches)
    enqueue(db, connector.id, "demo.account.created", "accounts/angkor-learning")
    await db.commit()


async def _seed_sales(db: AsyncSession, users: dict[str, User], branches: dict[str, Branch]) -> Opportunity:
    """Appendix I: the web request for two courses, the USD 900 deal at 60%, and the seller's day."""
    seller, pp, now = users["seller@tonle.test"], branches["PP"], utc_now()
    sources = {code: Source(source_code=code, label=label, active=active) for code, label, active in (
        ("web", "Web enquiry", True), ("referral", "Referral", True), ("event", "Event", True), ("fax", "Fax", False))}
    stages = {label: Stage(label=label, default_pct=pct) for label, pct in (("Discovery", 20), ("Proposal", 60), ("Negotiation", 80))}
    db.add_all([*sources.values(), *stages.values()])
    await db.flush()
    db.add_all([
        RoutingRule(source_id=sources["web"].id, branch_id=pp.id, priority=1), RoutingRule(source_id=sources["web"].id, branch_id=branches["SR"].id, priority=2),
        RoutingRule(source_id=sources["event"].id, branch_id=branches["SR"].id, priority=1),
    ])

    async def document(model: Any, kind: str, branch: Branch, **values: Any) -> Any:
        row = model(branch_id=branch.id, doc_no=await next_number(db, kind, branch), doc_date=local_today(), **values)
        db.add(row)
        await db.flush()
        return row

    def reach(email: str) -> Any:
        address = normalize("email", email)
        return {"channel_address": address, "original_input": email, "medium": "email", "address_hash": blind_index(index_form("email", address))}

    async def person(name: str) -> Any:
        return (await db.execute(select(Contact).where(Contact.full_name == name))).scalar_one()

    sok, lina, vuthy = await person("Sok Dara"), await person("Lina Sam"), await person("Vuthy Oum")
    web, close = sources["web"].id, local_today() + timedelta(days=30)
    lead = await document(Lead, "LEA", pp, status="CONVERTED", source_id=web, owner_id=seller.id, prospect_name="Sok Dara", score=80, completed_at=now, **reach("dara@example.test"))
    db.add(Qualification(lead_id=lead.id, need="Two training courses", budget=Decimal("900"), currency="USD"))
    deal: Opportunity = await document(
        Opportunity, "OPP", pp, status="OPEN", account_id=sok.account_id, contact_id=sok.id, owner_id=seller.id, stage_id=stages["Proposal"].id,
        amount=Decimal("900"), currency_code="USD", probability=60, close_date=close, source_id=web, notes="Two training courses",
    )
    db.add_all([
        Conversion(lead_id=lead.id, opportunity_id=deal.id, contact_id=sok.id, branch_id=pp.id),
        StageEvent(opportunity_id=deal.id, stage_id=stages["Proposal"].id, entered=now, branch_id=pp.id),
        Stakeholder(opportunity_id=deal.id, contact_id=sok.id, influence="DECISION_MAKER"),
    ])
    await document(Lead, "LEA", pp, status="NEW", source_id=web, owner_id=seller.id, prospect_name="Lina Sam", score=55, **reach("lina@mekong.test"))
    await document(Lead, "LEA", pp, status="NEW", source_id=sources["referral"].id, owner_id=seller.id, prospect_name="ចាន់ ធីតា", score=30, channel_address="call back later", original_input="call back later")
    await document(Lead, "LEA", branches["SR"], status="NEW", source_id=sources["event"].id, owner_id=users["seller.sr@tonle.test"].id, prospect_name="Vuthy Oum", score=40, **reach("vuthy@guides.test"))
    lost = await document(
        Opportunity, "OPP", pp, status="LOST", account_id=lina.account_id, contact_id=lina.id, owner_id=seller.id, stage_id=stages["Discovery"].id,
        amount=Decimal("2000000"), currency_code="KHR", probability=20, close_date=close, completed_at=now, source_id=sources["referral"].id,
    )
    db.add(Loss(opportunity_id=lost.id, reason="Chose a cheaper provider", competitor="Unknown"))
    task = await document(Task, "TSK", pp, status="OPEN", owner_id=seller.id, contact_id=sok.id, subject="Discovery meeting with Sok Dara", due=now + timedelta(days=1))
    await document(Task, "TSK", pp, status="OPEN", owner_id=seller.id, contact_id=lina.id, subject="Call Lina Sam about the course dates", due=now + timedelta(days=2))
    start = now.replace(minute=0, second=0, microsecond=0) + timedelta(days=1)
    db.add_all([
        Reminder(task_id=task.id, fire_at=task.due - timedelta(minutes=15), recipient_id=seller.id),
        Meeting(contact_id=sok.id, starts=start, ends=start + timedelta(hours=1)),
        Call(contact_id=sok.id, duration_seconds=240, outcome="ANSWERED", branch_id=pp.id, created_by=seller.id),
        Note(contact_id=sok.id, body="Prefers morning sessions", visibility="EXTERNAL"),
        Note(contact_id=sok.id, body="Budget is approved by the director", visibility="INTERNAL"),
        Note(contact_id=vuthy.id, body="Met at the tourism fair", visibility="INTERNAL"),
    ])
    await db.flush()
    return deal


async def _seed_offer(db: AsyncSession, users: dict[str, User], deal: Opportunity) -> None:
    """Two USD 500 courses less 10% plus 10% tax make USD 990, waiting for the manager; and what each person agreed to."""
    seller, steward, now = users["seller@tonle.test"], users["steward@tonle.test"], utc_now()
    course = Product(sku="TRN-001", label="Training package", unit_price=Decimal("500"), currency="USD")
    db.add_all([
        course, Product(sku="TRN-002", label="Coaching day", unit_price=Decimal("150"), currency="USD"),
        Product(sku="TRN-KH1", label="វគ្គបណ្តុះបណ្តាល", unit_price=Decimal("400000"), currency="KHR"),
    ])
    await db.flush()
    branch = (await db.execute(select(Branch).where(Branch.id == deal.branch_id))).scalar_one()
    quote = Quote(
        branch_id=branch.id, doc_no=f"{await next_number(db, 'QTE', branch)}-R01", doc_date=local_today(), status="DRAFT", currency_code="USD",
        opportunity_id=deal.id, account_id=deal.account_id, revision=1, expires=local_today() + timedelta(days=30), discount_pct=Decimal(10),
        tax_label="VAT", tax_pct=Decimal(10), authors=[str(seller.id)], created_by=seller.id,
    )
    db.add(quote)
    await db.flush()
    db.add(QuoteLine(parent_id=quote.id, line_no=1, product_id=course.id, label=course.label, quantity=2, unit_price=course.unit_price, list_price=course.unit_price))
    await db.flush()
    await reprice(db, quote)

    async def channel(name: str) -> Any:
        return (await db.execute(select(Channel).join(Contact, Contact.id == Channel.contact_id).where(Contact.full_name == name))).scalar_one()

    dara, lina = await channel("Sok Dara"), await channel("Lina Sam")
    agreed, stopped = now - timedelta(days=20), now - timedelta(days=2)
    yes = Preference(channel_id=dara.id, purpose="MARKETING", decision="GRANTED", effective=agreed, created_by=steward.id)
    no = Preference(channel_id=lina.id, purpose="MARKETING", decision="WITHDRAWN", effective=stopped, created_by=steward.id)
    db.add_all([yes, no])
    await db.flush()
    db.add_all([
        Proof(preference_id=yes.id, evidence_ref="Web form 2026-114", captured=agreed), Proof(preference_id=no.id, evidence_ref="Event sign-up sheet 7", captured=agreed),
        Withdrawal(preference_id=no.id, received=stopped, origin="Email from the customer"),
        PrivacyRequest(
            branch_id=branch.id, doc_no=await next_number(db, "PRQ", branch), doc_date=local_today(), status="OPEN", contact_id=lina.contact_id,
            request_type="ACCESS", deadline=local_today() + timedelta(days=30), created_by=steward.id,
        ),
    ])
    await db.flush()


async def _seed_service(db: AsyncSession, users: dict[str, User], branches: dict[str, Branch]) -> None:
    """After the sale: a campaign that ran and one being prepared, two support cases, an agreement about to end, and reports on all of it."""
    seller, marketer, agent, analyst = (users[f"{k}@tonle.test"] for k in ("seller", "marketer", "agent", "analyst"))
    pp, now, today = branches["PP"], utc_now(), local_today()

    async def add(row: Any) -> Any:
        db.add(row)
        await db.flush()
        return row

    async def number(kind: str) -> str:
        return await next_number(db, kind, pp)

    contacts = {c.full_name: c for c in (await db.execute(select(Contact))).scalars()}
    sok, lina = contacts["Sok Dara"], contacts["Lina Sam"]
    dara = (await db.execute(select(Channel).where(Channel.contact_id == sok.id))).scalar_one()

    # Campaigns
    everyone = await add(Segment(label="Everyone who agreed", filter_json={"rules": []}, created_by=marketer.id))
    await add(Segment(label="Phnom Penh customers", filter_json={"rules": [{"field": "province", "op": "eq", "value": "Phnom Penh"}]}, created_by=marketer.id))
    course = await add(Template(locale="en", subject="New course dates", body="Hello {{full_name}}, new training dates are open for {{account_name}}.", created_by=marketer.id))
    await add(Template(locale="km", subject="កាលបរិច្ឆេទវគ្គថ្មី", body="សួស្តី {{full_name}} កាលបរិច្ឆេទវគ្គបណ្តុះបណ្តាលថ្មីបានបើកហើយ។", created_by=marketer.id))
    sent_at = now - timedelta(days=5)
    done = await add(Campaign(
        branch_id=pp.id, doc_no=await number("CMP"), doc_date=today - timedelta(days=6), status="COMPLETED", segment_id=everyone.id, template_id=course.id, launch_at=sent_at,
        budget=Decimal(50), currency_code="USD", locale="en", subject=course.subject, body=course.body, completed_at=sent_at, created_by=marketer.id,
    ))
    got = await add(Recipient(campaign_id=done.id, channel_id=dara.id, address_hash=dara.address_hash, delivery_state="DELIVERED", claimed_at=sent_at, sent_at=sent_at, provider_ref="demo"))
    db.add_all(Response(recipient_id=got.id, event_key=f"demo:{x}", outcome=x) for x in ("DELIVERED", "OPENED"))
    await add(Campaign(
        branch_id=pp.id, doc_no=await number("CMP"), doc_date=today, status="DRAFT", segment_id=everyone.id, template_id=course.id, launch_at=now + timedelta(days=7),
        budget=Decimal(120), currency_code="USD", created_by=marketer.id,
    ))

    # Support
    queue = await add(Queue(branch_id=pp.id, label="Training support", owner_id=agent.id))
    db.add_all(Target(queue_id=queue.id, priority=p, minutes=m) for p, m in (("URGENT", 60), ("HIGH", 240), ("NORMAL", 1440), ("LOW", 2880)))
    await db.flush()
    answered = await support.open_case(db, queue, sok.id, "NORMAL", "Where is the course certificate?", announce=False)
    for text, visibility in (("Your certificate will be ready on Friday.", "PUBLIC"), ("Ask the trainer to sign it first.", "PRIVATE")):
        db.add(Reply(case_id=answered.id, author_id=agent.id, message=support.seal(answered.text_key, text), visibility=visibility, branch_id=pp.id, created_by=agent.id))  # type: ignore[arg-type]
    answered.first_reply, answered.response_minutes = now, 0
    await support.open_case(db, queue, lina.id, "HIGH", "Course link does not open", announce=False)

    # Renewals
    stage = (await db.execute(select(Stage).where(Stage.label == "Negotiation"))).scalar_one()
    won = await add(Opportunity(
        branch_id=pp.id, doc_no=await number("OPP"), doc_date=today - timedelta(days=30), status="WON", account_id=sok.account_id, contact_id=sok.id, owner_id=seller.id,
        stage_id=stage.id, amount=Decimal(1200), currency_code="USD", probability=80, close_date=today, completed_at=now, notes="Yearly training plan",
    ))
    db.add(StageEvent(opportunity_id=won.id, stage_id=stage.id, entered=now, branch_id=pp.id))
    plan = await add(Agreement(
        branch_id=pp.id, doc_no=await number("AGR"), doc_date=today, status="ACTIVE", opportunity_id=won.id, starts=today - timedelta(days=320),
        ends=today + timedelta(days=45), annual_amount=Decimal(1200), currency_code="USD", created_by=seller.id,
    ))
    onboarding = await support.open_case(db, queue, sok.id, "NORMAL", f"Onboarding for {plan.doc_no}", announce=False)
    db.add_all([
        Handoff(agreement_id=plan.id, agent_id=agent.id, case_id=onboarding.id), Survey(agreement_id=plan.id, rating=4, comment="Good trainers, more practice please"),
        AgreementMilestone(agreement_id=plan.id, label="Review the training plan", due_on=today + timedelta(days=10), owner_id=seller.id),
    ])

    # Analytics
    pipeline = Report(title="Weighted pipeline by seller", metric="WEIGHTED_PIPELINE", filters={"period": "ALL"}, created_by=analyst.id)
    db.add_all([
        pipeline, *(Report(title=title, metric=metric, filters={"period": period}, created_by=analyst.id) for title, metric, period in (
            ("Win rate this year", "WIN_RATE", "THIS_YEAR"), ("Open pipeline by stage", "OPEN_PIPELINE", "ALL"), ("Lead conversion this quarter", "LEAD_CONVERSION", "THIS_QUARTER"),
            ("Quota attainment this month", "QUOTA_ATTAINMENT", "THIS_MONTH"), ("Campaign delivery", "CAMPAIGN_DELIVERY", "LAST_30_DAYS"),
            ("Case response time", "CASE_RESPONSE", "LAST_30_DAYS"), ("Agreements ending soon", "RENEWAL_EXPOSURE", "ALL"),
        )),
        SalesTarget(branch_id=pp.id, owner_id=seller.id, period=today.replace(day=1), quota=Decimal(3000), currency="USD"),
        Attribution(opportunity_id=won.id, campaign_id=done.id, weight=60),
    ])
    await db.flush()
    db.add(Subscription(branch_id=pp.id, report_id=pipeline.id, user_id=analyst.id, cadence="WEEKLY", created_by=analyst.id))
    await db.flush()
