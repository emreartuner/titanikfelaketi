"""Seed script to create demo org, user, and project for development."""

import asyncio
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import hash_password
from backend.app.db.session import async_session_factory


DEMO_ORG_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
DEMO_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")
DEMO_PROJECT_ID = uuid.UUID("00000000-0000-0000-0000-000000000003")


async def seed():
    async with async_session_factory() as db:
        # Org
        await db.execute(text("""
            INSERT INTO orgs (id, name, slug, plan)
            VALUES (:id, :name, :slug, :plan)
            ON CONFLICT (id) DO NOTHING
        """), {
            "id": DEMO_ORG_ID,
            "name": "Demo Organization",
            "slug": "demo",
            "plan": "pro",
        })

        # User
        await db.execute(text("""
            INSERT INTO users (id, org_id, email, name, password_hash, role)
            VALUES (:id, :org_id, :email, :name, :password_hash, :role)
            ON CONFLICT DO NOTHING
        """), {
            "id": DEMO_USER_ID,
            "org_id": DEMO_ORG_ID,
            "email": "demo@decisionhub.ai",
            "name": "Demo User",
            "password_hash": hash_password("demo123"),
            "role": "owner",
        })

        # Project
        await db.execute(text("""
            INSERT INTO projects (id, org_id, name, description, domain, created_by)
            VALUES (:id, :org_id, :name, :description, :domain, :created_by)
            ON CONFLICT DO NOTHING
        """), {
            "id": DEMO_PROJECT_ID,
            "org_id": DEMO_ORG_ID,
            "name": "Stock Liquidation Planning",
            "description": "Decision framework for excess inventory liquidation strategy",
            "domain": "inventory_liquidation",
            "created_by": DEMO_USER_ID,
        })

        # Sample rule configs
        rules = [
            {
                "org_id": DEMO_ORG_ID,
                "domain": "general",
                "rule_type": "approval_threshold",
                "name": "High-value decision approval",
                "condition": {"field": "estimated_cost.max_amount", "operator": "gt", "value": 50000},
                "action": {"type": "require_approval", "approver_role": "admin"},
            },
            {
                "org_id": DEMO_ORG_ID,
                "domain": "general",
                "rule_type": "confidence_minimum",
                "name": "Low confidence gate",
                "condition": {"field": "ai_confidence", "operator": "lt", "value": 0.7},
                "action": {"type": "request_more_info", "message": "AI confidence too low. More context needed."},
            },
        ]

        for rule in rules:
            await db.execute(text("""
                INSERT INTO rule_configs (org_id, domain, rule_type, name, condition, action)
                VALUES (:org_id, :domain, :rule_type, :name, :condition::jsonb, :action::jsonb)
            """), {
                **rule,
                "condition": str(rule["condition"]).replace("'", '"'),
                "action": str(rule["action"]).replace("'", '"'),
            })

        await db.commit()
        print("Demo data seeded successfully!")
        print(f"  Org ID:     {DEMO_ORG_ID}")
        print(f"  User ID:    {DEMO_USER_ID}")
        print(f"  Project ID: {DEMO_PROJECT_ID}")
        print(f"  Login:      demo@decisionhub.ai / demo123")


if __name__ == "__main__":
    asyncio.run(seed())
