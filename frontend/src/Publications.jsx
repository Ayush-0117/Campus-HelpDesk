import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Badge } from "./Badge.jsx";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";
import { useIncidentMutation } from "./incidentForms.js";

const types = ["Announcement","Outage","Maintenance","Investigation update","Restoration update","Urgent alert"];
const reportLabels = {verified_start:"Verified start",root_cause:"Confirmed root cause",resolution_actions:"Resolution actions",
  preventive_steps:"Prevention and follow-up",service:"Service",area:"Affected area",unique_reporters:"Distinct reporters",restored_at:"Verified restoration"};

function Article({ item }) {
  return <article className="mt-4 max-w-[720px] rounded-xl border p-5">
    <h2 className="text-xl font-semibold">{item.headline}</h2>
    <p className="mt-1 text-sm">{item.notice_type ? <Badge value={item.notice_type} /> : item.kind} · {item.published_at ? new Date(item.published_at).toLocaleString() : "Draft"}</p>
    <p className="mt-4 whitespace-pre-wrap break-words">{item.body}</p>
    {item.kind === "Report" && <dl className="mt-3 grid gap-2">{Object.entries(item.report_fields || {}).map(([key,value])=>
      <div key={key}><dt>{reportLabels[key] || key}</dt><dd className="whitespace-pre-wrap">{value}</dd></div>)}</dl>}
  </article>;
}

export function PublicationList({ kind, editor=false }) {
  const [params,setParams]=useSearchParams();
  const actual=editor ? params.get("kind") || "Notice" : kind;
  const page=Number(params.get("page") || 1);
  const prefix=editor ? "/support/publications" : actual==="Report" ? "/reports" : "/notices";
  const query = useApi(editor ? "support/publications/" : "publications/",new URLSearchParams({kind:actual,page}).toString());
  return <><h1>{editor ? "Publications" : actual==="Report" ? "Reports" : "Notices"}</h1>
    {editor && <div className="mt-4 flex items-center gap-3"><label>Kind<select value={actual} onChange={e=>setParams({kind:e.target.value})}>
      <option>Notice</option><option>Report</option></select></label>
      <Link className="primary" to={prefix+"/new?kind="+actual}>Create draft</Link></div>}
    {!query.result ? <RequestState {...query} loading="Loading publications…" /> : <>
      <ul className="mt-5 divide-y">{query.result.items.map(item=><li className="py-3" key={item.id}>
        <Link className="font-semibold underline" to={prefix+"/"+item.id+"?kind="+actual}>{item.headline}</Link>
        <p className="mt-1 text-sm">{item.pinned ? "Pinned · " : ""}{editor ? <><Badge value={item.state} /> · {item.audience}</> : item.notice_type && <Badge value={item.notice_type} />}</p></li>)}</ul>
      {!query.result.items.length && <p>No {actual.toLowerCase()}s are available.</p>}
      {(page>1 || query.result.has_more) && <div className="flex gap-3">
        <button className="secondary" disabled={page<=1} onClick={()=>setParams({kind:actual,page:page-1})}>Previous</button>
        <button className="secondary" disabled={!query.result.has_more} onClick={()=>setParams({kind:actual,page:page+1})}>Next</button></div>}</>}
  </>;
}

export function PublicationDetail({kind,editor=false}) {
  const {id}=useParams();
  const [params]=useSearchParams();
  const result=useApi((editor ? "support/" : "")+`publications/${id}/`,new URLSearchParams({kind:editor ? params.get("kind") || "Notice" : kind}).toString());
  if (!result.result) return <RequestState {...result} loading="Loading publication…" />;
  return editor ? <Editor key={id+result.result.revision} item={result.result} refresh={result.retry}/> : <Article item={result.result}/>;
}

