"""What a plan returned counts only the usage the plan covered, and an unpriced row never reads $0.00."""

import time

from codexwatch import card, cli, fmt, reports, server
from codexwatch.demo import Rollout, usage
from codexwatch.store import Store

T0 = time.time() - 7200


def rl(pct, reset):
    return {"limit_id": "codex", "plan_type": "pro",
            "primary": {"used_percent": pct, "window_minutes": 300, "resets_at": int(reset)},
            "secondary": {"used_percent": 5.0, "window_minutes": 10080, "resets_at": int(T0 + 500000)}}


def session(home, start, rid, model="gpt-6-astra"):
    r = Rollout(str(home), start)
    tid = r.turn(start + 1, model)
    for i in range(3):
        r.response(start + 2 + i, tid, usage(100_000, 90_000, 1000), rl(10 + i, start + 15000), rid=f"{rid}{i}")
    r.close()
    return r


def test_plan_value_leaves_out_what_another_provider_billed(env):
    plan = session(env, T0, "p")
    azure = session(env, T0 + 60, "a")
    s = Store()
    s.scan()
    s.db.execute("UPDATE sessions SET provider='openai' WHERE session_id=?", (plan.sid,))
    s.db.execute("UPDATE sessions SET provider='azure' WHERE session_id=?", (azure.sid,))
    s.db.commit()
    everything = reports.totals(s)["cost"]
    plan_only = reports.totals(s, reports.Filter(plan_only=True))["cost"]
    assert plan_only > 0 and abs(everything - 2 * plan_only) < 1e-9
    # The dashboard's "what the plan returned" and the share card use the plan's share only.
    assert abs(server.dashboard_state(s, "30d")["plan_value"]["api_value_30d"] - plan_only) < 1e-9
    assert abs(card.data(s)["totals"]["cost"] - plan_only) < 1e-9


def test_a_response_with_no_session_on_record_counts_as_the_plans(env):
    session(env, T0, "p")
    s = Store()
    s.scan()
    s.db.execute("DELETE FROM sessions")
    s.db.commit()
    assert reports.totals(s, reports.Filter(plan_only=True))["requests"] == 3


def test_a_session_with_no_priced_token_says_unpriced(env):
    session(env, T0, "u", model="gpt-9-test")
    s = Store()
    s.scan()
    row = reports.sessions(s)[0]
    assert row["unpriced_tokens"] == row["total"] > 0
    assert cli._cost_cell(row) == "unpriced"
    assert cli._cost_cell(reports.totals(s)) == "unpriced"


def test_spend_says_unpriced_starred_or_plain():
    assert fmt.spend({"cost": 0.0, "total": 100, "unpriced_tokens": 100}) == "unpriced"
    assert fmt.spend({"cost": 12.5, "total": 100, "unpriced_tokens": 10}) == "$12.50*"
    assert fmt.spend({"cost": 3.0, "total": 50}) == "$3.00"
    assert fmt.spend({}) == "$0.00" and fmt.spend(None) == "$0.00"
