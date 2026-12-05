from __future__ import annotations
from app.db import db
from app.services.common import now, row, rows

KB_BASIS = "KB预算"
COUNT_BASIS = "条数上限"
ADMISSION_BASES = (KB_BASIS, COUNT_BASIS)


def _valid_stats(conn, project_id: int) -> tuple[int, int]:
    depth = conn.execute(
        "SELECT COUNT(*) AS c FROM cache_entries WHERE project_id=? AND state='有效'",
        (project_id,),
    ).fetchone()["c"]
    occ = conn.execute(
        "SELECT COALESCE(SUM(size_kb),0) AS s FROM cache_entries WHERE project_id=? AND state='有效'",
        (project_id,),
    ).fetchone()["s"]
    return depth, occ


def _basis(pol: dict) -> str:
    b = pol.get("admission_basis")
    return b if b in ADMISSION_BASES else KB_BASIS


def _policy_readout(conn, project_id: int) -> dict:
    """策钉页与对照屏共用同一读数，保证两页一致。"""
    pol = row(conn.execute("SELECT * FROM policy WHERE id=1").fetchone())
    depth, occ = _valid_stats(conn, project_id)
    budget = int(pol["kb_budget"])
    return {
        **pol,
        "有效条数": depth,
        "占用KB": occ,
        "KB预算": budget,
        "顶穿": "是" if occ > budget else "否",
        "顶穿准入听法": _basis(pol),
    }


def overview(project_id: int = 1) -> dict:
    with db() as conn:
        p = row(conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone())
        readout = _policy_readout(conn, project_id)
        return {
            "工程": p,
            "策钉": readout,
            "有效条数": readout["有效条数"],
            "占用KB": readout["占用KB"],
            "KB预算": readout["KB预算"],
            "顶穿": readout["顶穿"],
            "听法": readout["顶穿准入听法"],
        }


def list_projects() -> list[dict]:
    with db() as conn:
        return rows(conn.execute("SELECT * FROM projects ORDER BY id").fetchall())


def list_modules(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM modules WHERE project_id=? ORDER BY id", (project_id,)
            ).fetchall()
        )


def list_changes(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM changes WHERE project_id=? ORDER BY id DESC LIMIT 40",
                (project_id,),
            ).fetchall()
        )


def add_change(project_id: int, path: str, digest: str) -> dict:
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO changes(project_id, path, digest, state, at) VALUES (?,?,?,?,?)",
            (project_id, path, digest, "待编", now()),
        )
        cid = cur.lastrowid
        conn.execute(
            "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
            (project_id, "变更", f"{path}:{digest}", now()),
        )
        return row(conn.execute("SELECT * FROM changes WHERE id=?", (cid,)).fetchone())


def list_jobs(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM jobs WHERE project_id=? ORDER BY id DESC LIMIT 40",
                (project_id,),
            ).fetchall()
        )


def list_cache(project_id: int) -> dict:
    with db() as conn:
        entries = rows(
            conn.execute(
                "SELECT * FROM cache_entries WHERE project_id=? ORDER BY id",
                (project_id,),
            ).fetchall()
        )
        readout = _policy_readout(conn, project_id)
        return {
            "列表": entries,
            "有效条数": readout["有效条数"],
            "上限条数": readout["max_entries"],
            "KB预算": readout["KB预算"],
            "占用KB": readout["占用KB"],
            "顶穿": readout["顶穿"],
            "顶穿准入听法": readout["顶穿准入听法"],
        }


def list_artifacts(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM artifacts WHERE project_id=? ORDER BY id DESC LIMIT 40",
                (project_id,),
            ).fetchall()
        )


def get_policy() -> dict:
    with db() as conn:
        return _policy_readout(conn, 1)


