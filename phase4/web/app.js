// app.js: the whole page. every number comes from our flask app (app.py),
// which loads the saved phase 2 models, nothing is hardcoded in here

// rough.js = the hand drawn sketchy look on the map, bars, year chart and the circle around the number
// NOT ours, its a library: https://roughjs.com by Preet Shihn, MIT license (see assets/rough-LICENSE.txt)
// saved a local copy in assets/ so the page works w no internet
import rough from "./assets/rough.js";

const gen = rough.generator();

/* ---------- small helpers i use everywhere ---------- */
function $(selector) {
  return document.querySelector(selector);
}

// "NORTH" -> "North"
function niceDist(name) {
  return name[0] + name.slice(1).toLowerCase();
}

// big numbers get rounded, small ones keep 1 decimal (1.4 days is more useful than 1 day)
function fmt(n) {
  if (n >= 10) return Math.round(n).toString();
  return (Math.round(n * 10) / 10).toString();
}

function days(n) {
  if (fmt(n) === "1") return "1 day";
  return fmt(n) + " days";
}

/* ---------- page state ---------- */
let options = null;        // /api/options: districts, months, categories, chips, bubbles, scores
let currentAnswer = null;  // saved prediction for whatever ticket is on the form rn
let gapData = null;        // gap by year for the picked chip
let gapType = "All requests";
const catLabels = {};      // category name -> plain english label for the dropdown

// the ticket on the form. month is 1..12
const ticket = { district: "NORTH", type: "Violations & Inspections", month: 12 };

/* ---------- talking to app.py ---------- */
// if flask sends back a 400/500 it has a short plain message, so throw that and the page can show it
async function fetchJson(url, settings) {
  const res = await fetch(url, settings);
  if (!res.ok) {
    const msg = await res.text();
    throw new Error(msg || "server said " + res.status);
  }
  return res.json();
}

// ask the models about one ticket (district + category + month)
function getPrediction(district, category, month) {
  return fetchJson("/api/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ district: district, category: category, month: month }),
  });
}

// slowest district minus fastest, for each year
function getGap(category) {
  return fetchJson("/api/gap?category=" + encodeURIComponent(category));
}

// look up the current ticket and redraw everything.
// askNo is so if u click fast only the newest answer gets drawn (an older one finishing late cant overwrite it)
let askNo = 0;
let gapNo = 0;
let gapBroken = false;

async function update(scroll) {
  askNo++;
  const myNo = askNo;
  try {
    const answer = await getPrediction(ticket.district, ticket.type, ticket.month);
    if (myNo !== askNo) return;
    currentAnswer = answer;
    render();
    // if the year chart broke earlier, try it again now that the server is back
    if (gapBroken) loadGap();
  } catch (e) {
    if (myNo !== askNo) return;
    showError(e);
  }
  if (scroll) $("#answer").scrollIntoView({ block: "start" });
}

// short message in the result area instead of a broken page
function showError(e) {
  currentAnswer = null;
  $("#days").textContent = "?";
  $("#unit").textContent = "";
  $("#say").textContent = "Couldn't get a prediction right now. Check that app.py is still running, then try again. (" + e.message + ")";
  for (const id of ["#slow", "#city", "#fast"]) {
    $(id).textContent = "?";
    $(id).className = "thin";
  }
  $("#bars").innerHTML = "";
  drawLoop();
}

/* ---------- the form ---------- */
// fill the 3 dropdowns. categories go alphabetical by their plain label so ppl can find theirs, "Other" goes last
function setupForm() {
  for (const c of options.categories) {
    catLabels[c.category] = c.label;
  }

  const cats = [];
  let hasOther = false;
  for (const c of options.categories) {
    if (c.category === "Other") hasOther = true;
    else cats.push(c.category);
  }
  cats.sort((a, b) => catLabels[a].localeCompare(catLabels[b]));
  if (hasOther) cats.push("Other");

  let districtHtml = "";
  for (const d of options.districts) {
    districtHtml += `<option value="${d}">${niceDist(d)}</option>`;
  }
  $("#district").innerHTML = districtHtml;

  let typeHtml = "";
  for (const c of cats) {
    typeHtml += `<option value="${c}">${catLabels[c]}</option>`;
  }
  $("#type").innerHTML = typeHtml;

  let monthHtml = "";
  for (const m of options.months) {
    monthHtml += `<option value="${m.month}">${m.name}</option>`;
  }
  $("#month").innerHTML = monthHtml;

  $("#district").value = ticket.district;
  $("#type").value = ticket.type;
  $("#month").value = ticket.month;

  // changing any dropdown updates right away, no need to hit the button
  $("#district").addEventListener("change", e => {
    ticket.district = e.target.value;
    update();
  });
  $("#type").addEventListener("change", e => {
    ticket.type = e.target.value;
    update();
  });
  $("#month").addEventListener("change", e => {
    ticket.month = Number(e.target.value);
    update();
  });

  // the button does the same thing but also scrolls down to the answer
  $("#ticket").addEventListener("submit", e => {
    e.preventDefault();
    update(true);
  });
}

