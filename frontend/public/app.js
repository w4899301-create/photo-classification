// Relative paths work with Docker Nginx or scripts/serve_frontend.py (recommended locally).
// Override in local.config.js only if you call APIs on :8001/:8002 directly.
const AUTH = window.API_AUTH || "/api/auth";
const SUB = window.API_SUB || "/api/submissions";

const state = { token: localStorage.getItem("token"), user: null };

function $(sel) {
  return document.querySelector(sel);
}

function setMessage(el, text, type = "error") {
  if (!el) return;
  el.className = `message ${type}`;
  el.textContent = text || "";
  el.classList.toggle("hidden", !text);
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  let res;
  try {
    res = await fetch(path, { ...options, headers });
  } catch {
    throw new Error(
      `Cannot reach ${path}. Run one command in the project folder: python scripts/start_dev.py ` +
        `(starts UI :8080 + auth :8001 + submissions :8002 + classifier :8003). ` +
        `Do not use python -m http.server.`
    );
  }
  let data = {};
  const text = await res.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }
  if (!res.ok) {
    let detail = data.detail || res.statusText;
    if (Array.isArray(detail)) detail = detail.map((d) => d.msg || d).join(", ");
    if (typeof detail === "object") detail = JSON.stringify(detail);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return data;
}

function renderNav() {
  const nav = $("#nav");
  nav.innerHTML = "";
  const add = (label, fn) => {
    const b = document.createElement("button");
    b.textContent = label;
    b.onclick = fn;
    nav.appendChild(b);
  };
  if (!state.token) {
    add("Login", () => showView("login"));
    add("Register", () => showView("register"));
  } else {
    add("Submit profile", () => showView("submit"));
    add("My submissions", () => showView("mine"));
    if (state.user?.is_admin) add("Admin", () => showView("admin"));
    add("Logout", logout);
  }
}

function logout() {
  state.token = null;
  state.user = null;
  localStorage.removeItem("token");
  renderNav();
  showView("login");
}

async function loadUser() {
  if (!state.token) return;
  try {
    state.user = await api(`${AUTH}/me`);
  } catch {
    logout();
  }
}

function showView(name) {
  const app = $("#app");
  if (name === "login") {
    app.innerHTML = `<div class="card"><h2>Login</h2><div id="msg" class="message hidden"></div>
      <form id="login-form">
        <label>Email<input name="email" type="email" required /></label>
        <label>Password<input name="password" type="password" required /></label>
        <button type="submit" class="btn btn-primary">Login</button>
      </form></div>`;
  } else if (name === "register") {
    app.innerHTML = `<div class="card"><h2>Register</h2><div id="msg" class="message hidden"></div>
      <form id="register-form">
        <label>Full name<input name="full_name" required /></label>
        <label>Email<input name="email" type="email" required /></label>
        <label>Password (min 8)<input name="password" type="password" minlength="8" required /></label>
        <button type="submit" class="btn btn-primary">Create account</button>
      </form></div>`;
  } else if (name === "submit") {
    app.innerHTML = `<div class="card"><h2>Profile submission</h2><div id="msg" class="message hidden"></div>
      <form id="submit-form">
        <label>Name<input name="name" required /></label>
        <label>Age<input name="age" type="number" min="1" max="150" required /></label>
        <label>Place of living<input name="place_of_living" required /></label>
        <label>Gender<select name="gender" required>
          <option value="male">Male</option><option value="female">Female</option>
          <option value="non_binary">Non-binary</option><option value="other">Other</option>
          <option value="prefer_not_to_say">Prefer not to say</option></select></label>
        <label>Country of origin<input name="country_of_origin" required /></label>
        <label>Description (optional)<textarea name="description"></textarea></label>
        <label>Photo<input name="photo" type="file" accept="image/*" required /></label>
        <button type="submit" class="btn btn-primary">Submit</button>
      </form></div>`;
  } else if (name === "mine") {
    loadMine();
    return;
  } else if (name === "admin") {
    loadAdmin();
    return;
  }
  bindViewHandlers(name);
}

