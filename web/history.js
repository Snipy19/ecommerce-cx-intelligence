const $ = id => document.getElementById(id);
const number = new Intl.NumberFormat("en-US", {maximumFractionDigits: 2});
const currency = new Intl.NumberFormat("pt-BR", {style:"currency", currency:"BRL"});
const rate = (n,d) => d ? (100*n/d).toFixed(2)+"%" : "Unavailable";
const views = {
  geography: ["Customer states", "Orders and payment totals by destination state. Late counts use eligible deliveries."],
  categories: ["Product categories", "Merchandise in BRL and item count by category."],
  sellers: ["Seller concentration", "Top ten sellers ranked separately each month by merchandise value in BRL."],
  payments: ["Payment methods", "Sum of payment records by method in BRL, including split payments."],
  duration: ["Delivery time", "Purchase to delivery in days. P90 is the 90th percentile."],
  ratings: ["Ratings by delivery outcome", "Review records grouped by score and delivery outcome. Missing delivery evidence is unassessed."],
  themes: ["Portuguese review themes", "Keyword matches in written feedback. One review may mention several themes. Low ratings are one or two stars."],
  cohorts: ["Customer retention", "Month is purchase activity, cohort is first delivered purchase month. Retention divides active buyers by the original cohort. Only observed activity appears."],
  segments: ["Customer segments", "Full history, independent of month. Recency uses days since last delivered purchase. High-value repeat buyers have multiple orders and top-quartile spend."]
};
let months = [], details, rows = [], page = 0, sortKey = "", direction = 1;
function inPeriod(row) {
  const first = $("month").value;
  const last = $("endMonth").value || first;
  return !row.month || !first || (row.month>=first && row.month<=last);
}
const selected = () => months.filter(inPeriod);
function syncRange(){
  const start=$("month").value;
  $("endMonth").disabled=!start;
  if(!start || $("endMonth").value<=start) $("endMonth").value="";
  for(const option of $("endMonth").options) option.disabled=Boolean(option.value && option.value<=start);
}
const sum = key => selected().reduce((total,row) => total + row[key], 0);
function node(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}
function scenario() {
  const share = $("share").valueAsNumber;
  const spend = $("spend").valueAsNumber;
  const count = sum("late") * share / 100;
  $("scenario").textContent = !Number.isFinite(count+spend) || share<0 || share>100 || spend<0
    ? "Enter a valid spend and a share between 0 and 100%."
    : count ? number.format(count)+" expected preventions · "+currency.format(spend/count)+" per prevention." : "No expected preventions for these inputs.";
}
function render() {
  const eligible = sum("eligible"), orders = sum("orders"), responses = sum("responses");
  const metrics = [
    ["Orders",number.format(orders)],["Merchandise",currency.format(sum("merchandise"))],
    ["Payments",currency.format(sum("payments"))],["Late deliveries",rate(sum("late"),eligible)],
    ["Average review",responses ? (sum("scores")/responses).toFixed(2)+" / 5" : "Unavailable"],
    ["Freight",currency.format(sum("freight"))],["Average order",currency.format(sum("merchandise")/orders)],
    ["Cancellation rate",rate(sum("canceled"),orders)]
  ];
  $("cards").replaceChildren(...metrics.map(([name,value])=>{
    const item=node("article",name);
    item.className="card";
    item.append(node("strong",value));
    return item;
  }));
  $("status").textContent=number.format(eligible)+" eligible deliveries · "+number.format(responses)+" review records";
  const periods=selected();
  const previous=months[months.indexOf(periods[0])-1];
  const peak=periods.filter(r=>r.eligible>=100).sort((a,b)=>b.late/b.eligible-a.late/a.eligible)[0];
  $("insight").textContent=periods.length===1 && previous?.eligible && eligible
    ? "Change from "+previous.month+": "+(100*(sum("late")/eligible-previous.late/previous.eligible)).toFixed(2)+" percentage points."
    : peak ? "Highest late share among months with at least 100 eligible deliveries: "+peak.month+" ("+rate(peak.late,peak.eligible)+"). Inspect state volumes before attributing a cause." : "Limited coverage for this period.";
  const metric=$("measure").value;
  const value=row=>{
    if(metric==="reviews")return row.responses ? row.scores/row.responses : null;
    if(metric==="late")return row.eligible ? 100*row.late/row.eligible : null;
    if(metric==="canceled")return row.orders ? 100*row.canceled/row.orders : null;
    return row[metric];
  };
  const format=n=>{
    if(n===null)return "Unavailable";
    if(["payments","merchandise"].includes(metric))return currency.format(n);
    return number.format(n)+(["late","canceled"].includes(metric)?"%":"");
  };
  const maximum=Math.max(1,...periods.map(value));
  $("insight").hidden=metric!=="late";
  $("trend").replaceChildren(...periods.map(row=>{
    const line=node("div",""), track=node("span",""), bar=node("span","");
    track.className="track";
    const measure=value(row);
    bar.style.width=(100*measure/maximum)+"%";
    track.append(bar);
    const button=node("button",row.month);
    button.onclick=()=>{ $("month").value=row.month; $("endMonth").value=""; update(); };
    line.append(button,track,node("span",format(measure)));
    return line;
  }));
  scenario();
  economics();
  investigation();
  $("answer").textContent=answerQuestion();
  renderTable();
  document.dispatchEvent(new Event("periodchange"));
}
function renderTable(){
  const view=$("dimension").value;
  const term=$("search").value.trim().toLowerCase();
  $("definition").textContent=views[view][1];
  rows=details[view].filter(row=>inPeriod(row)
    && Object.values(row).join(" ").toLowerCase().includes(term));
  if(view==="cohorts") rows=rows.map(r=>({...r,retention_pct:100*r.active/r.acquired}));
  if(view==="geography") rows=rows.map(r=>({...r,late_pct:r.eligible?100*r.late/r.eligible:null}));
  if(sortKey) rows.sort((a,b)=>{
    const left=a[sortKey], right=b[sortKey];
    if(left===null || right===null)return Number(left===null)-Number(right===null);
    return direction*(typeof left==="number" ? left-right : left.localeCompare(right));
  });
  const table=$("table");
  table.replaceChildren();
  if(rows.length){
    const header=table.createTHead().insertRow();
    for(const key of Object.keys(rows[0])){
      const th=node("th","");
      const button=node("button",({sum:"Merchandise BRL",size:"Items"})[key] || key.replaceAll("_"," "));
      button.onclick=()=>{direction=sortKey===key?-direction:1; sortKey=key; page=0; renderTable();};
      th.append(button);
      header.append(th);
    }
    const body=table.createTBody();
    for(const record of rows.slice(page*10,page*10+10)){
      const tr=body.insertRow();
      for(const value of Object.values(record)) tr.insertCell().textContent=typeof value==="number"?number.format(value):value??"Unavailable";
    }
  }
  $("back").disabled=page===0;
  $("next").disabled=(page+1)*10>=rows.length;
  $("download").disabled=!rows.length;
  $("page").textContent=rows.length?"Page "+(page+1)+" of "+Math.ceil(rows.length/10):"No matching rows";
}
function download(data,name){
  if(!data.length)return;
  const quote=value=>'"'+String(value??"").replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"';
  const csv=[Object.keys(data[0]),...data.map(Object.values)].map(line=>line.map(quote).join(",")).join("\r\n");
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob([csv],{type:"text/csv"}));
  link.download="olist-"+name+".csv";
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
function update(){
  page=0;
  sortKey="";
  syncRange();
  const url=new URL(location.href);
  for(const [key,id] of Object.entries({month:"month",end:"endMonth",measure:"measure",view:"dimension"})){
    url.searchParams.set(key,$(id).value);
  }
  history.pushState(null,"",url);
  render();
}
function restore(){
  const params=new URLSearchParams(location.search);
  $("dimension").value=Object.hasOwn(views,params.get("view"))?params.get("view"):"geography";
  $("month").value=months.some(row=>row.month===params.get("month"))?params.get("month"):"";
  $("endMonth").value=params.get("end")||"";
  $("measure").value=params.get("measure")||"late";
  if(!$("measure").value)$("measure").value="late";
  syncRange();
  $("search").value="";
  page=0;
  sortKey="";
  render();
}
function theme(dark){
  document.documentElement.classList.toggle("dark",dark);
  const toggle=$("theme");
  toggle.title=dark?"Switch to light mode":"Switch to dark mode";
  toggle.setAttribute("aria-label",toggle.title);
}
try{theme(localStorage.getItem("cx-theme")==="dark");}catch{theme(false);}
$("theme").onclick=()=>{
  const dark=!document.documentElement.classList.contains("dark");
  theme(dark);
  try{localStorage.setItem("cx-theme",dark?"dark":"light");}catch{}
};
async function fetchData(name){
  const response=await fetch("data/olist-"+name+".json");
  if(!response.ok)throw Error("Data unavailable");
  return response.json();
}
async function init(){
  try{
    const [historyData, breakdowns, model]=await Promise.all(["monthly","breakdowns","delay"].map(fetchData));
    months=historyData.months;
    details=breakdowns;
    for(const row of months){
      $("month").add(new Option(row.month,row.month));
      $("endMonth").add(new Option(row.month,row.month));
    }
    for(const [key,[label]] of Object.entries(views))$("dimension").add(new Option(label,key));
    $("quality").textContent=number.format(details.quality.repeat_delivered_buyers)+" of "+number.format(details.quality.delivered_buyers)+" delivered-order customers purchased more than once.";
    $("model").textContent="Historical risk benchmark: ROC-AUC "+model.roc_auc.toFixed(3)+". The validation threshold produced "+number.format(model.confusion_matrix[0][1])+" false positives on the later test set. Keep it out of automatic routing.";
    fetchData("reviews").then(result=>{
      $("reviews").textContent="Language check: "+result.language_sample.pt+" of "+result.language_sample_size+
        " sampled long reviews were classified as Portuguese. On "+number.format(result.test_count)+
        " later reviews, the text model reached "+result.proxy_macro_f1.toFixed(3)+
        " macro-F1 for low versus high star ratings. Ratings are sentiment proxies. Three-star reviews were excluded.";
    }).catch(()=>{$("reviews").textContent="Review evaluation unavailable.";});
    restore();
    window.onpopstate=restore;
    $("month").onchange=$("endMonth").onchange=$("measure").onchange=update;
    $("dimension").onchange=()=>{$("search").value="";update();};
    $("search").oninput=()=>{page=0;renderTable();};
    $("share").oninput=$("spend").oninput=$("eventCost").oninput=()=>{scenario();economics();};
    $("question").onchange=()=>{$("answer").textContent=answerQuestion();};
    $("severity").onchange=investigation;
    $("back").onclick=()=>{page--;renderTable();};
    $("next").onclick=()=>{page++;renderTable();};
    $("reset").onclick=()=>{$("measure").value="late";$("severity").value="";$("search").value="";$("month").value="";$("dimension").value="geography";update();};
    $("export").disabled=false;
    $("export").onclick=()=>download(selected(),"monthly");
    $("download").onclick=()=>download(rows,$("dimension").value);
  }catch{
    $("status").textContent="Historical data unavailable. Refresh to retry.";
    document.querySelectorAll("main input,main select,main button").forEach(control=>control.disabled=true);
  }
}
init();
if(!matchMedia("(prefers-reduced-motion: reduce)").matches) import("./emblem.js");