def set_policy(**kwargs) -> dict:
    allowed = {
        "max_entries",
        "ttl_min",
        "auto_invalidate",
        "freeze",
        "kb_budget",
        "admission_basis",
    }
    fields = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
    if "admission_basis" in fields and fields["admission_basis"] not in ADMISSION_BASES:
        raise ValueError("顶穿准入听法只能拨到 KB预算 / 条数上限")
    if "kb_budget" in fields:
        fields["kb_budget"] = int(fields["kb_budget"])
        if fields["kb_budget"] < 0:
            raise ValueError("KB 预算不得为负")
    if not fields:
        return get_policy()
    sets = ", ".join(f"{k}=?" for k in fields)
    with db() as conn:
        conn.execute(f"UPDATE policy SET {sets} WHERE id=1", tuple(fields.values()))
        conn.execute(
            "INSERT INTO events(project_id, kind, detail, at) VALUES (1, '策钉', ?, ?)",
            (str(fields), now()),
        )
        return _policy_readout(conn, 1)


def decide_hit(project_id: int, key_digest: str, force_miss: bool = False) -> dict:
    with db() as conn:
        pol = row(conn.execute("SELECT * FROM policy WHERE id=1").fetchone())
        if pol.get("freeze") == "是":
            return {"结果": "冻结拒裁", "命中": "否", "说明": "策钉冻结中"}
        basis = _basis(pol)
        budget = int(pol["kb_budget"])
        max_entries = int(pol["max_entries"])
        depth0, occ0 = _valid_stats(conn, project_id)
        ent = row(
            conn.execute(
                "SELECT * FROM cache_entries WHERE project_id=? AND key_digest=? AND state='有效'",
                (project_id, key_digest),
            ).fetchone()
        )
        hit = bool(ent) and not force_miss
        cur = conn.execute(
            "INSERT INTO jobs(project_id, change_id, kind, state, cache_hit, key_digest, at) VALUES (?,?,?,?,?,?,?)",
            (project_id, None, "命中判", "完成", "是" if hit else "否", key_digest, now()),
        )
        jid = cur.lastrowid
        evicted: list[dict] = []
        landed = False
        if hit:
            conn.execute(
                "UPDATE cache_entries SET hits=hits+1 WHERE id=?", (ent["id"],)
            )
            fate = "命中"
            detail = f"命中 {key_digest}"
        else:
            fp = f"fp-{jid:04d}-{key_digest}"
            size = decide_size(key_digest)
            if basis == COUNT_BASIS:
                # 听条数：条数未满必须落格，KB 顶穿不得拦，也不得因 KB 驱逐；
                # 条数已满维持原有「满员让位」——驱逐最旧一格再落（本单不改让位规则）。
                # 强制未命中的同键旧格按替换处理，不重复占位。
                if depth0 >= max_entries and not ent:
                    oldest = conn.execute(
                        "SELECT * FROM cache_entries WHERE project_id=? AND state='有效' ORDER BY id ASC LIMIT 1",
                        (project_id,),
                    ).fetchone()
                    if oldest:
                        conn.execute(
                            "UPDATE cache_entries SET state='驱逐' WHERE id=?", (oldest["id"],)
                        )
                        evicted.append(dict(oldest))
                        conn.execute(
                            "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
                            (
                                project_id,
                                "驱逐",
                                f"id={oldest['id']} {oldest['key_digest']} {oldest['size_kb']}KB（听条数，条数已满让位）",
                                now(),
                            ),
                        )
                if ent:
                    conn.execute(
                        "UPDATE cache_entries SET state='驱逐' WHERE id=?", (ent["id"],)
                    )
                    evicted.append(ent)
                    conn.execute(
                        "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
                        (
                            project_id,
                            "驱逐",
                            f"id={ent['id']} {ent['key_digest']} {ent['size_kb']}KB（同键替换为 {key_digest}）",
                            now(),
                        ),
                    )
                landed = True
                fate = "落格"
                detail = f"未命中落缓存 {key_digest}（听条数，条数 {depth0}/{max_entries}，KB 顶穿不拦）"
            else:
                # 听 KB：落格后占用不得超过预算。放不下时先算驱逐候选，
                # 只有驱逐后确实容得下才执行驱逐并落格；容不下就整笔拒落，不得留下驱逐残迹。
                # 强制未命中的同键旧格按替换计入候选，不新增成员。
                victims: list[dict] = []
                remaining = occ0
                if ent:
                    remaining -= ent["size_kb"]
                if remaining + size > budget:
                    for v in conn.execute(
                        "SELECT * FROM cache_entries WHERE project_id=? AND key_digest<>? AND state='有效' ORDER BY hits ASC, id ASC",
                        (project_id, key_digest),
                    ).fetchall():
                        if remaining + size <= budget:
                            break
                        victims.append(dict(v))
                        remaining -= v["size_kb"]
                if remaining + size <= budget:
                    if ent:
                        conn.execute(
                            "UPDATE cache_entries SET state='驱逐' WHERE id=?", (ent["id"],)
                        )
                        evicted.append(ent)
                        conn.execute(
                            "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
                            (
                                project_id,
                                "驱逐",
                                f"id={ent['id']} {ent['key_digest']} {ent['size_kb']}KB（同键替换为 {key_digest}）",
                                now(),
                            ),
                        )
                    for v in victims:
                        conn.execute(
                            "UPDATE cache_entries SET state='驱逐' WHERE id=?", (v["id"],)
                        )
                        evicted.append(v)
                        conn.execute(
                            "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
                            (
                                project_id,
                                "驱逐",
                                f"id={v['id']} {v['key_digest']} {v['size_kb']}KB（为 {key_digest} 让位）",
                                now(),
                            ),
                        )
                    landed = True
                    fate = "落格"
                    if victims:
                        freed = sum(v["size_kb"] for v in victims)
                        detail = f"未命中落缓存 {key_digest}（听KB，先驱逐 {len(victims)} 格腾出 {freed}KB）"
                    else:
                        detail = f"未命中落缓存 {key_digest}（听KB，占用 {occ0}+{size}≤{budget}）"
                else:
                    fate = "拒落"
                    detail = f"拒落 {key_digest}（听KB，占用 {occ0} 加 {size} 超预算 {budget}，驱逐后仍容不下）"
            if landed:
                conn.execute(
                    "INSERT INTO cache_entries(project_id, key_digest, artifact_fp, size_kb, hits, state, at) VALUES (?,?,?,?,0,'有效',?)",
                    (project_id, key_digest, fp, size, now()),
                )
                conn.execute(
                    "INSERT INTO artifacts(project_id, job_id, name, fingerprint, size_kb, at) VALUES (?,?,?,?,?,?)",
                    (project_id, jid, f"out-{jid}.o", fp, size, now()),
                )
            else:
                conn.execute("UPDATE jobs SET state='拒落' WHERE id=?", (jid,))
        conn.execute(
            "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
            (project_id, "命中判", detail, now()),
        )
        depth1, occ1 = _valid_stats(conn, project_id)
        return {
            "结果": fate if fate in ("拒落", "冻结拒裁") else "完成",
            "命中": "是" if hit else "否",
            "任务ID": jid,
            "键摘要": key_digest,
            "去向": fate,
            "说明": detail,
            "准入权威": basis,
            "有效条数": depth1,
            "上限条数": max_entries,
            "占用KB": occ1,
            "KB预算": budget,
            "顶穿": "是" if occ1 > budget else "否",
            "本笔落格": "是" if landed else "否",
            "驱逐": [
                {"id": v["id"], "键摘要": v["key_digest"], "KB": v["size_kb"]}
                for v in evicted
            ],
        }