/* ---------- shading helpers (map, bars and legend all use these so they match) ---------- */
// what really happened: typical (median) wait on past tickets per district
function pastWaits() {
  const w = {};
  for (const row of currentAnswer.allDistricts) w[row.district] = row.pastMedian;
  return w;
}

// what the model predicts for every district, same category + month
function modelWaits() {
  const w = {};
  for (const row of currentAnswer.allDistricts) w[row.district] = row.days;
  return w;
}

// 0 = as fast as the fastest district, 1 = 3.5x slower or more.
// compared to the fastest instead of min..max so a type where every district is close (potholes) stays pale
function darkness(wait, fastest) {
  return Math.min(1, (wait / fastest - 1) / 2.5);
}

// "where you live barely matters" if the slowest is under 1.5x the fastest, or under a day apart
// (potholes are like 1.2 vs 2 days, big ratio but nobody cares abt 18 hours)
function isFlat(w) {
  const vals = Object.values(w);
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  return hi / lo < 1.5 || hi - lo < 1;
}

// mix light green -> dark green. level 0 = light, 1 = dark
function shade(level) {
  const light = [230, 241, 235];
  const dark = [37, 107, 76];
  const r = Math.round(light[0] + (dark[0] - light[0]) * level);
  const g = Math.round(light[1] + (dark[1] - light[1]) * level);
  const b = Math.round(light[2] + (dark[2] - light[2]) * level);
  return `rgb(${r},${g},${b})`;
}

// rough.js gives back a shape object, this turns it into svg <path> text so i can put it in innerHTML
function inkSvg(shape) {
  let out = "";
  for (const p of gen.toPaths(shape)) {
    out += `<path d="${p.d}" stroke="${p.stroke}" stroke-width="${p.strokeWidth}" fill="${p.fill || "none"}"/>`;
  }
  return out;
}

// make an svg element + set a bunch of attributes at once (normal createElement doesnt work for svg)
function makeSvgEl(tag, attrs) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const key in attrs) el.setAttribute(key, attrs[key]);
  return el;
}

/* ---------- map ---------- */
let shapes = null;

// is (x,y) inside the polygon? ray casting: go right from the point and count
// how many edges u cross. odd = inside, even = outside
function insideRing(x, y, ring) {
  let inside = false;
  for (let i = 0; i < ring.length; i++) {
    const a = ring[i];
    const b = ring[(i + ring.length - 1) % ring.length]; // previous point, wraps around to the end
    const crossesY = (a[1] > y) !== (b[1] > y);
    if (crossesY) {
      // x where this edge hits our y
      const edgeX = a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]);
      if (x < edgeX) inside = !inside;
    }
  }
  return inside;
}

// distance from (x,y) to the closest edge of the polygon.
// for each edge find the closest point on it (t goes 0..1 along the edge), measure, keep the smallest
function distToEdge(x, y, ring) {
  let best = Infinity;
  for (let i = 0; i < ring.length; i++) {
    const a = ring[(i + ring.length - 1) % ring.length];
    const b = ring[i];
    const dx = b[0] - a[0];
    const dy = b[1] - a[1];
    const lenSq = dx * dx + dy * dy || 1; // || 1 so 2 of the same point dont divide by 0
    let t = ((x - a[0]) * dx + (y - a[1]) * dy) / lenSq;
    t = Math.max(0, Math.min(1, t));
    const d = Math.hypot(x - (a[0] + t * dx), y - (a[1] + t * dy));
    if (d < best) best = d;
  }
  return best;
}