function bindViewHandlers(name) {
  const msg = $("#msg");
  if (name === "login") {
    $("#login-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        const data = await api(`${AUTH}/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: fd.get("email"),
            password: fd.get("password"),
          }),
        });
        state.token = data.access_token;
        localStorage.setItem("token", state.token);
        await loadUser();
        renderNav();
        showView("submit");
      } catch (err) {
        setMessage(msg, err.message);
      }
    };
  }
  if (name === "register") {
    $("#register-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await api(`${AUTH}/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: fd.get("email"),
            password: fd.get("password"),
            full_name: fd.get("full_name"),
          }),
        });
        setMessage(msg, "Account created. Please log in.", "success");
        setTimeout(() => showView("login"), 1200);
      } catch (err) {
        setMessage(msg, err.message);
      }
    };
  }
  if (name === "submit") {
    $("#submit-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const file = fd.get("photo");
      if (!file || !file.size) {
        setMessage(msg, "Please select a photo");
        return;
      }
      const body = new FormData();
      ["name", "age", "place_of_living", "gender", "country_of_origin", "description"].forEach(
        (k) => {
          const v = fd.get(k);
          if (v !== null && v !== "") body.append(k, v);
        }
      );
      body.append("photo", file);
      try {
        const result = await api(`${SUB}/submissions`, { method: "POST", body });
        setMessage(
          msg,
          `Submitted! Classification: ${result.classification_label} (${(result.classification_confidence * 100).toFixed(1)}%)`,
          "success"
        );
        e.target.reset();
      } catch (err) {
        setMessage(msg, err.message);
      }
    };
  }
}

async function loadMine() {
  const app = $("#app");
  app.innerHTML = `<div class="card"><h2>My submissions</h2><div id="msg" class="message hidden"></div><div id="list">Loading…</div></div>`;
  try {
    const summary = await api(`${SUB}/submissions/me/summary`);
    const summaryEl = document.createElement("div");
    summaryEl.id = "summary";
    summaryEl.innerHTML = `<p class="message success" style="display:block">
      Used <strong>${summary.submissions_used}</strong> / ${summary.submissions_max} submissions
      · ${summary.hourly_remaining} left this hour
      ${summary.latest_classification ? `· Latest: <strong>${escapeHtml(summary.latest_classification)}</strong>` : ""}
    </p>`;
    $("#list").before(summaryEl);
    const rows = await api(`${SUB}/submissions/me`);
    const list = $("#list");
    if (!rows.length) {
      list.innerHTML = "<p>No submissions yet.</p>";
      return;
    }
    list.innerHTML = `<table><thead><tr>
      <th>Photo</th><th>Name</th><th>Age</th><th>Location</th><th>Classification</th><th>Date</th>
    </tr></thead><tbody>${rows
      .map(
        (r) => `<tr class="submission-row">
        <td><img src="${r.photo_url}" alt="" onerror="this.style.display='none'" /></td>
        <td>${escapeHtml(r.name)}</td><td>${r.age}</td>
        <td>${escapeHtml(r.place_of_living)}</td>
        <td>${escapeHtml(r.classification_label)} (${(r.classification_confidence * 100).toFixed(0)}%)</td>
        <td>${new Date(r.created_at).toLocaleString()}</td></tr>`
      )
      .join("")}</tbody></table>`;
  } catch (err) {
    setMessage($("#msg"), err.message);
  }
}

async function loadAdmin() {
  const app = $("#app");
  app.innerHTML = `<div class="card"><h2>Admin – submissions</h2>
    <div id="msg" class="message hidden"></div>
    <div class="filters">
      <label>Min age<input id="f-min-age" type="number" /></label>
      <label>Max age<input id="f-max-age" type="number" /></label>
      <label>Gender<input id="f-gender" placeholder="male" /></label>
      <label>Location<input id="f-place" /></label>
      <label>Country<input id="f-country" /></label>
      <label>Search<input id="f-q" placeholder="name, country, label..." /></label>
      <button class="btn btn-primary" id="f-search">Search</button>
      <button class="btn" id="f-export">Export CSV</button>
    </div>
    <div id="list"></div></div>`;
  $("#f-search").onclick = () => searchAdmin();
  $("#f-export").onclick = () => exportAdminCsv();
  loadAdminStats();
  searchAdmin();
}

