// Item prices and order payments have different denominators. Keep their filters independent.
(() => {
  const cache = new Map();
  const names = {
    year:"Year", quarter:"Quarter", customer_state:"Customer state", seller_city:"Seller city",
    category:"Category", seller:"Seller by sales rank", payment:"Payment method",
    order_status:"Order status", delivery:"Delivery status", rating:"Lowest review rating",
    buyer:"Buyer history"
  };
  const fields = $("mix-filters");
  const grain = $("grain");
  let version = 0;
  let active = "";
  const quarter = month => "Q" + Math.ceil(Number(month.slice(5))/3);

  function change(key, value) {
    const url = new URL(location.href);
    if (key === "mix") {
      for (const name of Object.keys(names)) url.searchParams.delete(name);
    }
    if (value) url.searchParams.set(key,value);
    else url.searchParams.delete(key);
    url.hash = "mix";
    history.pushState(null,"",url);
    refresh();
  }

  function addFilter(key, options) {
    const label = node("label",names[key]);
    const select = document.createElement("select");
    select.id = "mix-" + key;
    select.add(new Option("All",""));
    for (const value of options) select.add(new Option(value.replaceAll("_"," "),value));
    select.onchange = () => change(key,select.value);
    label.append(select);
    fields.append(label);
  }

  async function refresh() {
    const request = ++version;
    const params = new URLSearchParams(location.search);
    const kind = params.get("mix");
    const items = kind === "items";
    grain.value = items || kind === "orders" ? kind : "";
    $("mix-actions").hidden = true;
    $("mix-bars").replaceChildren();
    $("mix-note").textContent = "";
    $("mix-total").textContent = "";
    if (active !== kind) {
      active = "";
      fields.replaceChildren();
    }
    if (!grain.value) return;
    if (!cache.has(kind)) {
      $("mix-total").textContent = "Loading comparison…";
      try {
        cache.set(kind,await fetchData(kind+"-mix"));
      } catch {
        if (request === version) $("mix-total").textContent = "Comparison unavailable. Choose another analysis or retry.";
        return;
      }
    }
    if (request !== version) return;
    const {labels,rows} = cache.get(kind);
    const dims = Object.keys(labels).slice(1);
    if (!active) {
      addFilter("year",new Set(labels.month.map(m=>m.slice(0,4))));
      addFilter("quarter",["Q1","Q2","Q3","Q4"]);
      for (const key of dims) addFilter(key,labels[key]);
      active = kind;
    }
    const filters = {};
    for (const select of fields.querySelectorAll("select")) {
      const key = select.id.slice(4);
      select.value = params.get(key) || "";
      if (!select.value) select.value = "";
      else filters[key] = select.value;
    }
    const codes = dims.map(key=>labels[key].indexOf(filters[key]));
    const totals = labels.month.map(month => {
      if (!inPeriod({month}) || (filters.year && !month.startsWith(filters.year)) ||
          (filters.quarter && quarter(month)!==filters.quarter)) return null;
      return {month,count:0,cents:0};
    });
    for (const row of rows) {
      const total = totals[row[0]];
      if (!total || codes.some((code,i)=>code>=0 && row[i+1]!==code)) continue;
      total.count += row.at(-2);
      total.cents += row.at(-1);
    }
    const results = totals.filter(t=>t?.count);
    const count = results.reduce((s,t)=>s+t.count,0);
    const cents = results.reduce((s,t)=>s+t.cents,0);
    const measure = items ? "merchandise" : "payments";
    $("mix-note").textContent = items
      ? "Merchandise excludes freight. City refers to the seller. Seller numbers rank full-period merchandise sales."
      : "Each order counts once. Multiple means more than one payment method. Buyer history uses all delivered orders.";
    $("mix-total").textContent = count
      ? number.format(count)+" "+kind+" · "+currency.format(cents/100)+" "+measure+" · months with matches"
      : "No matches. Broaden the filters or purchase period.";
    const peak = Math.max(1,...results.map(t=>t.cents));
    for (const t of results) {
      const line = node("div","");
      const track = node("span","");
      track.className = "track";
      const bar = node("span","");
      bar.style.width = (100*t.cents/peak)+"%";
      track.append(bar);
      line.append(node("span",t.month),track,node("span",number.format(t.count)+" · "+currency.format(t.cents/100)));
      $("mix-bars").append(line);
    }
    $("mix-actions").hidden = false;
    $("mix-download").disabled = !count;
    $("mix-download").onclick = () => download(results.map(t=>({
      month:t.month,...filters,[kind]:t.count,[measure+"_brl"]:(t.cents/100).toFixed(2)
    })),kind+"-comparison");
    $("mix-copy").textContent = "Copy filtered link";
  }
  $("mix-copy").onclick = async () => {
    const url = new URL(location.href);
    url.hash = "mix";
    try {
      await navigator.clipboard.writeText(url.href);
      $("mix-copy").textContent = "Link copied";
    } catch {
      window.prompt("Copy this filtered link",url.href);
    }
  };
  grain.onchange = () => change("mix",grain.value);
  $("mix-clear").onclick = () => change("mix",grain.value);
  $("reset").addEventListener("click",()=>{
    const url = new URL(location.href);
    url.searchParams.delete("mix");
    for (const key of Object.keys(names)) url.searchParams.delete(key);
    history.replaceState(null,"",url);
    refresh();
  });
  document.addEventListener("periodchange",refresh);
  if (months.length) refresh();
})();