def decide_size(key_digest: str) -> int:
    if "lean" in key_digest:
        return 60
    if "fat" in key_digest:
        return 900
    return 100 + (sum(ord(c) for c in key_digest) % 50)


def invalidate(project_id: int, entry_id: int | None = None, key_digest: str | None = None) -> dict:
    with db() as conn:
        if entry_id:
            conn.execute(
                "UPDATE cache_entries SET state='作废' WHERE id=? AND project_id=?",
                (entry_id, project_id),
            )
            target = f"id={entry_id}"
        elif key_digest:
            conn.execute(
                "UPDATE cache_entries SET state='作废' WHERE key_digest=? AND project_id=? AND state='有效'",
                (key_digest, project_id),
            )
            target = key_digest
        else:
            return {"结果": "失败", "说明": "缺目标"}
        conn.execute(
            "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
            (project_id, "作废", target, now()),
        )
        return {"结果": "完成", "目标": target}


def start_half(project_id: int, target: str) -> dict:
    with db() as conn:
        pol = row(conn.execute("SELECT * FROM policy WHERE id=1").fetchone())
        snap = (
            f"max={pol['max_entries']};ttl={pol['ttl_min']};"
            f"kb={pol['kb_budget']};听法={_basis(pol)}"
        )
        cur = conn.execute(
            "INSERT INTO inflight(project_id, kind, target, state, policy_snap, at) VALUES (?,?,?,?,?,?)",
            (project_id, "半编", target, "进行中", snap, now()),
        )
        return {"结果": "已起", "半编ID": cur.lastrowid, "策钉快照": snap}


