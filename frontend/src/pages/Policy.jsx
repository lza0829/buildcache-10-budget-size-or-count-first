import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Policy() {
  const [server, setServer] = useState(null);
  const [draft, setDraft] = useState(null);
  const [msg, setMsg] = useState("");
  const load = async () => {
    const p = await api.policy();
    setServer(p);
    setDraft(p);
  };
  useEffect(() => { load().catch(console.error); }, []);

  const dirty =
    draft &&
    server &&
    (String(draft.max_entries) !== String(server.max_entries) ||
      String(draft.kb_budget) !== String(server.KB预算) ||
      draft.admission_basis !== server.顶穿准入听法 ||
      String(draft.ttl_min) !== String(server.ttl_min) ||
      draft.auto_invalidate !== server.auto_invalidate ||
      draft.freeze !== server.freeze);

  const save = async () => {
    const r = await api.setPolicy({
      上限条数: +draft.max_entries,
      TTL分钟: +draft.ttl_min,
      自动作废: draft.auto_invalidate,
      冻结: draft.freeze,
      KB预算: +draft.kb_budget,
      顶穿准入听法: draft.admission_basis,
    });
    setServer(r);
    setDraft(r);
    setMsg(JSON.stringify(r, null, 2));
  };
  const revert = () => {
    setDraft(server);
    setMsg("已撤销未确认的改动，策钉与占用回到已落定值");
  };
  if (!server) return <div>加载中…</div>;
  return (
    <div>
      <h1>策钉页</h1>
      <p className="lead">缓存上限、TTL、自动作废、冻结、KB 预算与顶穿准入听法。</p>
      <div className="kpi">
        <div className="cell"><div className="n">{server.max_entries}</div><div className="l">上限条数</div></div>
        <div className="cell"><div className="n">{server.有效条数}</div><div className="l">有效条数</div></div>
        <div className="cell"><div className="n">{server.KB预算}</div><div className="l">KB 预算</div></div>
        <div className="cell"><div className="n">{server.占用KB}</div><div className="l">当前占用 KB</div></div>
        <div className="cell"><div className="n" style={{fontSize:16}}>{server.顶穿准入听法}</div><div className="l">顶穿准入听法</div></div>
        <div className="cell"><div className="n" style={{fontSize:16}}>{server.顶穿}</div><div className="l">占用顶穿</div></div>
      </div>
      {dirty && (
        <div className="msg">
          改预算未确认：当前草稿尚未落定，退出即作废；占用与策钉以右侧已落定值为准。
        </div>
      )}
      <div className="row">
        <label>上限条数<input type="number" value={draft.max_entries} onChange={(e) => setDraft({ ...draft, max_entries: e.target.value })} /></label>
        <label>KB预算<input type="number" value={draft.kb_budget} onChange={(e) => setDraft({ ...draft, kb_budget: e.target.value })} /></label>
        <label>顶穿准入听法
          <select value={draft.admission_basis} onChange={(e) => setDraft({ ...draft, admission_basis: e.target.value })}>
            <option value="KB预算">KB预算</option>
            <option value="条数上限">条数上限</option>
          </select>
        </label>
        <label>TTL分钟<input type="number" value={draft.ttl_min} onChange={(e) => setDraft({ ...draft, ttl_min: e.target.value })} /></label>
        <label>自动作废
          <select value={draft.auto_invalidate} onChange={(e) => setDraft({ ...draft, auto_invalidate: e.target.value })}>
            <option>是</option><option>否</option>
          </select>
        </label>
        <label>冻结
          <select value={draft.freeze} onChange={(e) => setDraft({ ...draft, freeze: e.target.value })}>
            <option>否</option><option>是</option>
          </select>
        </label>
        <button onClick={save}>保存并确认</button>
        <button className="secondary" onClick={revert}>撤销</button>
        <button className="secondary" onClick={load}>刷新</button>
      </div>
      {msg && <div className="msg">{msg}</div>}
    </div>
  );
}
