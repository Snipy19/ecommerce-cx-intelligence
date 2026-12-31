const $ = id => document.getElementById(id);
const formatter = new Intl.NumberFormat("en-US");
const brl = new Intl.NumberFormat("pt-BR", {style:"currency",currency:"BRL"});
let months = [];
function selected(){return months.filter(row => !$("month").value || row.month === $("month").value);}
function render(){
  const rows = selected();
  const sum = key => rows.reduce((total,row)=>total+row[key],0);
  const rate = (a,b) => b ? (100*a/b).toFixed(1)+"%" : "Unavailable";
  const metrics = [["Orders",formatter.format(sum("orders"))],["Merchandise value",brl.format(sum("merchandise"))],
    ["Recorded payments",brl.format(sum("payments"))],["Late deliveries",rate(sum("late"),sum("eligible"))],
    ["Average review",sum("responses")?(sum("scores")/sum("responses")).toFixed(2)+" / 5":"Unavailable"]];
  $("cards").replaceChildren(...metrics.map(([name,value])=>{
    const item=document.createElement("article");item.className="card";item.textContent=name;
    const number=document.createElement("strong");number.textContent=value;item.append(number);return item;
  }));
  $("trend").replaceChildren(...rows.map(row=>{
    const line=document.createElement("div"),bar=document.createElement("meter");
    bar.max=1;bar.value=row.eligible?row.late/row.eligible:0;bar.setAttribute("aria-label","Late delivery share for "+row.month);
    line.append(row.month,bar,rate(row.late,row.eligible));return line;
  }));
  $("status").textContent=formatter.format(sum("eligible"))+" eligible deliveries in the selected period.";
}
$("theme").onclick=()=>document.documentElement.classList.toggle("dark");
$("month").onchange=render;
$("export").onclick=()=>{
  const rows=selected(),keys=Object.keys(rows[0]);
  const csv=[keys,...rows.map(row=>keys.map(key=>row[key]))].map(values=>values.join(",")).join("\n");
  const link=document.createElement("a");link.href=URL.createObjectURL(new Blob([csv],{type:"text/csv"}));
  link.download="olist-monthly.csv";link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
async function init(){
  try{
    const response=await fetch("data/olist-monthly.json");
    if(!response.ok)throw Error("Data unavailable");
    months=(await response.json()).months;
    if(!months.length)throw Error("No periods available");
    for(const row of months)$("month").add(new Option(row.month,row.month));
    render();$("export").disabled=false;
  }catch(error){$("status").textContent="Historical data could not be loaded. Refresh to retry.";}
}
init();
