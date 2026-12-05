import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Cache() {
  const [d, setD] = useState({ 列表: [] });
  const load = async () => setD(await api.cache(1));
  useEffect(() => { load().catch(console.error); }, []);
  return (
    <div>
      <h1>缓存格</h1>
      <p className="lead">有效 / 作废 / 驱逐条目与占用。</p>
      <div className="row"><button className="secondary" onClick={load}>刷新</button></div>
      <div className="kpi">
        <div className="cell"><div className="n">{d.上限条数}</div><div className="l">上限条数</div></div>
        <div className="cell"><div className="n">{d.有效条数}</div><div className="l">有效条数</div></div>
        <div className="cell"><div className="n">{d.KB预算}</div><div className="l">KB 预算</div></div>
        <div className="cell"><div className="n">{d.占用KB}</div><div className="l">当前占用 KB</div></div>
        <div className="cell"><div className="n" style={{fontSize:16}}>{d.顶穿准入听法}</div><div className="l">顶穿准入听法</div></div>
        <div className="cell"><div className="n" style={{fontSize:16}}>{d.顶穿}</div><div className="l">占用顶穿</div></div>
      </div>
      <div className="panel">
        <table>
          <thead><tr><th>ID</th><th>键摘要</th><th>产物指纹</th><th>KB</th><th>命中次数</th><th>态</th></tr></thead>
          <tbody>{d.列表.map((x) => (<tr key={x.id}><td>{x.id}</td><td>{x.key_digest}</td><td>{x.artifact_fp}</td><td>{x.size_kb}</td><td>{x.hits}</td><td>{x.state}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