// where to put the district name. the center of the shape didnt work (some districts r bent so
// their center lands in the neighbor), so i try every point on a 5px grid and keep the one w the most room.
// a name needs ~30px on each side, so i check it flat (left/right) and turned sideways (up/down)
function findLabelSpot(ring) {
  let flat = null, flatRoom = -1;        // best spot for the name written normally
  let up = null, upRoom = -1;            // best spot for the name turned sideways
  let backup = ring[0], backupRoom = -1; // roomiest point overall, in case no whole name fits

  for (let x = 0; x < 560; x += 5) {
    for (let y = 0; y < 560; y += 5) {
      if (!insideRing(x, y, ring)) continue;
      const room = distToEdge(x, y, ring);
      if (room > backupRoom) {
        backupRoom = room;
        backup = [x, y];
      }
      if (insideRing(x - 30, y, ring) && insideRing(x + 30, y, ring)) {
        const r = Math.min(room, distToEdge(x - 30, y, ring), distToEdge(x + 30, y, ring));
        if (r > flatRoom) {
          flatRoom = r;
          flat = [x, y];
        }
      }
      if (insideRing(x, y - 30, ring) && insideRing(x, y + 30, ring)) {
        const r = Math.min(room, distToEdge(x, y - 30, ring), distToEdge(x, y + 30, ring));
        if (r > upRoom) {
          upRoom = r;
          up = [x, y];
        }
      }
    }
  }

  // if the flat spot is way off from the fattest point, the name is stuck in some little side piece
  // of the district, so turn it sideways instead (only lovejoy does this, its a skinny strip)
  const flatIsFar = flat && Math.hypot(flat[0] - backup[0], flat[1] - backup[1]) > backupRoom * 2;
  if (up && (!flat || flatIsFar)) return { x: up[0], y: up[1], turn: true };
  if (flat) return { x: flat[0], y: flat[1], turn: false };
  return { x: backup[0], y: backup[1], turn: false };
}

// area of a polygon (shoelace formula), only used to find each district's biggest piece
function ringArea(ring) {
  let area = 0;
  for (let i = 0; i < ring.length; i++) {
    const p = ring[i];
    const q = ring[(i + 1) % ring.length];
    area += p[0] * q[1] - q[0] * p[1];
  }
  return Math.abs(area / 2);
}

// council district outlines (Buffalo Open Data, "Council Districts 2022"), saved in assets/
// turns lon/lat into x/y that fits a 560x560 box, and works out each label spot once
async function loadMap() {
  const geo = await fetchJson("assets/districts.geojson");
  // squish longitude bc at buffalo's latitude a degree of lon is shorter than a degree of lat
  const lonScale = Math.cos(42.9 * Math.PI / 180);

  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  const districts = [];
  for (const f of geo.features) {
    const rings = [];
    for (const ring of f.geometry.coordinates.flat()) {
      // the outlines have way more points than we need, keep about 140 per ring
      const step = Math.max(1, Math.floor(ring.length / 140));
      const pts = [];
      for (let i = 0; i < ring.length; i += step) {
        const x = ring[i][0] * lonScale;
        const y = -ring[i][1]; // minus bc svg y goes down
        pts.push([x, y]);
        minX = Math.min(minX, x);
        maxX = Math.max(maxX, x);
        minY = Math.min(minY, y);
        maxY = Math.max(maxY, y);
      }
      rings.push(pts);
    }
    districts.push({ name: f.properties.districtname, rings: rings });
  }

  // scale so the whole city fits in 540px, then center it in the 560 box
  const scale = Math.min(540 / (maxX - minX), 540 / (maxY - minY));
  const offX = (560 - (maxX - minX) * scale) / 2;
  const offY = (560 - (maxY - minY) * scale) / 2;

  shapes = [];
  for (let i = 0; i < districts.length; i++) {
    const rings = [];
    for (const ring of districts[i].rings) {
      rings.push(ring.map(p => [(p[0] - minX) * scale + offX, (p[1] - minY) * scale + offY]));
    }

    // label goes in the biggest piece (some districts have little islands)
    let biggest = rings[0];
    for (const ring of rings) {
      if (ringArea(ring) > ringArea(biggest)) biggest = ring;
    }
    const spot = findLabelSpot(biggest);

    // svg path text: M to the first point, L to the rest, Z to close it
    let d = "";
    for (const ring of rings) {
      d += "M" + ring.map(p => p[0].toFixed(1) + " " + p[1].toFixed(1)).join("L") + "Z";
    }

    shapes.push({ name: districts[i].name, d: d, labelX: spot.x, labelY: spot.y, turn: spot.turn, seed: i + 7 });
  }
  drawMap();
}

