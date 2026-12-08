window.MF = {
  tokenKey: "malframe_token",
  getToken() { try { return sessionStorage.getItem(this.tokenKey) || ""; } catch (_) { return ""; } },
  setToken(token) {
    try {
      if (token) sessionStorage.setItem(this.tokenKey, token);
      else sessionStorage.removeItem(this.tokenKey);
    } catch (_) {}
  },
  headers(extra) {
    const h = Object.assign({}, extra || {});
    const token = this.getToken();
    if (token) h["X-Malframe-Token"] = token;
    return h;
  },
  wireChrome() {
    const btn = document.getElementById("btn-logout");
    if (btn && !btn.dataset.bound) {
      btn.dataset.bound = "1";
      btn.onclick = async () => {
        try { await this.post("/api/logout", {}); } catch (_) {}
        this.setToken("");
        location.href = "/login";
      };
    }
    document.querySelectorAll("nav.mf-bottom a").forEach((a) => {
      if (location.pathname.endsWith(a.getAttribute("href"))) a.classList.add("active");
    });
  },
  chipForStatus(st) {
    const s = String(st || "");
    if (["失败", "截断", "坏魔数", "越界"].some((x) => s.includes(x))) return '<span class="chip warn">' + s + "</span>";
    if (["正式", "已签发", "已完成"].some((x) => s.includes(x))) return '<span class="chip ok">' + s + "</span>";
    return '<span class="chip">' + s + "</span>";
  },
  async boot(title) {
    this.wireChrome();
    let me = null;
    try { me = await this.get("/api/me"); } catch (_) { me = null; }
    if (!me || !me.user) { location.href = "/login"; return; }
    const banner = document.getElementById("session-banner");
    if (banner) banner.textContent = me.user.username + " · " + me.user.role + (title ? " · " + title : "");
    if (me.user.role !== "dispatcher") {
      document.querySelectorAll("[data-write-only]").forEach((el) => {
        el.style.opacity = .5;
        el.querySelectorAll("input,button,select,textarea").forEach(i => i.disabled = true);
      });
    }
    this.renderChainHint();
  },
  renderChainHint() {
    const box = document.getElementById("triage-hint");
    if (!box) return;
    this.get("/api/gate/triage").then((data) => {
      if (!data.items || !data.items.length) {
        box.innerHTML = '<span class="chip ok">当前无阻断提示</span>';
        return;
      }
      box.innerHTML = "<p class=\"muted\">共 " + data.count + " 条</p><ul>" +
        data.items.slice(0, 12).map(i => "<li>" + this.chipForStatus(i.kind) + " " + i.ref + " · " + i.text + "</li>").join("") +
        "</ul>";
    }).catch((e) => { box.textContent = e.message || String(e); });
  },
  renderReadiness(el, readiness) {
    if (!el || !readiness) return;
    el.innerHTML = "<p>" + (readiness.summary_zh || "") + "</p>" + (readiness.checks || []).map(c =>
      '<div class="chip ' + (c.ok ? "ok" : "warn") + '">' + c.title + ": " + (c.ok ? "可继续" : "阻断") + '</div> <span class="muted">' + c.detail + "</span><br/>"
    ).join("");
  },
  async get(url) {
    const r = await fetch(url, { credentials: "same-origin", headers: this.headers() });
    if (r.status === 401) { this.setToken(""); location.href = "/login"; throw new Error("未登录"); }
    return r.json();
  },
  async post(url, body) {
    const r = await fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: this.headers({ "Content-Type": "application/json" }),
      body: JSON.stringify(body || {})
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || data.reason || ("HTTP " + r.status));
    return data;
  },
  async api(method, url, body) {
    if (method === "GET") return this.get(url);
    const data = await this.post(url, body);
    if (data.token) this.setToken(data.token);
    return data;
  },
  renderTable(el, rows, prefer) {
    if (!el) return;
    if (!rows || !rows.length) { el.innerHTML = "<p class=\"muted\">暂无数据</p>"; return; }
    const keys = prefer && prefer.length ? [...new Set([...prefer, ...Object.keys(rows[0])])] : Object.keys(rows[0]);
    el.innerHTML = "<table><thead><tr>" + keys.map(k => "<th>" + k + "</th>").join("") + "</tr></thead><tbody>" +
      rows.map(r => "<tr>" + keys.map(k => {
        if (k === "status") return "<td>" + MF.chipForStatus(r[k]) + "</td>";
        return "<td>" + (r[k] ?? "") + "</td>";
      }).join("") + "</tr>").join("") + "</tbody></table>";
  },
  flash(msg, err) {
    const bar = document.getElementById("flash-bar");
    if (!bar) { alert(msg); return; }
    bar.classList.remove("hidden");
    bar.classList.toggle("err", !!err);
    bar.textContent = String(msg && msg.message ? msg.message : msg);
  }
};
MF.wireChrome();