async function loadAdminStats() {
  try {
    const s = await api(`${SUB}/admin/stats`);
    const el = document.getElementById("stats") || document.createElement("div");
    if (!document.getElementById("stats")) {
      el.id = "stats";
      el.className = "filters";
      document.querySelector(".filters")?.before(el);
    }
    el.innerHTML = `
      <span class="message success" style="display:inline-block;margin:0">Total: <b>${s.total_submissions}</b></span>
      <span class="message success" style="display:inline-block;margin:0">Avg age: <b>${s.average_age ?? "—"}</b></span>
      <span class="message success" style="display:inline-block;margin:0">Last 7 days: <b>${s.submissions_last_7_days}</b></span>`;
  } catch {
    /* stats optional */
  }
}

async function exportAdminCsv() {
  try {
    const params = new URLSearchParams();
    const q = document.getElementById("f-q")?.value;
    if (q) params.set("q", q);
    const min = $("#f-min-age")?.value;
    const max = $("#f-max-age")?.value;
    if (min) params.set("min_age", min);
    if (max) params.set("max_age", max);
    const gender = $("#f-gender")?.value;
    const place = $("#f-place")?.value;
    const country = $("#f-country")?.value;
    if (gender) params.set("gender", gender);
    if (place) params.set("place_of_living", place);
    if (country) params.set("country_of_origin", country);
    const res = await fetch(`${SUB}/admin/submissions/export?${params}`, {
      headers: { Authorization: `Bearer ${state.token}` },
    });
    if (!res.ok) throw new Error("Export failed");
    const blob = await res.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "submissions.csv";
    a.click();
  } catch (err) {
    setMessage($("#msg"), err.message);
  }
}

async function searchAdmin() {
  const params = new URLSearchParams();
  const min = $("#f-min-age").value;
  const max = $("#f-max-age").value;
  const gender = $("#f-gender").value;
  const place = $("#f-place").value;
  const country = $("#f-country").value;
  const q = $("#f-q")?.value;
  if (min) params.set("min_age", min);
  if (max) params.set("max_age", max);
  if (gender) params.set("gender", gender);
  if (place) params.set("place_of_living", place);
  if (country) params.set("country_of_origin", country);
  if (q) params.set("q", q);
  const list = $("#list");
  list.textContent = "Loading…";
  try {
    const rows = await api(`${SUB}/admin/submissions?${params}`);
    if (!rows.length) {
      list.innerHTML = "<p>No matching submissions.</p>";
      return;
    }
    list.innerHTML = `<table><thead><tr>
      <th>ID</th><th>Photo</th><th>Name</th><th>Age</th><th>Gender</th>
      <th>Location</th><th>Country</th><th>Classification</th><th>Created</th>
    </tr></thead><tbody>${rows
      .map(
        (r) => `<tr>
        <td>${r.id}</td>
        <td><img src="${r.photo_url}" alt="" style="max-width:60px" onerror="this.style.display='none'" /></td>
        <td>${escapeHtml(r.name)}</td><td>${r.age}</td><td>${escapeHtml(r.gender)}</td>
        <td>${escapeHtml(r.place_of_living)}</td><td>${escapeHtml(r.country_of_origin)}</td>
        <td>${escapeHtml(r.classification_label)}</td>
        <td>${new Date(r.created_at).toLocaleString()}</td></tr>`
      )
      .join("")}</tbody></table>`;
  } catch (err) {
    setMessage($("#msg"), err.message);
  }
}

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function init() {
  await loadUser();
  renderNav();
  showView(state.token ? "submit" : "login");
}

init();