// districts shaded by past wait. each one = a flat color under the rough.js hatching,
// plus an invisible "hit" copy on top so u can click it (or tab to it)
function drawMap() {
  if (!shapes || !currentAnswer) return;
  const w = pastWaits();
  const fastest = Math.min(...Object.values(w));
  const svg = $("#map");
  svg.innerHTML = "";

  // draw the picked district last so its thick outline doesnt get half covered by its neighbors
  const order = [];
  for (const s of shapes) if (s.name !== currentAnswer.district) order.push(s);
  for (const s of shapes) if (s.name === currentAnswer.district) order.push(s);

  // labels go in their own layer on top so later districts cant paint over them
  const labelLayer = makeSvgEl("g", {});

  for (const shape of order) {
    const wait = w[shape.name];
    const level = darkness(wait, fastest);
    const picked = shape.name === currentAnswer.district;
    const g = makeSvgEl("g", {});

    // flat color underneath
    g.appendChild(makeSvgEl("path", { d: shape.d, fill: shade(level * .55), class: "ink" }));

    // sketchy outline + hatching on top. slower districts get tighter, thicker lines
    const sketch = gen.path(shape.d, {
      seed: shape.seed,
      roughness: 1.1,
      bowing: .6,
      stroke: "#37352f",
      strokeWidth: picked ? 3.4 : 1.1,
      fill: shade(level),
      fillStyle: "hachure",
      hachureGap: 7 - 4.5 * level,
      fillWeight: .9 + .9 * level,
      hachureAngle: -41 + shape.seed * 9,
    });
    for (const p of gen.toPaths(sketch)) {
      g.appendChild(makeSvgEl("path", { d: p.d, stroke: p.stroke, "stroke-width": p.strokeWidth, fill: p.fill || "none", class: "ink" }));
    }

    // invisible clickable copy, works w the keyboard too
    const hit = makeSvgEl("path", {
      d: shape.d,
      class: "hit",
      tabindex: "0",
      role: "button",
      "aria-label": niceDist(shape.name) + ", " + days(wait),
    });
    hit.addEventListener("click", () => moveTicketTo(shape.name));
    hit.addEventListener("keydown", e => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        moveTicketTo(shape.name);
      }
    });
    g.appendChild(hit);
    svg.appendChild(g);

    const label = makeSvgEl("text", { x: shape.labelX, y: shape.labelY + 5, "text-anchor": "middle" });
    if (shape.turn) {
      label.setAttribute("x", shape.labelX + 5);
      label.setAttribute("y", shape.labelY);
      label.setAttribute("transform", `rotate(-90 ${shape.labelX + 5} ${shape.labelY})`);
    }
    if (picked) label.setAttribute("class", "sel");
    label.textContent = niceDist(shape.name);
    labelLayer.appendChild(label);
  }
  svg.appendChild(labelLayer);
}

// clicking the map or a bar moves the ticket to that district
function moveTicketTo(name) {
  ticket.district = name;
  $("#district").value = name;
  update();
}

