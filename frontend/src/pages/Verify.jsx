import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Verify() {
  const [v, setV] = useState(null);
  const [proj, setProj] = useState("深度正常可复用");
  const [msg, setMsg] = useState("");
  const load = async () => setV(await api.verify(1));
  useEffect(() => { load().catch(console.error); }, []);
  const save = async () => {
    const r = await api.setVerify({ 工程ID: 1, 投影: proj });
    setV(r);
    setMsg(JSON.stringify(r, null, 2));
  };
  return (
    <div>
      <h1>对照屏</h1>
      <p className="lead">投影文案与实测：上限条数、有效条数、KB 预算、当前占用与顶穿准入听法。</p>
      <div className="row">
        <label>投影文案<input value={proj} onChange={(e) => setProj(e.target.value)} style={{minWidth:280}} /></label>
        <button onClick={save}>写入投影</button>
        <button className="secondary" onClick={load}>刷新</button>
      </div>
      {v && (
        <div className="kpi">
          <div className="cell"><div className="n">{v.上限}</div><div className="l">上限条数</div></div>
          <div className="cell"><div className="n">{v.深度}</div><div className="l">有效条数</div></div>
          <div className="cell"><div className="n">{v.KB预算}</div><div className="l">KB 预算</div></div>
          <div className="cell"><div className="n">{v.占用KB}</div><div className="l">当前占用 KB</div></div>
          <div className="cell"><div className="n" style={{fontSize:16}}>{v.顶穿准入听法}</div><div className="l">顶穿准入听法</div></div>
          <div className="cell"><div className="n" style={{fontSize:16}}>{v.顶穿}</div><div className="l">占用顶穿</div></div>
        </div>
      )}
      {v && (
        <div className="kpi">
          <div className="cell"><div className="n" style={{fontSize:16}}>{v.实测}</div><div className="l">实测摘要</div></div>
          <div className="cell"><div className="n" style={{fontSize:16}}>{v.投影?.projection || "-"}</div><div className="l">投影</div></div>
          <div className="cell"><div className="n" style={{fontSize:16}}>{v.本笔去向?.state || "-"}</div><div className="l">本笔去向</div></div>
        </div>
      )}
      {msg && <div className="msg">{msg}</div>}
    </div>
  );
}