export function Editor({item,refresh}) {
  const [params]=useSearchParams();
  const navigate=useNavigate();
  const [kind,setKind]=useState(item?.kind || params.get("kind") || "Notice");
  const [audience,setAudience]=useState(item?.audience || "All");
  const [preview,setPreview]=useState(null);
  const mutation=useIncidentMutation();
  const [confirmed,setConfirmed]=useState(false);
  function readForm(e) {
    e.preventDefault();
    const form=new FormData(e.currentTarget);
    const values={kind,headline:form.get("headline"),body:form.get("body"),audience,department:form.get("department") || "",
      incident:form.get("incident") || "",pinned:form.has("pinned"),notice_type:form.get("notice_type") || "Announcement",
      expires_at:form.get("expires_at") ? new Date(form.get("expires_at")).toISOString() : null};
    if (kind==="Report") values.report_fields=Object.fromEntries(["verified_start","root_cause","resolution_actions","preventive_steps"].map(k=>[k,form.get(k)]));
    setPreview(values); setConfirmed(false);
  }
  function write(action) {
    mutation.submit(item ? "PATCH" : "POST",item ? `support/publications/${item.id}/` : "support/publications/",{
      action,expected_revision:item?.revision || 0,confirmed, ...(action==="archive" ? {} : {values:preview}),
    },(result)=>item ? refresh() : navigate(`/support/publications/${result.id}?kind=${kind}`));
  }
  const expiry=item?.expires_at ? new Date(item.expires_at) : null;
  const localExpiry=expiry ? new Date(expiry.getTime()-expiry.getTimezoneOffset()*60000).toISOString().slice(0,16) : "";
  return <div className="max-w-[720px]"><Link className="underline" to={"/support/publications?kind="+kind}>Back to publications</Link>
    <h1 className="mt-4">{item ? item.state+" "+kind.toLowerCase() : "Create draft"}</h1>
    {item?.state==="Archived" ? <Article item={item}/> : <>
      <form className="mt-4 grid gap-3" onSubmit={readForm} onChange={()=>setPreview(null)}>
        <label>Kind<select value={kind} disabled={!!item} onChange={e=>setKind(e.target.value)}><option>Notice</option><option>Report</option></select></label>
        <label>Headline<input name="headline" required maxLength={140} defaultValue={item?.headline}/></label>
        <label>Public summary<textarea name="body" required maxLength={5000} defaultValue={item?.body}/></label>
        <label>Audience<select value={audience} onChange={e=>setAudience(e.target.value)}>{["All","Students","Staff","Department"].map(v=><option key={v}>{v}</option>)}</select></label>
        {audience==="Department" && <label>Department<input name="department" required defaultValue={item?.department}/></label>}
        <label>Incident ID<input name="incident" required={kind==="Report"} defaultValue={item?.incident || params.get("incident") || ""}/></label>
        {kind==="Notice" ? <label>Notice type<select name="notice_type" defaultValue={item?.notice_type}>{types.map(v=><option key={v}>{v}</option>)}</select></label> :
          ["verified_start","root_cause","resolution_actions","preventive_steps"].map((key,i)=><label key={key}>{reportLabels[key]}
            <textarea name={key} required defaultValue={item?.report_fields?.[key] || (i<2 ? "Unknown" : "")}/></label>)}
        <label>Expiry<input type="datetime-local" name="expires_at" defaultValue={localExpiry}/></label>
        <label><input type="checkbox" name="pinned" defaultChecked={!!item?.pinned} className="!size-4 !min-h-0"/> Pin publication</label>
        <button className="secondary">Preview publication</button>
      </form>
      {preview && <><Article item={{...preview,report_fields:{...item?.report_fields,...preview.report_fields}}}/>
        <p>Audience · {audience} {preview.department}</p>
        {item && <label><input className="!size-4 !min-h-0" type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> I reviewed this public content and audience</label>}
        <div className="mt-3 flex flex-wrap gap-3">
          {item?.state!=="Published" && <button className="secondary" disabled={mutation.busy} onClick={()=>write("save")}>Save draft</button>}
          {item && <><button className="primary" disabled={!confirmed || mutation.busy} onClick={()=>write("publish")}>{item.state==="Published" ? "Publish correction" : "Publish"}</button>
            <button className="secondary" disabled={!confirmed || mutation.busy} onClick={()=>write("archive")}>Archive</button></>}
        </div></>}
      {mutation.error && <p role="alert">{mutation.error} {item && <button onClick={refresh}>Reload publication</button>}</p>}
    </>}
  </div>;
}