/* ---------- the answer + bars ---------- */
// draws everything from currentAnswer, so resizing can redraw w/o loading again
function render() {
  if (!currentAnswer) return;
  const ans = currentAnswer;
  const w = pastWaits();
  const m = modelWaits();

  // districts slowest -> fastest by past wait
  const rows = Object.entries(w).sort((a, b) => b[1] - a[1]);
  const [slowName, slowVal] = rows[0];
  const [fastName, fastVal] = rows[rows.length - 1];
  const pastMine = w[ans.district];
  const guess = ans.days;

  // the model's fastest district for this ticket (can be different from the past fastest)
  const modelFast = Object.entries(m).sort((a, b) => a[1] - b[1])[0];

  // bars and model ticks share one scale so a tick at 13 lines up w a bar at 13
  const hi = Math.max(slowVal, ...Object.values(m));

  // big number = the model
  $("#days").textContent = fmt(guess);
  $("#unit").textContent = fmt(guess) === "1" ? "day" : "days";

  // first half of the sentence is the model, 2nd half is past tickets. 3 cases for the 2nd half:
  // every district was close, ur in a slow one, or ur in a fast one
  const lead = `Our model expects a <strong>${ans.label.toLowerCase()}</strong> ticket filed in <strong>${niceDist(ans.district)}</strong> in ${ans.monthName} to take about ${days(guess)}.`;
  let rest;
  if (isFlat(w)) {
    // if its only "flat" bc the waits r short, saying "close" sounds wrong when the map is half dark
    const close = slowVal / fastVal < 1.5 ? "every district was close" : "every district was less than a day apart";
    rest = `On past tickets ${close}, so for this kind of request, where you live barely matters.`;
  } else if (pastMine / fastVal > 1.25) {
    rest = `On past tickets it typically took ${days(pastMine)} in ${niceDist(ans.district)}, and ${days(fastVal)} in ${niceDist(fastName)}.`;
  } else {
    rest = `On past tickets ${niceDist(ans.district)} was one of the fastest at ${days(pastMine)}; ${niceDist(slowName)} took ${days(slowVal)}.`;
  }
  $("#say").innerHTML = lead + " " + rest;

  // slow chance from the random forest, unless the category barely exists after the 2024 system switch
  // (then the number is basically made up so i dont show it)
  if (ans.slowReliable) {
    $("#slow").textContent = Math.round(ans.slowChance * 100) + "%";
    $("#slow").className = "num";
  } else {
    $("#slow").textContent = "not enough recent data";
    $("#slow").className = "thin";
  }
  $("#city").textContent = days(ans.categoryMedian);
  $("#city").className = "num";
  $("#fast").textContent = niceDist(modelFast[0]) + ", " + days(modelFast[1]);
  $("#fast").removeAttribute("class");

  // one button per district
  let barsHtml = "";
  for (const [name, wait] of rows) {
    const cls = name === ans.district ? "bar sel" : "bar";
    barsHtml += `<button class="${cls}" data-n="${name}" aria-label="${niceDist(name)}: ${days(wait)} on past tickets, model ${days(m[name])}">`;
    barsHtml += `<span>${niceDist(name)}</span><span class="t"></span>`;
    barsHtml += `<span class="v num">${days(wait)}<small>model ${fmt(m[name])}</small></span></button>`;
  }
  $("#bars").innerHTML = barsHtml;

  // now draw the sketchy bar inside each one, same shade as that district on the map.
  // seed stays the same per district or every click would re-wobble all of them
  const barEls = $("#bars").querySelectorAll(".bar");
  for (let i = 0; i < barEls.length; i++) {
    const [name, wait] = rows[i];
    const level = darkness(wait, fastVal);
    const picked = name === ans.district;
    const seed = options.districts.indexOf(name);
    const track = barEls[i].querySelector(".t");
    const trackW = track.clientWidth;
    const barW = Math.max(8, wait / hi * trackW);

    const bar = gen.rectangle(1, 3, barW - 2, 20, {
      seed: seed + 7,
      roughness: .9,
      bowing: .5,
      stroke: "#37352f",
      strokeWidth: picked ? 2.6 : 1,
      fill: shade(level),
      fillStyle: "hachure",
      hachureGap: 6 - 3.5 * level,
      fillWeight: .9 + .9 * level,
      hachureAngle: -41,
    });
    // little green pen tick where the model would put this district
    const tickX = Math.max(2, m[name] / hi * trackW);
    const tick = gen.line(tickX, -1, tickX, 27, { seed: seed + 60, roughness: .6, stroke: "rgb(46,125,91)", strokeWidth: 2 });

    track.innerHTML = `<svg width="${trackW}" height="26"><rect x="1" y="3" width="${barW - 2}" height="20" fill="${shade(level * .55)}"/>${inkSvg(bar)}${inkSvg(tick)}</svg>`;
    barEls[i].addEventListener("click", () => moveTicketTo(name));
  }

  drawLoop();
  drawMap();
}

// green pen circle around the big number, like someone circled it on a printout
function drawLoop() {
  const num = $("#days");
  const unit = $("#unit");
  const big = num.parentElement;
  const svg = $("#loop");
  svg.setAttribute("width", big.offsetWidth);
  svg.setAttribute("height", big.offsetHeight);

  // goes around the number and the word "days" together
  const left = num.offsetLeft;
  const right = unit.offsetLeft + unit.offsetWidth;
  const cx = (left + right) / 2;
  const cy = num.offsetTop + num.offsetHeight * .55;
  const circle = gen.ellipse(cx, cy, right - left + 56, num.offsetHeight * 1.06, { seed: 5, roughness: 1.3, stroke: "rgb(46,125,91)", strokeWidth: 2.2 });
  svg.innerHTML = inkSvg(circle);
}

// the little keys under the map + above the bars, drawn w the same ink so they match
function drawLegends() {
  // map key: 4 swatches light to dark
  let keyHtml = "";
  const levels = [0, 1 / 3, 2 / 3, 1];
  for (let i = 0; i < levels.length; i++) {
    const level = levels[i];
    const x = i * 38 + 1;
    keyHtml += `<rect x="${x}" y="1" width="32" height="16" fill="${shade(level * .55)}"/>`;
    keyHtml += inkSvg(gen.rectangle(x, 1, 32, 16, {
      seed: 40 + i,
      roughness: .9,
      stroke: "#37352f",
      strokeWidth: 1,
      fill: shade(level),
      fillStyle: "hachure",
      hachureGap: 6 - 3.5 * level,
      fillWeight: .9 + .9 * level,
      hachureAngle: -41,
    }));
  }
  $("#key").innerHTML = keyHtml;

  // bar key: one hatched swatch = past tickets, one green tick = model
  const pastSwatch = gen.rectangle(1, 1, 24, 12, {
    seed: 44,
    roughness: .9,
    stroke: "#37352f",
    strokeWidth: 1,
    fill: shade(.4),
    fillStyle: "hachure",
    hachureGap: 4.6,
    fillWeight: 1.2,
    hachureAngle: -41,
  });
  $("#keyPast").innerHTML = `<rect x="1" y="1" width="24" height="12" fill="${shade(.4 * .55)}"/>` + inkSvg(pastSwatch);
  $("#keyModel").innerHTML = inkSvg(gen.line(4, 0, 4, 18, { seed: 61, roughness: .6, stroke: "rgb(46,125,91)", strokeWidth: 2 }));

  // the shrug guy at the bottom is only drawn from the waist up, so he stands behind this line instead of floating
  $("#ground").innerHTML = inkSvg(gen.line(2, 4, 218, 4, { seed: 9, roughness: .8, stroke: "#37352f", strokeWidth: 1.4 }));
}

