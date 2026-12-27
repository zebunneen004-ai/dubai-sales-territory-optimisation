const data = JSON.parse(document.getElementById("data").textContent);
const rules = makeRules(data);
const byId = (id) => document.getElementById(id);
const percent = (value) => Math.round(value * 100) + "%";
const number = (value) => Math.round(value).toLocaleString("en");
const LINK = "http://www.w3.org/2000/svg";
const slider = byId("moves"), picker = byId("area");
let chosen = data.stop, plan = rules.option(chosen), byHand = false, area = null;

function make(name, attributes = {}, text) {
  const element = document.createElement(name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
}
function draw(name, attributes, text) {
  const element = document.createElementNS(LINK, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
}
function shade(total, average) {
  const difference = total / average - 1;
  return difference < -0.25 ? "low2" : difference < -0.08 ? "low1" : difference <= 0.08 ? "mid" : difference <= 0.25 ? "high1" : "high2";
}

// Each label sits in the busiest part of its territory. Labels that would overlap move down.
function labels(plan, points) {
  const spots = rules.reps.map((rep) => {
    const mine = rules.areas.filter((one) => plan[one] === rep && data.areas[one].spot).map((one) => data.areas[one]);
    const weight = mine.reduce((sum, one) => sum + one.count + 0.01, 0);
    const middle = [0, 1].map((axis) => mine.reduce((sum, one) => sum + one.spot[axis] * (one.count + 0.01), 0) / weight);
    const far = (one) => (one.spot[0] - middle[0]) ** 2 + (one.spot[1] - middle[1]) ** 2;
    const [x, y] = mine.reduce((best, one) => (far(one) < far(best) ? one : best)).spot;
    return { rep, x: Math.min(Math.max(x, 33), data.size[0] - 33), y };
  }).sort((a, b) => a.y - b.y || a.rep - b.rep);
  const placed = [];
  for (const spot of spots) {
    let hit;
    while ((hit = placed.filter((one) => Math.abs(one.x - spot.x) < 64 && Math.abs(one.y - spot.y) < 26)).length) {
      spot.y = Math.max(...hit.map((one) => one.y)) + 26;
    }
    placed.push(spot);
  }
  return placed.map(({ rep, x, y }) => {
    const tag = draw("g", { class: "tag", transform: "translate(" + x + "," + y + ")" });
    const text = draw("text", { y: 4.5 });
    text.append(draw("tspan", { class: "strong" }, data.reps[rep].replace("Rep ", "")), " " + number(points[rep]));
    tag.append(draw("rect", { x: -31, y: -12, width: 62, height: 24, rx: 12 }), text);
    return tag;
  });
}
function map(place, plan, marks) {
  const points = rules.totals(plan, "points"), average = rules.average(points);
  const shapes = rules.areas.filter((one) => data.areas[one].spot).map((one) => draw("use", {
    href: "#a" + one, "data-area": one, class: shade(points[plan[one]], average),
  }));
  const lines = data.between.filter(([a, b]) => plan[a] !== plan[b]).map(([, , line]) => line).join("");
  byId(place).replaceChildren(
    ...shapes, draw("path", { class: "border", d: lines + data.edge }),
    ...marks.map((one) => draw("use", { href: "#a" + one, class: "moved" })),
    ...(area && place === "after" ? [draw("use", { href: "#a" + area, class: "picked" })] : []),
    ...labels(plan, points),
  );
}

function today(now) {
  const rich = now.indexOf(Math.max(...now)), poor = now.indexOf(Math.min(...now));
  return data.reps[rich] + " has " + (now[rich] / now[poor]).toFixed(1) + " times the potential of " + data.reps[poor] + ".";
}
function headline(now, then, moved) {
  if (!moved.length) return today(now);
  const change = 1 - rules.gap(then) / rules.gap(now), team = "the gap between the team's highest and lowest rep";
  const areas = moved.length === 1 ? "1 area" : moved.length + " areas";
  return "Moving " + areas + (change >= 0 ? " cuts " + team + " by " + percent(change) : " makes " + team + " " + percent(-change) + " bigger") + ".";
}
function sure(moved) {
  if (byHand) return ["Your own version", "Nobody has checked if a better one exists."];
  if (!moved.length) return ["Today's plan", "Slide to move some areas."];
  const saved = data.options[chosen];
  if (!saved.proven) return ["Best found", "Not proven. The solver ran out of time."];
  return ["Proven best", "No plan with up to " + chosen + (chosen === 1 ? " move" : " moves") + " is fairer, under these estimates and rules."];
}
function row(cells, name = "td") {
  const line = make("tr");
  cells.forEach(([text, kind]) => line.append(make(name, kind ? { class: kind } : {}, text)));
  return line;
}
function repTable(now, then) {
  const countsNow = rules.totals(rules.today, "count"), counts = rules.totals(plan, "count");
  const most = Math.max(...now, ...then), even = rules.average(now);
  byId("reps").replaceChildren(...rules.reps.map((rep) => {
    const line = row([[data.reps[rep]], ["", "bars"], [number(now[rep]) + " → " + number(then[rep]), "n"], [number(countsNow[rep]) + " → " + number(counts[rep]), "n"]]);
    const bars = make("div", { class: "track" });
    bars.append(make("i", { class: "was", style: "width:" + 100 * now[rep] / most + "%" }), make("i", { class: "will", style: "width:" + 100 * then[rep] / most + "%" }), make("b", { style: "left:" + 100 * even / most + "%" }));
    line.children[1].append(bars);
    return line;
  }));
}
function moveTable(moved) {
  const saved = data.options[chosen];
  const order = byHand ? moved : saved.moves.map(([one]) => one);
  byId("none").hidden = moved.length > 0;
  byId("list").hidden = !moved.length;
  byId("changes").replaceChildren(row([["Area"], ["Rep"], ["Potential", "n"], ["Facilities", "n"], ...(byHand ? [] : [["When"]])], "th"),
    ...order.map((one, place) => row([[data.areas[one].name], [data.reps[rules.today[one]].replace("Rep ", "") + " → " + data.reps[plan[one]].replace("Rep ", ""), "pair"],
      [data.areas[one].points.toFixed(0), "n"], [number(data.areas[one].count), "n"], ...(byHand ? [] : [[saved.when[place]]])])));
}
function areaBox() {
  const box = byId("choose");
  picker.value = area || "";
  if (!area) return box.replaceChildren(make("p", { class: "soft" }, "Click an area on the \"After the moves\" map, or choose one here. You'll see who could take it."));
  const one = data.areas[area];
  const parts = [make("p", {}, one.name + ": " + data.reps[plan[area]] + ", " + one.points.toFixed(1) + " points, " + number(one.count) + (one.count === 1 ? " facility." : " facilities."))];
  const buttons = make("div", { class: "buttons" });
  const options = rules.choices(plan, area);
  for (const { rep, problem } of options.filter((option) => !option.problem)) {
    const button = make("button", { type: "button", class: "main" }, "Give it to " + data.reps[rep]);
    button.onclick = () => { plan = { ...plan, [area]: rep }; byHand = true; show(); };
    buttons.append(button);
  }
  parts.push(buttons);
  for (const { rep, problem } of options.filter((option) => option.problem)) parts.push(make("p", { class: "soft" }, "Not " + data.reps[rep] + ": " + problem + "."));
  if (!options.length) parts.push(make("p", { class: "soft" }, "It can't move now. No other rep has an area next to it."));
  box.replaceChildren(...parts);
}

function show() {
  const moved = rules.changed(plan), now = rules.totals(rules.today, "points"), then = rules.totals(plan, "points");
  const facilities = moved.reduce((sum, one) => sum + data.areas[one].count, 0), far = rules.furthest(plan);
  slider.value = chosen;
  byId("count").textContent = byHand ? "your own version" : chosen === data.stop ? chosen + " (recommended)" : chosen;
  byId("headline").textContent = headline(now, then, moved);
  byId("today").textContent = moved.length ? "Today " + today(now) : "Slide to move some areas and see what changes.";
  byId("gap").textContent = percent(rules.gap(then));
  byId("gapnote").textContent = "It is " + percent(rules.gap(now)) + " today. Smaller is fairer.";
  byId("moved").textContent = number(facilities);
  byId("movednote").textContent = "In " + moved.length + (moved.length === 1 ? " area." : " areas.");
  byId("far").textContent = percent(far);
  byId("farnote").textContent = far > data.strict ? "Over " + percent(data.strict) + ", the stricter rule." : "Within " + percent(data.strict) + ", the stricter rule.";
  [byId("sure").textContent, byId("surenote").textContent] = sure(moved);
  byId("reset").hidden = !byHand && chosen === data.stop;
  map("after", plan, moved);
  repTable(now, then);
  moveTable(moved);
  areaBox();
}

for (const id of ["now", "after"]) byId(id).setAttribute("viewBox", "0 0 " + data.size.join(" "));
picker.append(make("option", { value: "" }, "Choose an area"), ...rules.areas.map((one) => [data.areas[one].name, one]).sort((a, b) => a[0].localeCompare(b[0])).map(([name, one]) => make("option", { value: one }, name)));
picker.onchange = () => { area = Number(picker.value) || null; show(); };
slider.max = data.options.length - 1;
slider.oninput = () => { chosen = Number(slider.value); plan = rules.option(chosen); byHand = false; show(); };
byId("reset").onclick = () => { chosen = data.stop; plan = rules.option(chosen); byHand = false; area = null; show(); };
byId("after").onclick = (event) => {
  const mark = event.target.closest("[data-area]");
  if (mark) { area = Number(mark.dataset.area); show(); }
};
const tip = byId("tip");
function point(event) {
  const mark = event.pointerType === "mouse" && event.target.closest && event.target.closest("[data-area]");
  if (!mark) { tip.style.opacity = 0; return; }
  const one = data.areas[mark.dataset.area], held = mark.closest("#now") ? rules.today : plan;
  tip.replaceChildren(make("b", {}, one.name), data.reps[held[mark.dataset.area]] + ", " + one.points.toFixed(1) + " points, " + number(one.count) + " facilities");
  tip.style.opacity = 1;
  tip.style.left = Math.max(8, Math.min(event.clientX + 14, innerWidth - tip.offsetWidth - 8)) + "px";
  tip.style.top = Math.max(8, event.clientY - tip.offsetHeight - 12) + "px";
}
addEventListener("pointermove", point);
addEventListener("scroll", () => { tip.style.opacity = 0; }, { passive: true });
map("now", rules.today, []);
show();
