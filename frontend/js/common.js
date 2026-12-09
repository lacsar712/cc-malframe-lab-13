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
  esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  },
  /* ---------- 章后门闩（试解析锁 / 主键拒因 / 热切换） ---------- */
  async guardView(slug) {
    return this.get("/api/gate/view/" + encodeURIComponent(slug));
  },
  async modeState() {
    return this.get("/api/gate/mode");
  },
  async switchMode(mode) {
    return this.post("/api/gate/mode", { mode });
  },
  async reconcile() {
    return this.get("/api/gate/reconcile");
  },
  // 状态写口：专门透传 409 的主键拒因码
  async postStatus(slug, id, status) {
    const r = await fetch("/api/" + slug + "/" + encodeURIComponent(id) + "/status", {
      method: "POST", credentials: "same-origin",
      headers: this.headers({ "Content-Type": "application/json" }),
      body: JSON.stringify({ status })
    });
    const data = await r.json().catch(() => ({}));
    return { http: r.status, ok: r.ok, data, error: data.error || "", reason_code: data.reason_code || "" };
  },
  renderModeBox(el) {
    if (!el) return;
    this.modeState().then((s) => {
      el.innerHTML =
        '<span class="chip ok">热切换指示</span> ' +
        '门闩视角 <b>' + this.esc(s.mode) + '</b> · 版本 <b>' + this.esc(s.version) + '</b>' +
        '<div class="muted" style="margin-top:4px">' + this.esc(s.write_guard || "") + "</div>" +
        '<div class="row" style="margin-top:8px" data-write-only>' +
        s.modes.map(m => '<button type="button" class="mode-btn" data-mode="' + this.esc(m) + '">' +
          (m === s.mode ? "● " : "") + this.esc(m) + "</button>").join("") +
        "</div>";
      el.querySelectorAll(".mode-btn").forEach((btn) => {
        btn.onclick = async () => {
          try {
            const r = await this.switchMode(btn.dataset.mode);
            this.flash("已热切换到 " + r.mode + "（版本 " + r.version + "）", false);
            this.renderModeBox(el);
            document.dispatchEvent(new Event("mf:modechanged"));
          } catch (e) { this.flash(e, true); }
        };
      });
    }).catch((e) => { el.textContent = e.message || String(e); });
  },
  renderGuardTable(el, view) {
    if (!el) return;
    const items = view.items || [];
    if (!items.length) { el.innerHTML = '<p class="muted">暂无数据</p>'; return; }
    const keyField = view.key_field;
    const head = ["id", keyField, "status", "试解析锁/现行徽", "绿/红", "主键拒因"];
    const rows = items.map((r) => {
      const seal = r.seal || {};
      // 试解析徽与现行徽禁并写：影子试解只显示锁，不显示现行
      const badges = [];
      if (seal.is_trial) {
        badges.push(seal.shadow_trial
          ? '<span class="chip lock">试解析锁·影子</span>'
          : '<span class="chip">试解</span>');
      }
      if (seal.latched) badges.push('<span class="chip lock">盖章闩锁</span>');
      if (seal.current && !seal.shadow_trial) badges.push('<span class="chip ok">现行</span>');
      const green = seal.green
        ? '<span class="chip ok">绿·可推进</span>'
        : '<span class="chip warn">红·不可再解</span>';
      const reason = seal.reason_code
        ? '<span class="reason" title="' + this.esc(seal.reason_zh) + '"><b>' + this.esc(seal.reason_code) +
          '</b><br><span class="muted">' + this.esc(seal.reason_zh) + "</span></span>"
        : '<span class="muted">—</span>';
      return "<tr class=\"" + (seal.shadow_trial ? "row-shadow" : "") + "\">" +
        "<td>" + (r.id ?? "") + "</td>" +
        "<td>" + this.esc(r[keyField]) + "</td>" +
        "<td>" + this.chipForStatus(r.status) + "</td>" +
        "<td>" + badges.join(" ") + "</td>" +
        "<td>" + green + "</td>" +
        "<td>" + reason + "</td></tr>";
    });
    el.innerHTML = "<table><thead><tr>" + head.map(h => "<th>" + h + "</th>").join("") +
      "</tr></thead><tbody>" + rows.join("") + "</tbody></table>" +
      '<p class="muted">门闩视角 ' + this.esc(view.mode) + " · 版本 " + this.esc(view.version) +
      " · 同一主键仅一副现行，章后影子试解析不现行、不发绿</p>";
  },
  renderReconcile(el) {
    if (!el) return;
    this.reconcile().then((rep) => {
      const hard = rep.hard_failures || [];
      const warns = rep.warnings || [];
      const diffs = rep.mode_diff || [];
      const head = rep.ok
        ? '<span class="chip ok">页面对账通过</span>'
        : '<span class="chip warn">页面对账失败</span>';
      const diff = diffs.length
        ? '<span class="chip warn">热切换两侧分类不一致 ' + diffs.length + "</span>"
        : '<span class="chip ok">seal/chain 分类逐行一致</span>';
      const hardHtml = hard.length
        ? "<ul>" + hard.slice(0, 12).map(f => "<li><span class=\"chip warn\">" + this.esc(f.code) + "</span> " +
            this.esc(f.table) + "#" + this.esc(f.id) + " " + this.esc(f.text) + "</li>").join("") + "</ul>"
        : '<p class="muted">无硬失败（影子未当现行、无假绿、同键唯一现行）</p>';
      const warnHtml = warns.length
        ? "<ul>" + warns.slice(0, 12).map(w => "<li><span class=\"chip lock\">" + this.esc(w.code) + "</span> " +
            this.esc(w.table) + " " + this.esc(w.key) + " " + this.esc(w.text) + "</li>").join("") + "</ul>"
        : '<p class="muted">无锁定告警</p>';
      el.innerHTML = head + " " + diff +
        ' <span class="chip">视角 ' + this.esc(rep.mode) + " v" + this.esc(rep.version) + "</span>" +
        ' <span class="chip">试解析集合 ' + this.esc((rep.trial_digest || {})._total) + " 条</span>" +
        "<h4>硬失败</h4>" + hardHtml +
        "<h4>章后锁定（影子试解析，不现行不发绿）</h4>" + warnHtml;
    }).catch((e) => { el.textContent = e.message || String(e); });
  },
  // 三页统一接线：门闩表 + 热切换指示 + 对账 + 状态推进写口
  guardPage(slug) {
    const tableEl = document.getElementById("guard-table");
    const modeEl = document.getElementById("mode-box");
    const recEl = document.getElementById("reconcile-box");
    const form = document.getElementById("status-form");
    const refresh = () => {
      this.guardView(slug).then(v => this.renderGuardTable(tableEl, v)).catch(e => this.flash(e, true));
      this.renderModeBox(modeEl);
      this.renderReconcile(recEl);
    };
    refresh();
    setInterval(refresh, 3000); // 热切换指示在线轮询
    document.addEventListener("mf:modechanged", refresh);
    const btn = document.getElementById("btn-guard-refresh");
    if (btn) btn.onclick = () => refresh();
    if (form) {
      form.onsubmit = async (e) => {
        e.preventDefault();
        const id = document.getElementById("status-id").value.trim();
        const status = document.getElementById("status-target").value.trim();
        if (!id || !status) { this.flash("行ID与目标状态必填", true); return; }
        const r = await this.postStatus(slug, id, status);
        if (r.ok) {
          this.flash("状态推进成功：" + status, false);
        } else if (r.http === 409) {
          // 章后试解析意图即便前端禁用，后端 409 仍是最终闸门
          this.flash("退回被门闩拒绝 [" + r.reason_code + "] " + r.error, true);
        } else {
          this.flash(r.error || ("HTTP " + r.http), true);
        }
        form.reset();
        refresh();
      };
    }
    return { refresh };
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
