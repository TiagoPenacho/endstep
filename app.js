const menu = document.getElementById("main-menu");
const page = document.body.dataset.page;

function escapeHtml(text) {
  return String(text || "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[ch]));
}

function formatHref(format) {
  return `format.html?format=${encodeURIComponent(format)}`;
}

function eventHref(eventId) {
  return `event.html?id=${encodeURIComponent(eventId)}`;
}

function queryParam(name) {
  return new URLSearchParams(window.location.search).get(name) || "";
}

function eventsForFormat(data, format) {
  return (data.events || []).filter((event) => event.format === format);
}

function scoreText(match) {
  if (match.result === "bye") return "bye";
  if (match.result === "double_no_show") return "no show";
  return `${match.gamesA}–${match.gamesB}`;
}

function videoLink(match) {
  return match.video
    ? `<a class="video-link" href="${escapeHtml(match.video)}" target="_blank" rel="noreferrer">Video</a>`
    : `<span class="muted">No video</span>`;
}

function matchLine(match) {
  if (match.result === "bye") {
    return `<div class="match"><span class="win">${escapeHtml(match.a)}</span><span>bye</span><span></span><span></span></div>`;
  }
  const leftWin = match.result === "a" ? "win" : "";
  const rightWin = match.result === "b" ? "win" : "";
  return `<div class="match"><span class="${leftWin}">${escapeHtml(match.a)}</span><span>${scoreText(match)}</span><span class="${rightWin}">${escapeHtml(match.b)}</span>${videoLink(match)}</div>`;
}

function bracketMatch(match) {
  const leftWin = match.result === "a" ? "win" : "";
  const rightWin = match.result === "b" ? "win" : "";
  const seedA = match.seedA ? `<span class="seed">${escapeHtml(match.seedA)}</span>` : "";
  const seedB = match.seedB ? `<span class="seed">${escapeHtml(match.seedB)}</span>` : "";
  return `
    <div class="bracket-match">
      <div class="bracket-player ${leftWin}">${seedA}<span>${escapeHtml(match.a)}</span><span>${match.gamesA}</span></div>
      <div class="bracket-player ${rightWin}">${seedB}<span>${escapeHtml(match.b)}</span><span>${match.gamesB}</span></div>
      <div class="bracket-video">${videoLink(match)}</div>
    </div>
  `;
}

function renderBracket(event) {
  const rounds = event.topCut || [];
  if (!rounds.length) return "";
  return `
    <section class="bracket">
      <div class="panel-head">
        <h2>Top cut</h2>
        <p>${event.champion ? "Champion: " + escapeHtml(event.champion) : "Elimination rounds"}</p>
      </div>
      <div class="bracket-grid">
        ${rounds.map((round) => `
          <section class="bracket-round">
            <h3>${escapeHtml(round.label)}</h3>
            ${round.matches.map(bracketMatch).join("")}
          </section>
        `).join("")}
      </div>
    </section>
  `;
}

function renderMenu(data, currentFormat) {
  const formats = data.formats || [];
  menu.innerHTML = [
    ...formats.map((format) => {
      const current = format === currentFormat ? ' aria-current="page"' : "";
      return `<a href="${escapeHtml(formatHref(format))}"${current}>${escapeHtml(format)}</a>`;
    }),
    `<a href="https://endstep.cc" target="_blank" rel="noreferrer">Endstep</a>`,
    `<a href="https://www.twitch.tv/tiagopenacho" target="_blank" rel="noreferrer">Stream</a>`,
    `<a href="https://www.youtube.com/channel/UCtBeVgJLiADWHRD2T4l9FrQ" target="_blank" rel="noreferrer">Videos</a>`,
  ].join("");
}

function renderHome(data) {
  const list = document.getElementById("format-list");
  const note = document.getElementById("site-note");
  const events = data.events || [];
  note.textContent = `${events.length} finished tournaments · updated ${String(data.updatedAt || "").replace("T", " ").slice(0, 16)} UTC`;
  list.innerHTML = (data.formats || []).map((format) => {
    const count = eventsForFormat(data, format).length;
    return `
      <a class="format-card" href="${escapeHtml(formatHref(format))}">
        <strong>${escapeHtml(format)}</strong>
        <span>${count} tournament${count === 1 ? "" : "s"}</span>
      </a>
    `;
  }).join("");
}

function renderFormatPage(data) {
  const format = queryParam("format");
  const title = document.getElementById("format-title");
  const list = document.getElementById("event-list");
  const events = eventsForFormat(data, format);
  document.title = `${format || "Format"} · Endstep Tournaments`;
  title.textContent = format || "Format";
  renderMenu(data, format);
  if (!format || !(data.formats || []).includes(format)) {
    list.innerHTML = `<p class="muted">That format is not in the archive. <a href="./">Back to formats</a>.</p>`;
    return;
  }
  if (!events.length) {
    list.innerHTML = `<p class="muted">No finished tournaments in this format yet.</p>`;
    return;
  }
  list.innerHTML = events.map((event) => `
    <a class="event-card" href="${escapeHtml(eventHref(event.id))}">
      <span>
        <strong>${escapeHtml(event.name)}</strong>
        <span class="muted">${escapeHtml(event.date)} · ${event.playerCount} players${event.champion ? " · Champion " + escapeHtml(event.champion) : ""}</span>
      </span>
      <span class="muted">${event.topCut && event.topCut.length ? "Top cut" : "Swiss"}</span>
    </a>
  `).join("");
}

function renderEventPage(data) {
  const eventId = queryParam("id");
  const event = (data.events || []).find((item) => item.id === eventId);
  const detail = document.getElementById("event-detail");
  const missing = document.getElementById("event-missing");
  if (!event) {
    renderMenu(data, "");
    missing.hidden = false;
    return;
  }
  document.title = `${event.name} · Endstep Tournaments`;
  renderMenu(data, event.format);
  detail.hidden = false;
  detail.innerHTML = `
    <p class="kicker"><a href="${escapeHtml(formatHref(event.format))}">${escapeHtml(event.format)} tournaments</a></p>
    <div class="panel-head">
      <h1>${escapeHtml(event.name)}</h1>
      <p>${escapeHtml(event.format)} · ${escapeHtml(event.date)} · ${event.playerCount} players · <a href="${escapeHtml(event.url)}">Endstep page</a></p>
    </div>
    ${renderBracket(event)}
    <div class="rounds">
      ${(event.rounds || []).map((round) => `
        <section>
          <h3>${escapeHtml(round.label)}</h3>
          ${round.matches.map(matchLine).join("")}
        </section>
      `).join("")}
    </div>
  `;
}

async function main() {
  const data = await fetch(`data/site.json?t=${Date.now()}`, { cache: "no-store" }).then((response) => response.json());
  if (page === "format") {
    renderFormatPage(data);
    return;
  }
  if (page === "event") {
    renderEventPage(data);
    return;
  }
  renderMenu(data, "");
  renderHome(data);
}

main();
