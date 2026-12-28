"""Chats that begin with a copy of another chat's history.

Codex copies the history of the chat it forks (or hands to a subagent) into the new log. The
copied lines keep their response and turn ids but get the time of the copy, so a tracker that
trusts them moves old usage to today, counts each tool call again and takes an old limit
reading for the newest one.
"""

import json
import os
import time
import uuid

from codexwatch import limits, reports
from codexwatch.demo import Rollout, usage
from codexwatch.store import Store

NOW = time.time()
T0 = NOW - 3 * 86400


def v7(ts):
    """A turn or thread id as Codex makes them: UUIDv7, so it carries the time it was made."""
    b = int(ts * 1000).to_bytes(6, "big") + os.urandom(10)
    return str(uuid.UUID(bytes=b[:6] + bytes([0x70 | b[6] & 15]) + b[7:8] + bytes([0x80 | b[8] & 63]) + b[9:]))


def rl(pct, reset):
    return {"limit_id": "codex", "plan_type": "plus",
            "primary": {"used_percent": pct, "window_minutes": 300, "resets_at": int(reset)}}


def chat(home, start, pct, n=3, project="/work/parent"):
    """A chat with one turn: n responses, n tool calls and a compaction."""
    r = Rollout(str(home), start, sid=v7(start), cwd=project)
    turn = r.turn(start + 1, "gpt-6-astra", tid=v7(start + 1))
    for i in range(n):
        r.tool(start + 2 + i, ["exec_command"])
        r.response(start + 2 + i, turn, usage(100_000, 90_000, 1000), rl(pct + i, start + 15000), rid=f"p{i}")
    r.line(start + 9, "compacted", {"message": "", "replacement_history": []})
    r.close()
    return r


def fork(home, parent, at, own=0, project="/work/fork", pct=1):
    """A fork made at `at`: the parent's lines under a new header, restamped, then its own turns."""
    r = Rollout(str(home), at, sid=v7(at), cwd=project, forked_from=parent.sid)
    for line in open(parent.path, encoding="utf-8"):
        o = json.loads(line)
        r.line(at, o["type"], o["payload"])
    if own:
        turn = r.turn(at + 60, "gpt-6-astra", tid=v7(at + 60))
        for i in range(own):
            r.tool(at + 61 + i, ["exec_command"])
            r.response(at + 61 + i, turn, usage(10_000, 0, 100), rl(pct + i, at + 15000), rid=f"f{i}")
    r.close()
    return r


def rows(s):
    return {r["response_id"]: r for r in s.q("SELECT * FROM usage")}


def check(s, parent, forked):
    got = rows(s)
    assert set(got) == {"p0", "p1", "p2", "f0", "f1"}
    for i in range(3):
        assert got[f"p{i}"]["session_id"] == parent.sid
        assert got[f"p{i}"]["project"] == "parent"
        assert abs(got[f"p{i}"]["ts"] - (T0 + 2 + i)) < 1
    assert got["f0"]["session_id"] == forked.sid and got["f0"]["project"] == "fork"
    assert s.one("SELECT COUNT(*) n FROM tools")["n"] == 5
    assert s.one("SELECT COUNT(*) n FROM compactions")["n"] == 1
    assert s.one("SELECT session_id FROM turns ORDER BY started LIMIT 1")["session_id"] == parent.sid


def test_a_fork_leaves_its_parents_usage_where_and_when_it_was(env):
    p = chat(env, T0, 40)
    s = Store()
    s.scan()
    f = fork(env, p, NOW - 600, own=2)
    s.scan()
    check(s, p, f)
    assert reports.totals(s, reports.Filter(since=NOW - 86400))["requests"] == 2


def test_the_order_the_logs_are_read_in_does_not_matter(env):
    p = chat(env, T0, 40)
    f = fork(env, p, NOW - 600, own=2)
    held = p.path + ".held"
    os.rename(p.path, held)
    s = Store()
    s.scan()  # the fork alone, as when the parent is archived or on another machine
    got = rows(s)
    assert got["p0"]["session_id"] == p.sid  # still counted, to the chat that made it
    assert abs(got["p0"]["ts"] - (T0 + 1)) < 1  # and to the time of its turn
    os.rename(held, p.path)
    s.scan()
    check(s, p, f)


def test_a_copied_limit_reading_is_not_the_newest_one(env):
    p = chat(env, T0, 90)
    s = Store()
    s.scan()
    chat2 = Rollout(str(env), NOW - 900, sid=v7(NOW - 900))
    turn = chat2.turn(NOW - 899, "gpt-6-astra", tid=v7(NOW - 899))
    chat2.response(NOW - 898, turn, usage(10, 0, 1), rl(7, NOW + 9000), rid="now")
    chat2.close()
    fork(env, p, NOW - 60)
    s.scan()
    w = limits.current(s)[0]["windows"][0]
    assert w["pct"] == 7 and w["was"] is None


