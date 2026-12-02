"""pg_trgm_triggers_views

Revision ID: c4d930faa95d
Revises: f88372be7c99
Create Date: 2026-12-02 19:07:19
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c4d930faa95d"
down_revision: str | None = "f88372be7c99"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPDATED_AT_TABLES = [
    "users",
    "founder_profiles",
    "pan_records",
    "partners",
    "plans",
    "subscriptions",
    "payments",
    "ideas",
    "test_plans",
    "responses",
    "pledges",
    "perks",
    "cost_benchmarks",
    "financial_plans",
    "compliance_rules",
    "documents",
    "schemes",
    "introductions",
]

AUDIT_TABLES = [
    "plans",
    "settings",
    "compliance_rules",
    "schemes",
]


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")

    # Trigram GIN indexes for copy-check similarity and search
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_ideas_title_trgm ON ideas USING gin (title gin_trgm_ops);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_ideas_problem_trgm ON ideas USING gin (problem gin_trgm_ops);"
    )

    # Partial indexes for hot operational queries
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_ideas_live_partial ON ideas (created_at DESC) WHERE state = 'live';"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_fraud_flags_open_partial ON fraud_flags (created_at DESC) WHERE status = 'open';"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_subscriptions_active_partial ON subscriptions (user_id, ends_at) WHERE status IN ('active', 'trial');"
    )

    # 1. Trigger function: automatically set updated_at
    op.execute(
        """
        CREATE OR REPLACE FUNCTION i2p_set_updated_at()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for tbl in UPDATED_AT_TABLES:
        op.execute(
            f"""
            CREATE TRIGGER trg_{tbl}_updated_at
            BEFORE UPDATE ON {tbl}
            FOR EACH ROW
            EXECUTE FUNCTION i2p_set_updated_at();
            """
        )

    # 2. Trigger function: block inserting responses to ideas that are not live
    op.execute(
        """
        CREATE OR REPLACE FUNCTION i2p_enforce_live_idea_response()
        RETURNS TRIGGER AS $$
        DECLARE
            v_state TEXT;
        BEGIN
            SELECT state INTO v_state FROM ideas WHERE id = NEW.idea_id;
            IF v_state IS NULL OR v_state <> 'live' THEN
                RAISE EXCEPTION 'Responses are only allowed for live ideas (current state: %)', COALESCE(v_state, 'missing')
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_responses_require_live_idea
        BEFORE INSERT ON responses
        FOR EACH ROW
        EXECUTE FUNCTION i2p_enforce_live_idea_response();
        """
    )

    # 3. Trigger function: automatic audit log for key configuration tables
    op.execute(
        """
        CREATE OR REPLACE FUNCTION i2p_audit_key_table()
        RETURNS TRIGGER AS $$
        DECLARE
            v_entity_id TEXT;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                v_entity_id := COALESCE(to_jsonb(OLD)->>'id', to_jsonb(OLD)->>'key');
            ELSE
                v_entity_id := COALESCE(to_jsonb(NEW)->>'id', to_jsonb(NEW)->>'key');
            END IF;

            INSERT INTO audit_log (actor_user_id, action, entity_type, entity_id, details_json)
            VALUES (
                NULL,
                'db_' || lower(TG_OP),
                TG_TABLE_NAME,
                v_entity_id,
                jsonb_build_object('trigger', true, 'op', TG_OP)
            );
            RETURN COALESCE(NEW, OLD);
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for tbl in AUDIT_TABLES:
        op.execute(
            f"""
            CREATE TRIGGER trg_{tbl}_audit
            AFTER INSERT OR UPDATE OR DELETE ON {tbl}
            FOR EACH ROW
            EXECUTE FUNCTION i2p_audit_key_table();
            """
        )

    # Views
    op.execute(
        """
        CREATE OR REPLACE VIEW v_public_idea_leaderboard AS
        SELECT
            i.id AS idea_id,
            i.title,
            i.slug,
            c.slug AS category_slug,
            c.name AS category_name,
            i.listed_price_inr,
            i.state,
            i.is_demo,
            COALESCE(r_stats.response_count, 0) AS response_count,
            COALESCE(p_stats.pledge_count, 0) AS pledge_count,
            COALESCE(s.demand_score, 0) AS demand_score,
            COALESCE(s.confidence, 'Low') AS confidence,
            COALESCE(s.verdict, 'Not enough data yet') AS verdict,
            i.created_at
        FROM ideas i
        JOIN categories c ON c.id = i.category_id
        LEFT JOIN (
            SELECT idea_id, COUNT(*) AS response_count
            FROM responses
            WHERE is_flagged = FALSE
            GROUP BY idea_id
        ) r_stats ON r_stats.idea_id = i.id
        LEFT JOIN (
            SELECT idea_id, COUNT(*) AS pledge_count
            FROM pledges
            WHERE status IN ('pledged', 'charge_pending', 'charged_test')
            GROUP BY idea_id
        ) p_stats ON p_stats.idea_id = i.id
        LEFT JOIN LATERAL (
            SELECT demand_score, confidence, verdict
            FROM score_snapshots
            WHERE idea_id = i.id
            ORDER BY computed_at DESC, id DESC
            LIMIT 1
        ) s ON TRUE
        WHERE i.state IN ('live', 'closed', 'verdict_ready', 'compliance', 'documents_review', 'funds_check', 'funding', 'launched');
        """
    )

    op.execute(
        """
        CREATE OR REPLACE VIEW v_partner_teasers AS
        SELECT
            i.id AS idea_id,
            c.slug AS category_slug,
            c.name AS category_name,
            COALESCE(fp.city, u.city, 'India') AS city,
            COALESCE(s.demand_score, 0) AS demand_score,
            COALESCE(s.score_low, 0) AS score_low,
            COALESCE(s.score_high, 0) AS score_high,
            COALESCE(s.confidence, 'Low') AS confidence,
            COALESCE(s.verdict, 'Not enough data yet') AS verdict,
            COALESCE(fc.funding_gap_inr, fpl.total_needed_inr, 0) AS funding_need_inr,
            COALESCE(pp.funding_readiness_score, 0) AS funding_readiness_score,
            i.state,
            i.is_demo
        FROM ideas i
        JOIN categories c ON c.id = i.category_id
        JOIN users u ON u.id = i.founder_id
        LEFT JOIN founder_profiles fp ON fp.user_id = i.founder_id
        LEFT JOIN financial_plans fpl ON fpl.idea_id = i.id
        LEFT JOIN LATERAL (
            SELECT demand_score, score_low, score_high, confidence, verdict
            FROM score_snapshots
            WHERE idea_id = i.id
            ORDER BY computed_at DESC, id DESC
            LIMIT 1
        ) s ON TRUE
        LEFT JOIN LATERAL (
            SELECT funding_gap_inr
            FROM fund_checks
            WHERE idea_id = i.id
            ORDER BY checked_at DESC, id DESC
            LIMIT 1
        ) fc ON TRUE
        LEFT JOIN LATERAL (
            SELECT funding_readiness_score
            FROM pitch_packs
            WHERE idea_id = i.id
            ORDER BY generated_at DESC, id DESC
            LIMIT 1
        ) pp ON TRUE
        WHERE i.state IN ('funding', 'launched')
          AND COALESCE(pp.funding_readiness_score, 0) >= 75;
        """
    )

    op.execute(
        """
        CREATE OR REPLACE VIEW v_admin_analytics AS
        SELECT
            (SELECT COUNT(*) FROM users) AS total_users,
            (SELECT COUNT(*) FROM users WHERE role = 'founder') AS total_founders,
            (SELECT COUNT(*) FROM users WHERE role = 'voter') AS total_voters,
            (SELECT COUNT(*) FROM partners WHERE approval_status = 'approved') AS approved_partners,
            (SELECT COUNT(*) FROM ideas) AS total_ideas,
            (SELECT COUNT(*) FROM ideas WHERE state = 'live') AS live_ideas,
            (SELECT COUNT(*) FROM responses) AS total_responses,
            (SELECT COUNT(*) FROM pledges WHERE status IN ('pledged','charge_pending','charged_test')) AS active_pledges,
            (SELECT COALESCE(SUM(amount_inr), 0) FROM payments WHERE status = 'paid') AS total_revenue_inr,
            (SELECT COUNT(*) FROM fraud_flags WHERE status = 'open') AS open_fraud_flags;
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS v_admin_analytics;")
    op.execute("DROP VIEW IF EXISTS v_partner_teasers;")
    op.execute("DROP VIEW IF EXISTS v_public_idea_leaderboard;")

    for tbl in AUDIT_TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS trg_{tbl}_audit ON {tbl};")
    op.execute("DROP FUNCTION IF EXISTS i2p_audit_key_table();")

    op.execute("DROP TRIGGER IF EXISTS trg_responses_require_live_idea ON responses;")
    op.execute("DROP FUNCTION IF EXISTS i2p_enforce_live_idea_response();")

    for tbl in UPDATED_AT_TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS trg_{tbl}_updated_at ON {tbl};")
    op.execute("DROP FUNCTION IF EXISTS i2p_set_updated_at();")

    op.execute("DROP INDEX IF EXISTS ix_subscriptions_active_partial;")
    op.execute("DROP INDEX IF EXISTS ix_fraud_flags_open_partial;")
    op.execute("DROP INDEX IF EXISTS ix_ideas_live_partial;")
    op.execute("DROP INDEX IF EXISTS ix_ideas_problem_trgm;")
    op.execute("DROP INDEX IF EXISTS ix_ideas_title_trgm;")