/* ---------- gap by year ---------- */
function setupChips() {
  let html = "";
  for (const c of options.yearFilters) {
    html += `<button class="chip" aria-pressed="${c.category === gapType}" data-t="${c.category}">${c.name}</button>`;
  }
  $("#chips").innerHTML = html;

  const chips = $("#chips").querySelectorAll(".chip");
  for (const chip of chips) {
    chip.addEventListener("click", () => {
      gapType = chip.dataset.t;
      for (const other of chips) other.setAttribute("aria-pressed", other === chip);
      loadGap();
    });
  }
}

// same trick as update(), a slow old answer cant overwrite the chip u just clicked
async function loadGap() {
  gapNo++;
  const myNo = gapNo;
  try {
    const data = await getGap(gapType);
    if (myNo !== gapNo) return;
    gapData = data;
    gapBroken = false;
    drawYears();
  } catch (e) {
    if (myNo !== gapNo) return;
    gapBroken = true;
    $("#years").innerHTML = `<text x="560" y="150" text-anchor="middle">Couldn't load the gap by year right now. Check that app.py is still running.</text>`;
  }
}

function drawYears() {
  // gapDays is null when that year didnt have enough tickets in every district
  const years = gapData.years.map(y => y.year);
  const gapByYear = {};
  for (const y of gapData.years) {
    if (y.gapDays != null) gapByYear[y.year] = y.gapDays;
  }
  const max = Math.max(1, ...Object.values(gapByYear));

  // chart is 1120 wide, every bar is 96 wide and the space between them is whatever is left
  const W = 1120, padL = 8, base = 250, barW = 96;
  const space = (W - padL * 2 - barW * years.length) / (years.length - 1);

  let s = inkSvg(gen.line(0, base, W, base, { seed: 2, roughness: .7, stroke: "#37352f", strokeWidth: 1.2 }));
  for (let i = 0; i < years.length; i++) {
    const year = years[i];
    const x = padL + i * (barW + space);
    const v = gapByYear[year];

    if (v == null) {
      // empty dashed box so a no data year doesnt look like a zero
      s += inkSvg(gen.rectangle(x + 4, base - 44, barW - 8, 44, { seed: 20 + i, roughness: 1, stroke: "rgba(55,53,47,.45)", strokeWidth: 1, strokeLineDash: [5, 6] }));
      s += `<text x="${x + barW / 2}" y="${base - 17}" text-anchor="middle">no data</text>`;
    } else {
      const h = Math.max(4, v / max * 180);
      const level = v / max;
      s += `<rect x="${x}" y="${base - h}" width="${barW}" height="${h}" fill="${shade(level * .55)}"/>`;
      s += inkSvg(gen.rectangle(x, base - h, barW, h, {
        seed: 30 + i,
        roughness: .9,
        bowing: .5,
        stroke: "#37352f",
        strokeWidth: 1.1,
        fill: shade(level),
        fillStyle: "hachure",
        hachureGap: 7 - 4 * level,
        fillWeight: .9 + .9 * level,
        hachureAngle: -41 + i * 9,
      }));
      s += `<text class="val num" x="${x + barW / 2}" y="${base - h - 14}" text-anchor="middle">${days(v)}</text>`;
    }

    s += `<text class="num" x="${x + barW / 2}" y="${base + 30}" text-anchor="middle">${year}</text>`;
    if (year === 2024) {
      s += `<text class="mark" x="${x + barW / 2}" y="${base + 54}" text-anchor="middle">new 311 system</text>`;
    }
  }
  $("#years").innerHTML = s;
}

