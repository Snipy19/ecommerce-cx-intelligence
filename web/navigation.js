const guide = document.querySelector("#guide");
const launcher = document.querySelector("#guide-launch");
const seenKey = "cx-guide-seen";
const steps = [
  ["Try the support simulation", "Start with a fictional Indian order. Select Analyze Ticket to check the routing decision and draft reply. Choose Next here for the historical Olist dashboard.", "simulation.html#copilot"],
  ["Find the drivers", "In Explore, choose Customer states or Ratings by delivery outcome. Sort a column, search the rows, or export the filtered table.", "explore"],
  ["Check a proposed intervention", "Review delivery signals and adjust the preventable share, pilot spend and cost per event. The modeled benefit changes with each input.", "pilot"],
  ["Take the evidence with you", "Reports includes the full Excel workbook and Power BI project. For fictional Indian support tickets, choose Support simulation in the navigation.", "reports"]
];
let current = 0;

function showStep(index) {
  current = index;
  const [heading, description, target] = steps[index];
  document.querySelector("#step-title").textContent = heading;
  document.querySelector("#step-body").textContent = description;
  document.querySelector("#step-count").textContent = "Dashboard guide · " + (index+1) + " of " + steps.length;
  document.querySelector("#step-prev").disabled = index === 0;
  document.querySelector("#step-next").textContent = index === steps.length-1 ? "Finish" : "Next";
  const link = document.querySelector("#step-link");
  link.href = index === 0 ? target : "#" + target;
  link.textContent = index === 0 ? "Start simulation →" : "Go to this section →";
}

function openGuide() {
  showStep(0);
  guide.showModal();
  try { localStorage.setItem(seenKey, "yes"); } catch {}
}
launcher.onclick = openGuide;
document.querySelector("#step-next").onclick = () => {
  if (current === steps.length-1) guide.close();
  else showStep(current+1);
};
document.querySelector("#step-prev").onclick = () => showStep(current-1);
document.querySelector("#guide-close").onclick = () => guide.close();
document.querySelector("#step-link").onclick = () => {
  guide.close();
  document.getElementById(steps[current][2])?.focus({preventScroll:true});
};
guide.onclose = () => launcher.focus({preventScroll:true});
try {
  if (!localStorage.getItem(seenKey) && !location.hash && !location.search) openGuide();
} catch {
  // Keep manual access in browsers with storage disabled.
}

function syncNavigation() {
  if (location.hash === "#method") document.querySelector("#method").open = true;
  for (const link of document.querySelectorAll("header nav a[href^='#']")) {
    if (link.hash === location.hash) link.setAttribute("aria-current","location");
    else link.removeAttribute("aria-current");
  }
}
window.addEventListener("hashchange",syncNavigation);
syncNavigation();
