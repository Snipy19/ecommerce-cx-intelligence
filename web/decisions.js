// Deterministic questions use only aggregate data from the selected purchase period.
function answerQuestion() {
  const scoped = group => details[group].filter(row => inPeriod(row));
  const totals = (group, key, value) => {
    const sums = new Map();
    for (const row of scoped(group)) sums.set(row[key], (sums.get(row[key]) ?? 0) + row[value]);
    return sums;
  };
  const largest = map => [...map].sort((a,b) => b[1]-a[1])[0];
  const unavailable = "Insufficient observations. Select a broader period.";
  switch ($("question").value) {
    case "category": {
      const top = largest(totals("categories","category","sum"));
      return top ? top[0].replaceAll("_"," ")+" led item sales at "+currency.format(top[1])+" before freight." : unavailable;
    }
    case "region": {
      const eligible = totals("geography","customer_state","eligible");
      const late = totals("geography","customer_state","late");
      const top = largest([...eligible].filter(([,count])=>count>=100).map(([state,count])=>[state,late.get(state)/count]));
      return top ? top[0]+" had the highest late share among states with at least 100 eligible deliveries: "+rate(top[1],1)+" across "+number.format(eligible.get(top[0]))+" deliveries." : unavailable;
    }
    case "reviews": {
      const average = outcome => {
        const list = scoped("ratings").filter(row=>row.outcome===outcome);
        const count = list.reduce((n,row)=>n+row.reviews,0);
        return count ? (list.reduce((n,row)=>n+row.reviews*row.review_score,0)/count).toFixed(2)+" / 5 ("+number.format(count)+" reviews)" : "unavailable";
      };
      return "Late: "+average("Late")+". On time: "+average("On time")+". This comparison is descriptive.";
    }
    case "segment": {
      const top = largest(totals("segments","segment","paid"));
      return top[0]+" accounted for the highest total payments across the full history: "+currency.format(top[1])+".";
    }
    case "cancel":
      return number.format(sum("canceled"))+" cancellations out of "+number.format(sum("orders"))+" orders ("+rate(sum("canceled"),sum("orders"))+").";
    case "volume": {
      const current = selected().at(-1);
      const prior = months[months.indexOf(current)-1];
      if (!prior?.orders || new Date(current.month+"-01")-new Date(prior.month+"-01")>31*86400000) return unavailable;
      return current.month+" versus "+prior.month+": "+rate(current.orders-prior.orders,prior.orders)+" order growth. Boundary months may be partial.";
    }
  }
}

function investigation() {
  const signals = [];
  for (const row of selected()) {
    const index = months.indexOf(row);
    const prior = months.slice(Math.max(0,index-3),index);
    const eligible = prior.reduce((n,r)=>n+r.eligible,0);
    if (prior.length<3 || row.eligible<100 || eligible<300) continue;
    const baseline = prior.reduce((n,r)=>n+r.late,0)/eligible;
    const delta = row.late/row.eligible-baseline;
    if (delta<.02) continue;
    const severity = delta>=.05 ? "High" : "Watch";
    if ($("severity").value && $("severity").value!==severity) continue;
    signals.push({period:row.month, severity, eligible:row.eligible, late:row.late,
      baseline_pct:(100*baseline).toFixed(2), observed_pct:(100*row.late/row.eligible).toFixed(2),
      change_pp:(100*delta).toFixed(2), status:"Unconfirmed historical signal"});
  }
  $("signals").replaceChildren();
  for (const signal of signals) {
    const item=node("li",signal.period+" · "+signal.severity+" · "+signal.late+" late of "+signal.eligible+
      " deliveries · "+signal.observed_pct+"% versus "+signal.baseline_pct+"% baseline. ");
    const button=node("button","Inspect states");
    button.onclick=()=>{
      $("month").value=signal.period;
      $("endMonth").value="";
      $("dimension").value="geography";
      $("search").value="";
      update();
      $("explore").scrollIntoView();
    };
    item.append(button);
    $("signals").append(item);
  }
  if (!signals.length) $("signals").append(node("li","No qualifying signals in this selection."));
  $("incidentCSV").disabled=!signals.length;
  $("incidentCSV").onclick=()=>download(signals,"investigations");
}

function economics(){
  const share=$("share").valueAsNumber;
  const cost=$("eventCost").valueAsNumber;
  const spend=$("spend").valueAsNumber;
  $("economics").replaceChildren();
  $("benefitsCSV").disabled=true;
  if(![share,cost,spend].every(Number.isFinite)||share<0||share>100||cost<0||spend<0){
    $("economics").textContent="Enter nonnegative amounts and a valid percentage.";
    return;
  }
  const scenarios=[["Conservative",share/2],["Base",share],["Optimistic",Math.min(100,share*1.5)]].map(([label,value])=>{
    const gross=sum("late")*cost*value/100;
    const net=gross-spend;
    const roi=spend?rate(net,spend):"Unavailable";
    $("economics").append(node("p",label+" · "+number.format(value)+"% preventable · "+currency.format(gross)+" avoided cost · "+currency.format(net)+" net · ROI "+roi));
    return {period:[$("month").value,$("endMonth").value].filter(Boolean).join(" to ")||"All",scenario:label,late:sum("late"),cost_brl:cost,share_pct:value,spend_brl:spend,modeled_gross_brl:gross.toFixed(2),modeled_net_brl:net.toFixed(2),roi};
  });
  $("benefitsCSV").disabled=false;
  $("benefitsCSV").onclick=()=>download(scenarios,"modeled-benefit");
}