/* ---------- crowd w complaints (top of the page) ---------- */
// NOT ours: the walking crowd + speech bubble idea is adapted from a 21st.dev component,
// "Cold Email Crowd Hero" by floodesign: https://21st.dev/@floodesign/components/cold-email-crowd-hero
// we rewrote it in plain js (no react) and swapped in our own bubble text from the data.
// the people drawings r Open Peeps by Pablo Stanley (CC0, free to use), saved in assets/peeps
const PEEPS = [
  "381d6479-f5b5-49ca-82f3-474c87c62996", "9df39fca-20db-4273-bf7e-488d04a13321",
  "3c8ee64a-67b3-4a2c-84d5-c665c725e7c5", "3ccafa92-f479-4885-a6fb-0af92993b7f6",
  "735686b6-9bd5-4ab1-9fe6-59c50b5e2eb0", "3f775475-8920-4f55-b7c1-16bf192a0b1f",
  "b56ceaf5-7fb3-40a2-bb1a-d41c547c71ca", "4bd0452d-b321-4488-b57a-0c52dc73ceb1",
  "5d3553c5-a46f-4238-bcb5-02ff60b0f907", "6669baf9-e6d8-476b-abd4-e3d52517aee8",
  "2a2fffcb-9e4e-4610-a2ec-c2c334e29001", "742a5c0b-c77f-4ab3-96eb-dbca387f5ff8",
  "da0b3073-d6fd-46d2-a1f6-747fbfedf2b1", "d9738cd5-9685-47c4-9eab-e004c4d83776",
  "706557e0-8408-4b07-bcab-2968cf4c493e", "45a054f3-181d-4746-983d-12be5078e2f0",
  "38ab3806-883c-4868-9198-a1db96941d06", "6a165ed6-e6e5-4695-9aff-bd2cd51c4b1e",
  "c5d7e55b-3899-4297-8632-a5f6a186ac05", "25b3470e-e046-42f5-9b36-591d37e72d28",
].map(id => "assets/peeps/" + id + ".svg");

// ppl in the back get faded + blurry so the crowd looks deep
function farAwayLook(depth) {
  return `contrast(${.4 + .35 * depth}) brightness(${1 / (.7 + .15 * depth)}) blur(${(1 - depth) * 1.4}px)`;
}