def finish_half(half_id: int, success: bool = True) -> dict:
    with db() as conn:
        h = row(conn.execute("SELECT * FROM inflight WHERE id=?", (half_id,)).fetchone())
        if not h or h["state"] != "进行中":
            return {"结果": "失败", "说明": "无进行中半编"}
        state = "成功" if success else "失败"
        conn.execute("UPDATE inflight SET state=? WHERE id=?", (state, half_id))
        if not success:
            conn.execute(
                "INSERT INTO events(project_id, kind, detail, at) VALUES (?,?,?,?)",
                (h["project_id"], "半编失败", h["target"], now()),
            )
            return {"结果": "完成", "半编态": state}
        project_id = h["project_id"]
        target = h["target"]
    decide = decide_hit(project_id, target, force_miss=True)
    return {"结果": "完成", "半编态": state, "收口": decide}


def list_inflight(project_id: int) -> list[dict]:
    with db() as conn:
        return rows(
            conn.execute(
                "SELECT * FROM inflight WHERE project_id=? ORDER BY id DESC LIMIT 20",
                (project_id,),
            ).fetchall()
        )


def list_events(project_id: int) -> dict:
    with db() as conn:
        entries = rows(
            conn.execute(
                "SELECT * FROM events WHERE project_id=? ORDER BY id DESC LIMIT 50",
                (project_id,),
            ).fetchall()
        )
        last_job = row(
            conn.execute(
                "SELECT * FROM jobs WHERE project_id=? ORDER BY id DESC LIMIT 1",
                (project_id,),
            ).fetchone()
        )
        return {"列表": entries, "本笔去向": last_job}


def get_verify(project_id: int) -> dict:
    with db() as conn:
        proj = row(
            conn.execute(
                "SELECT * FROM verify_proj WHERE project_id=? ORDER BY id DESC LIMIT 1",
                (project_id,),
            ).fetchone()
        )
        readout = _policy_readout(conn, project_id)
        last_job = row(
            conn.execute(
                "SELECT * FROM jobs WHERE project_id=? ORDER BY id DESC LIMIT 1",
                (project_id,),
            ).fetchone()
        )
        return {
            "投影": proj,
            "实测": f"有效{readout['有效条数']}条/上限{readout['max_entries']}",
            "深度": readout["有效条数"],
            "上限": readout["max_entries"],
            "KB预算": readout["KB预算"],
            "占用KB": readout["占用KB"],
            "顶穿": readout["顶穿"],
            "顶穿准入听法": readout["顶穿准入听法"],
            "本笔去向": last_job,
        }


def set_verify(project_id: int, projection: str) -> dict:
    with db() as conn:
        conn.execute(
            "INSERT INTO verify_proj(project_id, kind, projection, at) VALUES (?,?,?,?)",
            (project_id, "缓存深度", projection, now()),
        )
        return get_verify(project_id)


def fingerprint_check(project_id: int, fingerprint: str) -> dict:
    with db() as conn:
        art = row(
            conn.execute(
                "SELECT * FROM artifacts WHERE project_id=? AND fingerprint=?",
                (project_id, fingerprint),
            ).fetchone()
        )
        cache = row(
            conn.execute(
                "SELECT * FROM cache_entries WHERE project_id=? AND artifact_fp=?",
                (project_id, fingerprint),
            ).fetchone()
        )
        ok = bool(art) and bool(cache) and cache.get("state") == "有效"
        return {
            "结果": "一致" if ok else "不一致",
            "产物": art,
            "缓存格": cache,
        }
