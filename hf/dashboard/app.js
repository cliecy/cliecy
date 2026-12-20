// Client-side dashboard: reads the public Hugging Face Hub API, no token.
const API = "https://huggingface.co/api";

const fmtInt = (n) => (n == null ? "–" : n.toLocaleString("en-US"));
const fmtSize = (b) => {
  if (!b) return "–";
  const u = ["B", "KB", "MB", "GB", "TB"];
  let i = 0;
  while (b >= 1000 && i < u.length - 1) { b /= 1000; i++; }
  return `${b.toFixed(b >= 100 || i === 0 ? 0 : 1)} ${u[i]}`;
};
const fmtDate = (s) => (s ? s.slice(0, 10) : "–");
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  return r.json();
}

// Quant type and expert count derived from the repo name.
function quantOf(id, tags, catalog) {
  if (catalog.quant && catalog.quant[id]) return [catalog.quant[id]];
  const name = id.split("/").pop();
  const out = [];
  const bpw = name.match(/([\d.]+)bpw/);
  if (/EXL3/.test(name)) out.push(`EXL3${bpw ? " " + bpw[1] + " bpw" : ""}`);
  const iq = name.match(/(UD-)?IQ(\d)(XXS|XS|S|M)\b/);
  if (iq) out.push(`${iq[1] || ""}IQ${iq[2]}_${iq[3]}`);
  if (!out.length && (tags || []).includes("gguf")) out.push("GGUF");
  const reap = name.match(/reap(\d+)gen(\d+)/);
  const ex = reap ? +reap[1] + +reap[2] : +(name.match(/(?:count|reap|mixed)(\d{3})|V3-(\d{3})/) || []).slice(1).find(Boolean) || 0;
  if (ex) out.push(`${ex}/384 experts`);
  return out;
}

function kindBadge(q) {
  if (/EXL3/.test(q)) return "exl3";
  if (/IQ|GGUF|Q\d/.test(q)) return "gguf";
  return "kind";
}

async function load() {
  const catalog = await getJSON("catalog.json");
  const u = catalog.user;
  const [models, datasets, spaces] = await Promise.all([
    getJSON(`${API}/models?author=${u}&limit=1000&expand[]=downloads&expand[]=downloadsAllTime&expand[]=likes&expand[]=lastModified&expand[]=tags`),
    getJSON(`${API}/datasets?author=${u}&limit=1000&expand[]=downloads&expand[]=downloadsAllTime&expand[]=likes&expand[]=lastModified&expand[]=mainSize`),
    getJSON(`${API}/spaces?author=${u}&limit=1000&expand[]=likes&expand[]=lastModified&expand[]=sdk&expand[]=runtime`),
  ]);

  const items = [
    ...models.map((m) => ({ ...m, kind: "model", key: m.id, url: `https://huggingface.co/${m.id}`, sizeUrl: `${API}/models/${m.id}/treesize/main` })),
    ...datasets.map((d) => ({ ...d, kind: "dataset", key: `datasets/${d.id}`, url: `https://huggingface.co/datasets/${d.id}`, sizeUrl: `${API}/datasets/${d.id}/treesize/main` })),
    ...spaces.map((s) => ({ ...s, kind: "space", key: `spaces/${s.id}`, url: `https://huggingface.co/spaces/${s.id}` })),
  ];

  // Repo sizes (one small request each; failures just show "–").
  await Promise.all(items.filter((i) => i.sizeUrl).map(async (i) => {
    try { i.size = (await getJSON(i.sizeUrl)).size; } catch { i.size = null; }
  }));

  const groups = catalog.groups.map((g) => ({ ...g, re: g.match ? new RegExp(g.match) : null, items: [] }));
  for (const it of items) {
    (groups.find((g) => g.re && g.re.test(it.key)) || groups.find((g) => !g.re)).items.push(it);
  }

  const sum = (f) => items.reduce((a, i) => a + (f(i) || 0), 0);
  document.getElementById("totals").innerHTML = [
    [models.length, "models"], [datasets.length, "datasets"], [spaces.length, "spaces"],
    [fmtInt(sum((i) => i.downloads)), "downloads (30 d)"],
    [fmtInt(sum((i) => i.downloadsAllTime)), "downloads (all time)"],
    [fmtInt(sum((i) => i.likes)), "likes"],
    [fmtSize(sum((i) => i.size)), "total size"],
  ].map(([v, l]) => `<div class="stat"><b>${v}</b><span>${l}</span></div>`).join("");

  const main = document.getElementById("groups");
  main.innerHTML = "";
  for (const g of groups) {
    if (!g.items.length) continue;
    g.items.sort((a, b) => (b.downloads || 0) - (a.downloads || 0) || b.lastModified.localeCompare(a.lastModified));
    const isSpace = g.key === "spaces";
    const rows = g.items.map((i) => {
      const quants = i.kind === "model" ? quantOf(i.id, i.tags, catalog) : [i.kind === "space" ? `${i.sdk || "space"}${i.runtime ? " · " + i.runtime.stage.toLowerCase() : ""}` : "dataset"];
      const note = catalog.notes[i.key] || catalog.notes[i.id] || "";
      return `<tr>
        <td class="name"><a href="${i.url}">${esc(i.id.split("/").pop())}</a>${note ? `<div class="note">${esc(note)}</div>` : ""}</td>
        <td>${quants.map((q) => `<span class="badge ${kindBadge(q)}">${esc(q)}</span>`).join("")}</td>
        ${isSpace ? "" : `<td class="num">${fmtSize(i.size)}</td><td class="num">${fmtInt(i.downloads)}</td><td class="num">${fmtInt(i.downloadsAllTime)}</td>`}
        <td class="num">${fmtInt(i.likes)}</td>
        <td class="num">${fmtDate(i.lastModified)}</td>
      </tr>`;
    }).join("");
    const head = isSpace
      ? `<th>Space</th><th>Type</th><th class="num">Likes</th><th class="num">Updated</th>`
      : `<th>Repo</th><th>Quant / type</th><th class="num">Size</th><th class="num">DL 30 d</th><th class="num">DL all</th><th class="num">Likes</th><th class="num">Updated</th>`;
    const sec = document.createElement("section");
    sec.className = "group";
    sec.innerHTML = `<h2>${esc(g.title)} <span class="muted">(${g.items.length})</span></h2>
      ${g.blurb ? `<p class="muted">${esc(g.blurb)}</p>` : ""}
      <div class="table-wrap"><table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table></div>`;
    main.appendChild(sec);
  }
  document.getElementById("stamp").textContent = new Date().toISOString().replace("T", " ").slice(0, 16) + " UTC";
}

load().catch((e) => {
  document.getElementById("groups").innerHTML = `<p class="error">Could not load data from the Hugging Face API: ${esc(e.message)}</p>`;
});