def test_history_filled_by_an_older_release_is_put_right_once(env):
    p = chat(env, T0, 40)
    f = fork(env, p, NOW - 600, own=2)
    s = Store()
    s.scan()
    # What 1.0.3 left behind.
    s.db.execute("UPDATE usage SET session_id=?, ts=?, project='fork' WHERE response_id='p0'", (f.sid, NOW - 600))
    s.db.execute("INSERT INTO tools(key,ts,session_id,name) VALUES(?,?,?,'exec_command')", (f"{f.sid}:4:0", NOW - 600, f.sid))
    s.db.execute("INSERT INTO limits(ts,session_id,limit_id,slot,window_minutes,used_pct,resets_at,win_reset) "
                 "VALUES(?,?,'codex','primary',300,42,?,?)", (NOW, f.sid, T0 + 15000, T0 + 15000))
    # Rows whose log Codex has since deleted cannot be read again, so they stay.
    s.db.execute("INSERT INTO tools(key,ts,session_id,name) VALUES('gone:1:0',?, 'gone','web')", (T0,))
    s.db.execute("DELETE FROM meta WHERE key='parser'")
    s.db.commit()
    s.scan()
    assert s.one("SELECT COUNT(*) n FROM tools WHERE session_id='gone'")["n"] == 1
    s.db.execute("DELETE FROM tools WHERE session_id='gone'")
    check(s, p, f)
    assert s.one("SELECT MAX(ts) t FROM limits")["t"] < NOW - 100
    assert s.scan()["changed"] == 0


def test_a_copy_without_v7_ids_is_read_as_before(env):
    r = Rollout(str(env), T0, sid="plain", forked_from="other")
    turn = r.turn(T0 + 1, "gpt-6-astra", tid="1")
    r.tool(T0 + 2, ["exec_command"])
    r.response(T0 + 2, turn, usage(10, 0, 1), rl(3, T0 + 9000), rid="x")
    r.close()
    s = Store()
    s.scan()
    assert rows(s)["x"]["session_id"] == "plain"
    assert s.one("SELECT COUNT(*) n FROM tools")["n"] == 1


def total_only(r, ts, total, last):
    """A running total with no per-response record beside it."""
    r.line(ts, "event_msg", {"type": "token_count", "info": {
        "total_token_usage": usage(*total), "last_token_usage": usage(*last)}, "rate_limits": None})


def test_a_fork_that_starts_from_its_parents_total_counts_only_its_own(env):
    r = Rollout(str(env), NOW - 600, sid=v7(NOW - 600), forked_from=v7(T0))
    turn = r.turn(NOW - 590, "gpt-6-astra", tid=v7(NOW - 590))
    total_only(r, NOW - 589, (39_000_000, 38_000_000, 79_000), (200_000, 190_000, 500))
    r.response(NOW - 588, turn, usage(210_000, 200_000, 300), rl(3, NOW + 9000), rid="own")
    r.close()
    old = Rollout(str(env), NOW - 500, sid=v7(NOW - 500), forked_from=v7(T0))  # a Codex that writes no records
    old.turn(NOW - 490, "gpt-6-astra", tid=v7(NOW - 490))
    total_only(old, NOW - 489, (5_000_000, 0, 1000), (100_000, 0, 100))
    total_only(old, NOW - 488, (5_050_000, 0, 1200), (50_000, 0, 200))
    old.close()
    s = Store()
    s.scan()
    assert sorted(x["input"] for x in rows(s).values()) == [50_000, 210_000]


def test_copied_totals_left_by_an_older_release_are_cleared(env):
    p = chat(env, T0, 40)
    f = fork(env, p, NOW - 600, own=2)
    s = Store()
    s.scan()
    put = "INSERT INTO usage(response_id,ts,session_id,input,total,cost,how) VALUES(?,?,?,?,?,1,'totals')"
    made = s.one("SELECT started FROM sessions WHERE session_id=?", (f.sid,))["started"]
    s.db.execute(put, ("fb:a", made + 1, f.sid, 60_000, 60_000))  # the log is here
    for sid, parent in (("gone-fork", p.sid), ("gone-chat", None)):  # the log is not
        s.db.execute("INSERT INTO sessions(session_id,started,forked_from) VALUES(?,?,?)", (sid, T0, parent))
        for rid, ts, size in (("copy", T0 + 1, 60_000), ("total", T0 + 40, 39_000_000), ("own", T0 + 80, 70_000)):
            s.db.execute(put, (f"{sid}:{rid}", ts, sid, size, size))
    s.db.execute("DELETE FROM meta WHERE key='parser'")
    s.db.commit()
    s.scan()
    left = {k for k, r in rows(s).items() if r["how"] == "totals"}
    assert left == {"gone-fork:own", "gone-chat:copy", "gone-chat:total", "gone-chat:own"}