// 30 ppl walk along the bottom of the hero, every few seconds one of them complains.
// bubble lines + their typical waits come from options.bubbles
function startCrowd() {
  const bubbleLines = options.bubbles;
  const hero = $("#hero");
  const crowd = $("#crowd");
  // no walking if the user wants less motion (or its an automated browser taking a screenshot)
  const noMotion = matchMedia("(prefers-reduced-motion: reduce)").matches || navigator.webdriver;

  // shrink ppl a bit on short screens (projector) so the bubbles dont get squished under the form
  const peepScale = Math.min(1, Math.max(.75, innerHeight / 720));

  const people = [];
  for (let i = 0; i < 30; i++) {
    const el = document.createElement("div");
    el.className = "peep";
    const img = document.createElement("img");
    img.alt = "";
    img.src = PEEPS[i % PEEPS.length];
    el.appendChild(img);
    crowd.appendChild(el);

    // depth 0 = far back (small, blurry), 1 = front. the (i * something) % n stuff spreads ppl out w/o random
    const depth = ((i * 37) % 30) / 29;
    const w = (136 + depth * 150) * peepScale;
    const p = {
      el: el,
      img: img,
      depth: depth,
      w: w,
      h: w * 1.35,
      x: ((i * 53) % 100) + (i % 3) * 2, // in % of the hero width
      dir: i % 2 ? 1 : -1,
      speed: 1.1 + ((i * 17) % 10) / 6,
      ph: i * 1.7,                       // so they dont all bob in sync
      lit: false,                        // true while this person is talking
    };
    el.style.cssText = `width:${w}px;height:${p.h}px;z-index:${Math.round(depth * 100)};bottom:${Math.round((1 - depth) * 46 * peepScale)}px`;
    img.style.transform = `scaleX(${p.dir})`;
    img.style.filter = farAwayLook(depth);
    people.push(p);
  }

  // 2 speech bubbles that get reused
  const tips = [];
  for (let i = 0; i < 2; i++) {
    const t = document.createElement("div");
    t.className = "tip";
    t.innerHTML = '<div class="tbox"></div>';
    hero.appendChild(t);
    tips.push({ t: t, box: t.firstChild, p: null, until: 0 });
  }

  let sayI = 0;
  let nextAt = 600;
  let last = performance.now();
  let now = 0;

  // move a person to their spot + a little up/down bob while walking
  function place(p) {
    const px = p.x / 100 * hero.clientWidth;
    let bob = 0;
    if (!noMotion) {
      bob = -Math.abs(Math.sin(now / 1000 * Math.PI * (1.4 + p.speed * .2) + p.ph)) * (1.5 + 2.5 * p.depth);
    }
    p.px = px;
    p.bob = bob;
    p.el.style.transform = `translate3d(${(px - p.w / 2).toFixed(1)}px,${bob.toFixed(1)}px,0)`;
  }

  // pick someone near the front, not at the edges and not right next to the other bubble, and make them talk
  function speak(tip) {
    const W = hero.clientWidth;
    const takenX = tips.filter(t => t.p).map(t => t.p.px);
    const choices = people.filter(p =>
      !p.lit && p.depth > .45 && p.px > W * .14 && p.px < W * .86 &&
      takenX.every(x => Math.abs(x - p.px) > 360));
    if (choices.length === 0 || bubbleLines.length === 0) return;

    const p = choices[(sayI * 7) % choices.length];
    const said = bubbleLines[sayI % bubbleLines.length];
    sayI++;
    tip.p = p;
    tip.until = now + 5200;
    p.lit = true;
    p.img.style.filter = "none";
    p.el.style.zIndex = 200;
    tip.box.innerHTML = `“${said.line}”<b>It's been ${days(said.days)}.</b>`;
    tip.box.classList.add("on");
  }

  function frame(ms) {
    const dt = Math.min(250, ms - last); // capped so switching tabs and coming back doesnt teleport everyone
    last = ms;
    now += dt;

    for (const p of people) {
      if (!noMotion) {
        // talking ppl slow down. wrap around when they walk off the side
        p.x += p.dir * p.speed * (p.lit ? .35 : 1) * dt / 1000;
        if (p.x > 108) p.x = -8;
        if (p.x < -8) p.x = 108;
      }
      place(p);
    }

    for (const tip of tips) {
      // bubble time is up, put the person back to normal
      if (tip.p && now > tip.until) {
        tip.box.classList.remove("on");
        const p = tip.p;
        p.lit = false;
        p.el.style.zIndex = Math.round(p.depth * 100);
        p.img.style.filter = farAwayLook(p.depth);
        tip.p = null;
      }

      if (tip.p) {
        const crowdBox = crowd.getBoundingClientRect();
        const heroBox = hero.getBoundingClientRect();
        let top = crowdBox.bottom - heroBox.top - (parseFloat(tip.p.el.style.bottom) || 0) - tip.p.h + tip.p.bob + tip.p.h * .04;
        // never let the bubble ride up into the form
        const formBottom = $("#ticket").getBoundingClientRect().bottom - heroBox.top;
        if (top - tip.box.offsetHeight < formBottom + 12) {
          top = formBottom + 12 + tip.box.offsetHeight;
        }
        // keep the bubble on screen, and slide the little arrow so it still points at the person
        const half = tip.box.offsetWidth / 2;
        const W = hero.clientWidth;
        const x = Math.min(Math.max(tip.p.px, half + 12), W - half - 12);
        tip.box.style.setProperty("--ax", (tip.p.px - x).toFixed(1) + "px");
        tip.t.style.transform = `translate(${x.toFixed(1)}px,${top.toFixed(1)}px)`;
      }
    }

    // every 2.6s someone new talks if a bubble is free
    if (now >= nextAt) {
      const free = tips.find(t => !t.p);
      if (free) speak(free);
      nextAt = now + 2600;
    }
    if (!noMotion) requestAnimationFrame(frame);
  }

  // no motion: place everyone once, open both bubbles, then place the bubbles
  if (noMotion) {
    frame(last);
    speak(tips[0]);
    speak(tips[1]);
    frame(last);
  } else {
    requestAnimationFrame(frame);
  }
}

/* ---------- trust numbers, straight from the saved scores ---------- */
function setupTrust() {
  $("#r2").textContent = Math.round(options.scores.linearR2Log * 100) + "%";
  $("#acc").textContent = Math.round(options.scores.forestAccuracy * 100) + "%";

  // the honest line, w real numbers for housing in north so its not js a vibe
  const t = options.trustNote;
  if (t) {
    const monthName = options.months[t.month - 1].name;
    $("#flatNote").textContent = `One more catch: the wait model gives each district the same percentage penalty for every kind of request, so it understates gaps that only show up for some requests. Housing violations in ${niceDist(t.district)} really took about ${days(t.pastDays)}; the model says ${days(t.modelDays)} for ${monthName}.`;
  }
}

/* ---------- start ---------- */
// options first (form + crowd need them), then the prediction, the year chart and the map
async function boot() {
  drawLegends();
  try {
    options = await fetchJson("/api/options");
  } catch (e) {
    showError(e);
    return;
  }
  setupForm();
  setupChips();
  startCrowd();
  setupTrust();
  update();
  loadGap();
  loadMap().catch(() => {
    $("#map").innerHTML = `<text x="280" y="280" text-anchor="middle">Couldn't load the district map.</text>`;
  });
}
boot();

// bars + the circle r measured in px, so redo them when the window or the fonts change
let resizeTimer = 0;
addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(render, 120);
});
document.fonts.ready.then(render);
