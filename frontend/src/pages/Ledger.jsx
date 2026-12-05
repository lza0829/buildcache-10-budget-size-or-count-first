import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Ledger() {
  const [d, setD] = useState({ 列表: [] });
  const load = async () => setD(await api.events(1));
  useEffect(() => { load().catch(console.error); }, []);
  return (
    <div>
      <h1>台账读</h1>
      <p className="lead">变更、命中、驱逐、作废、半编事件，以及本笔去向。</p>
      <div className="row"><button className="secondary" onClick={load}>刷新</button></div>
      {d.本笔去向?.id && (
        <div className="kpi">
          <div className="cell"><div className="n" style={{fontSize:16}}>{d.本笔去向.key_digest || "-"}</div><div className="l">本笔键摘要</div></div>
          <div className="cell"><div className="n" style={{fontSize:16}}>{d.本笔去向.state}</div><div className="l">本笔去向</div></div>
          <div className="cell"><div className="n" style={{fontSize:16}}>{d.本笔去向.cache_hit}</div><div className="l">缓存命中</div></div>
        </div>
      )}
      <div className="panel">
        <table>
          <thead><tr><th>ID</th><th>种类</th><th>详情</th><th>时间</th></tr></thead>
          <tbody>{d.列表.map((x) => (<tr key={x.id}><td>{x.id}</td><td>{x.kind}</td><td>{x.detail}</td><td>{x.at}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
