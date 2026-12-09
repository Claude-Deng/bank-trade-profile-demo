/* GEI customer service portal — phase 1 framework (vanilla ES2018, no build step). */
(function () {
  "use strict";

  var API = "/v1/portal";
  var SKEY = "gei.portal.session";
  var SESSION = null;

  var view = document.getElementById("view");
  var rail = document.getElementById("prail");
  var ctxEl = document.getElementById("pctx");
  var roleEl = document.getElementById("prole");
  var logoutBtn = document.getElementById("plogout");

  var ROLES = {
    customer: { cn: "客户", en: "Customer", home: "#/customer" },
    admin: { cn: "内部员工", en: "Admin", home: "#/admin" },
    data: { cn: "数据人员", en: "Data Ops", home: "#/data" },
    sys: { cn: "系统管理员", en: "System Admin", home: "#/sys" }
  };

  var NAVS = {
    landing: [["#/", "入口总览"], ["#/sys", "系统管理（预留）"]],
    customer: [["#/customer", "客户工作台"], ["#/customer/requests", "我的需求"], ["#/customer/requests/new", "创建需求"]],
    admin: [["#/admin", "管理工作台"], ["#/admin/customers", "客户管理"], ["#/admin/requests", "需求管理"]],
    data: [["#/data", "我的工作任务"], ["#/data/sources", "原始资料管理"], ["#/data/deliveries", "数据交付管理"]],
    sys: [["#/sys", "系统管理（预留）"]]
  };

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function node(html) {
    var box = document.createElement("div");
    box.innerHTML = html.trim();
    return box.firstElementChild;
  }
  function loadSession() {
    try { SESSION = JSON.parse(sessionStorage.getItem(SKEY) || "null"); } catch (e) { SESSION = null; }
    return SESSION;
  }
  function saveSession(v) {
    SESSION = v;
    if (v) sessionStorage.setItem(SKEY, JSON.stringify(v));
    else sessionStorage.removeItem(SKEY);
  }
  function api(path, opts) {
    opts = opts || {};
    var headers = opts.headers || {};
    if (SESSION && SESSION.token) headers.Authorization = "Bearer " + SESSION.token;
    if (opts.body) headers["Content-Type"] = "application/json";
    return fetch(API + path, {
      method: opts.method || "GET",
      headers: headers,
      body: opts.body ? JSON.stringify(opts.body) : undefined
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (body) {
        if (!r.ok) {
          var err = new Error(body.detail || ("HTTP " + r.status));
          err.status = r.status;
          throw err;
        }
        return body;
      });
    });
  }

  /* ---------- routing ---------- */
  function routeName() {
    var raw = location.hash.replace(/^#\/?/, "");
    return raw.split("/").filter(Boolean).join("/");
  }

  var ROUTES = {
    "": { render: renderLanding, chrome: "landing" },
    "sys": { render: renderSys, chrome: "landing" },
    "customer/login": { render: function () { return renderLogin("customer"); } },
    "customer/register": { render: renderRegister },
    "customer": { render: renderCustomerHome, guard: "customer", chrome: "customer" },
    "customer/requests": { render: renderCustomerRequests, guard: "customer", chrome: "customer" },
    "customer/requests/new": { render: renderCustomerNew, guard: "customer", chrome: "customer" },
    "admin/login": { render: function () { return renderLogin("admin"); } },
    "admin": { render: renderAdminHome, guard: "admin", chrome: "admin" },
    "admin/customers": { render: renderAdminCustomers, guard: "admin", chrome: "admin" },
    "admin/requests": { render: renderAdminRequests, guard: "admin", chrome: "admin" },
    "data/login": { render: function () { return renderLogin("data"); } },
    "data": { render: renderDataHome, guard: "data", chrome: "data" },
    "data/tasks": { render: renderDataTasks, guard: "data", chrome: "data" },
    "data/sources": { render: renderDataSources, guard: "data", chrome: "data" },
    "data/deliveries": { render: renderDataDeliveries, guard: "data", chrome: "data" }
  };

  function route() {
    loadSession();
    var name = routeName();
    var hit = ROUTES[name] || ROUTES[""];
    if (hit.guard && (!SESSION || SESSION.role !== hit.guard)) {
      location.hash = "#/" + hit.guard + "/login";
      return;
    }
    paintChrome(hit.chrome || (hit.guard || "landing"));
    var out = hit.render();
    view.innerHTML = "";
    if (out) view.appendChild(out);
    window.scrollTo(0, 0);
  }

  function paintChrome(chrome) {
    var items = NAVS[chrome] || NAVS.landing;
    var here = "#" + (location.hash.replace(/^#/, "") || "/");
    var navHtml = items.map(function (it) {
      var on = here === it[0] ? " on" : "";
      return '<a class="' + on.trim() + '" href="' + it[0] + '"><span class="dot"></span>' + esc(it[1]) + "</a>";
    }).join("");
    var extra = "";
    if (chrome === "landing" && !SESSION) {
      extra = '<div class="ghost" style="margin-top:16px">角色登录</div><nav class="pnav">' +
        ["customer", "admin", "data"].map(function (r) {
          return '<a href="#/' + r + '/login"><span class="dot"></span>登录 · ' + ROLES[r].cn + "</a>";
        }).join("") + "</nav>";
    }
    rail.innerHTML = '<div class="ghost">工作入口</div><nav class="pnav">' + navHtml + "</nav>" + extra;

    if (SESSION) {
      roleEl.hidden = false;
      roleEl.textContent = (ROLES[SESSION.role] || {}).cn || SESSION.role;
      ctxEl.textContent = SESSION.org ? SESSION.org + " · " + SESSION.name : (SESSION.name || "");
      logoutBtn.hidden = false;
    } else {
      roleEl.hidden = true;
      logoutBtn.hidden = true;
      ctxEl.textContent = "第一阶段框架 · 演示身份，非生产认证";
    }
  }

  /* ---------- shared blocks ---------- */
  function head(title, sub, where) {
    return '<div class="crumb">GEI 客户服务 / ' + esc(where) + "</div>" +
      '<h1 class="ph">' + esc(title) + "</h1>" +
      '<p class="psub">' + esc(sub) + "</p>";
  }
  function kpis(items) {
    return '<div class="pgrid g4">' + items.map(function (i) {
      return '<div class="pcard kpi"><div class="lab">' + esc(i[0]) + "</div>" +
        '<div class="val">' + esc(i[1]) + "</div>" +
        '<div class="note">' + esc(i[2] || "") + "</div></div>";
    }).join("") + "</div>";
  }
  function empty(title, text) {
    return '<div class="empty"><b>' + esc(title) + "</b>" + esc(text) + "</div>";
  }
  function table(headers, emptyText) {
    return '<table class="ptable"><thead><tr>' + headers.map(function (x) {
      return "<th>" + esc(x) + "</th>";
    }).join("") + "</tr></thead><tbody><tr><td colspan=\"" + headers.length + '">' +
      '<div class="empty" style="border:0;background:transparent;padding:22px">' + esc(emptyText) + "</div>" +
      "</td></tr></tbody></table>";
  }
  function demoNote(text) {
    return '<div class="demo">' + text + "</div>";
  }

  /* ---------- landing ---------- */
  function renderLanding() {
    var wrap = node("<div>" + head(
      "客户服务工作台",
      "为未来的客户服务系统建立统一的三个工作入口；本阶段只搭框架，业务功能逐步接入。",
      "入口总览"
    ) + '<div class="pgrid g2" id="entCards"></div>' +
      '<div class="pcard"><h3>本阶段的边界</h3>' +
      '<p class="cap">页面可访问、角色可区分、空状态明确；不包含在线报价、支付、真实工单流转与生产认证。</p>' +
      demoNote("演示登录账号：customer@demo / admin@demo / data@demo，密码均为 <b>demo1234</b>。该登录仅为演示，不写入数据库。") +
      "</div></div>");

    var cards = [
      ["客户入口", "Customer Portal", "客户注册、登录、个人工作台、我的需求与创建需求。",
       "登录 / 注册 / 工作台 / 我的需求 / 创建需求",
       SESSION && SESSION.role === "customer" ? "#/customer" : "#/customer/login", "框架已建立"],
      ["内部管理入口", "Admin Portal", "内部员工登录、管理工作台、客户管理与需求管理。",
       "登录 / 管理工作台 / 客户管理 / 需求管理",
       SESSION && SESSION.role === "admin" ? "#/admin" : "#/admin/login", "框架已建立"],
      ["数据处理入口", "Data Operations", "数据人员登录、我的工作任务、原始资料管理与数据交付管理。",
       "登录 / 工作任务 / 原始资料 / 数据交付",
       SESSION && SESSION.role === "data" ? "#/data" : "#/data/login", "框架已建立"],
      ["系统管理入口", "System Administration", "为未来的系统管理员预留：用户与角色、权限、审计与系统配置。",
       "入口预留，本阶段不开放", "#/sys", "预留"]
    ];
    var host = wrap.querySelector("#entCards");
    cards.forEach(function (c) {
      host.appendChild(node(
        '<div class="pcard ent"><div class="top"><span class="ico">' + esc(c[0].slice(0, 1)) + "</span>" +
        "<div><h3>" + esc(c[0]) + '</h3><div class="cap" style="margin:0">' + esc(c[1]) + "</div></div></div>" +
        "<p>" + esc(c[2]) + "</p>" +
        '<div class="cap">' + esc(c[3]) + "</div>" +
        '<div class="foot"><span class="tag ' + (c[5] === "预留" ? "warn" : "ok") + '">' + esc(c[5]) + "</span>" +
        '<a class="pbtn" style="padding:7px 12px" href="' + c[4] + '">进入</a></div></div>'
      ));
    });
    return wrap;
  }

  function renderSys() {
    return node("<div>" + head(
      "系统管理",
      "系统管理员入口已预留，本阶段只展示规划范围，不开放任何管理操作。",
      "系统管理（预留）"
    ) +
      '<div class="pcard" style="max-width:720px"><h3>规划范围</h3>' +
      '<ul class="bullets"><li>账号、角色与权限（客户 / 内部员工 / 数据人员 / 系统管理员）</li>' +
      "<li>组织与团队、客户归属</li><li>审计日志与操作留痕</li><li>系统参数与通知配置</li></ul>" +
      demoNote("该入口在第二阶段随统一认证一起开放；现在点击任何入口都会回到框架页。") +
      '<div class="foot" style="margin-top:14px"><a class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" href="#/">返回入口总览</a></div></div></div>');
  }

  /* ---------- auth ---------- */
  function renderLogin(role) {
    var meta = ROLES[role];
    var wrap = node("<div>" + head(
      meta.cn + "登录",
      "使用演示账号进入" + meta.cn + "工作区；生产认证将在第二阶段接入。",
      meta.cn
    ) + '<div class="pcard"><div class="rolebadge">当前入口：' + esc(meta.en) + " · " + esc(meta.cn) + "</div>" +
      '<form class="pform" id="loginForm">' +
      '<div class="field"><label>账号</label><input id="acc" autocomplete="username" value="' + esc(role + "@demo") + '"></div>' +
      '<div class="field"><label>密码</label><input id="pwd" type="password" autocomplete="current-password" value="demo1234"></div>' +
      '<button class="pbtn" type="submit" style="width:100%">登录</button>' +
      '<div class="err" id="err"></div>' +
      demoNote("演示账号：<b>" + esc(role + "@demo") + "</b> / <b>demo1234</b>。此登录不写入数据库，仅用于验证页面与角色框架。") +
      "</form>" +
      (role === "customer" ? '<p class="hint">还没有账号？<a href="#/customer/register">客户注册</a></p>' : "") +
      '<p class="hint"><a href="#/">返回入口总览</a></p></div></div>');

    wrap.querySelector("#loginForm").addEventListener("submit", function (ev) {
      ev.preventDefault();
      var err = wrap.querySelector("#err");
      err.textContent = "";
      api("/demo-login", {
        method: "POST",
        body: {
          role: role,
          account: wrap.querySelector("#acc").value.trim(),
          password: wrap.querySelector("#pwd").value
        }
      }).then(function (res) {
        saveSession(res.session);
        location.hash = meta.home;
        route();
      }).catch(function (e) {
        err.textContent = e.status === 401
          ? "账号或密码不正确（演示账号见下方提示）。"
          : ("登录失败：" + e.message);
      });
    });
    return wrap;
  }

  function renderRegister() {
    var wrap = node("<div>" + head(
      "客户注册",
      "第一阶段只建立注册入口；提交后获得演示会话，不写入客户主数据。",
      "客户注册"
    ) + '<div class="pcard"><form class="pform" id="regForm">' +
      '<div class="field"><label>联系人姓名</label><input id="name" placeholder="例如：张先生"></div>' +
      '<div class="field"><label>工作邮箱</label><input id="email" type="email" placeholder="name@company.com"></div>' +
      '<div class="field"><label>公司名称</label><input id="company" placeholder="例如：Demo Trading Co."></div>' +
      '<button class="pbtn" type="submit" style="width:100%">注册并进入工作台</button>' +
      '<div class="err" id="err"></div>' +
      demoNote("演示注册使用固定密码 <b>demo1234</b>；账号仅保存在当前服务进程内，重启即失效。正式注册与客户主数据在第二阶段接入。") +
      '</form><p class="hint">已有账号？<a href="#/customer/login">返回登录</a></p></div></div>');

    wrap.querySelector("#regForm").addEventListener("submit", function (ev) {
      ev.preventDefault();
      var err = wrap.querySelector("#err");
      err.textContent = "";
      api("/demo-register", {
        method: "POST",
        body: {
          name: wrap.querySelector("#name").value.trim(),
          email: wrap.querySelector("#email").value.trim(),
          company: wrap.querySelector("#company").value.trim()
        }
      }).then(function (res) {
        saveSession(res.session);
        location.hash = "#/customer";
        route();
      }).catch(function (e) {
        err.textContent = e.status === 409 ? "该邮箱已注册（演示）。" : ("注册失败：" + e.message);
      });
    });
    return wrap;
  }

  /* ---------- customer ---------- */
  function renderCustomerHome() {
    return node("<div>" + head(
      "客户工作台",
      "欢迎回来，" + (SESSION.name || "客户") + "。本阶段展示入口与空状态。",
      "客户工作台"
    ) + kpis([["我的需求", "0", "全部状态"], ["进行中", "0", "处理中"], ["待补充", "0", "等待资料"], ["已交付", "0", "历史交付"]]) +
      '<div class="pgrid g2"><div class="pcard"><h3>最近需求</h3><div class="cap">按更新时间排序</div>' +
      empty("还没有需求", "点击“创建需求”提交第一条需求；本阶段表单只展示结构，不会真正提交。") +
      '<div style="margin-top:12px"><a class="pbtn" href="#/customer/requests/new">创建需求</a> ' +
      '<a class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" href="#/customer/requests">查看全部</a></div></div>' +
      '<div class="pcard"><h3>账号与权限</h3><div class="cap">当前会话</div>' +
      demoNote("角色：<b>客户</b> · 账号：<b>" + esc(SESSION.account) + "</b> · 公司：<b>" + esc(SESSION.org || "—") + "</b><br>" +
        "该身份由演示登录建立，尚未接入生产认证与客户主数据。") +
      "</div></div></div>");
  }

  function renderCustomerRequests() {
    return node("<div>" + head(
      "我的需求",
      "客户提交的需求会在这里跟踪状态；本阶段只有空列表。",
      "我的需求"
    ) + '<div class="pcard"><div class="rowline"><div class="cap" style="margin:0">共 0 条</div>' +
      '<a class="pbtn" style="padding:7px 12px" href="#/customer/requests/new">创建需求</a></div>' +
      table(["编号", "需求标题", "类型", "状态", "更新时间"], "还没有需求记录") + "</div></div>");
  }

  function renderCustomerNew() {
    return node("<div>" + head(
      "创建需求",
      "填写需求信息；提交能力将在第二阶段开放，当前表单不会写入数据。",
      "创建需求"
    ) + '<div class="pcard"><form class="pform" id="reqForm">' +
      '<div class="field"><label>需求标题</label><input placeholder="例如：越南咖啡出口商尽调"></div>' +
      '<div class="field"><label>需求类型</label><select><option>企业尽调</option><option>贸易与市场数据</option><option>风险与合规核查</option><option>其他</option></select></div>' +
      '<div class="field"><label>目标企业 / 市场</label><input placeholder="企业名称、MST 或国家/地区"></div>' +
      '<div class="field"><label>期望交付日期</label><input type="date"></div>' +
      '<div class="field"><label>需求说明</label><textarea rows="4" placeholder="希望了解的内容、用途与交付形式"></textarea></div>' +
      '<button class="pbtn" type="button" disabled>提交（第二阶段开放）</button>' +
      '<p class="hint">当前阶段只验证页面结构与角色入口，不会创建工单。</p>' +
      "</form></div></div>");
  }

  /* ---------- admin ---------- */
  function renderAdminHome() {
    return node("<div>" + head(
      "管理工作台",
      "内部员工视角：客户与需求的统一入口；本阶段展示空状态。",
      "管理工作台"
    ) + kpis([["客户总数", "0", "尚未接入客户主数据"], ["待处理需求", "0", "全部分类"], ["待交付", "0", "交付队列"], ["今日新增", "0", "当日"]]) +
      '<div class="pgrid g2"><div class="pcard"><h3>客户管理</h3><div class="cap">客户主体、联系人与归属</div>' +
      empty("客户列表为空", "第二阶段接入客户主数据后，这里显示客户、联系人与服务负责人。") +
      '<div style="margin-top:12px"><a class="pbtn" href="#/admin/customers">进入客户管理</a></div></div>' +
      '<div class="pcard"><h3>需求管理</h3><div class="cap">需求分派、进度与交付</div>' +
      empty("需求队列为空", "客户提交需求后进入这里；当前阶段不建立工单。") +
      '<div style="margin-top:12px"><a class="pbtn" href="#/admin/requests">进入需求管理</a></div></div></div></div>');
  }

  function renderAdminCustomers() {
    return node("<div>" + head(
      "客户管理",
      "内部员工维护客户与联系人；本阶段为空状态。",
      "客户管理"
    ) + '<div class="pcard"><div class="cap">共 0 家客户</div>' +
      table(["客户名称", "联系人", "邮箱", "服务负责人", "状态"], "还没有客户记录") + "</div></div>");
  }

  function renderAdminRequests() {
    return node("<div>" + head(
      "需求管理",
      "内部员工处理客户需求；本阶段为空状态。",
      "需求管理"
    ) + '<div class="pcard"><div class="cap">共 0 条需求</div>' +
      table(["编号", "客户", "需求类型", "状态", "负责人", "更新时间"], "还没有需求记录") + "</div></div>");
  }

  /* ---------- data ops ---------- */
  function renderDataHome() {
    return node("<div>" + head(
      "我的工作任务",
      "数据人员视角：任务、原始资料与交付；本阶段展示空状态。",
      "我的工作任务"
    ) + kpis([["待处理任务", "0", "分配给我"], ["原始资料", "0", "待归档"], ["待交付", "0", "已质检"], ["今日完成", "0", "当日"]]) +
      '<div class="pgrid g2"><div class="pcard"><h3>原始资料管理</h3><div class="cap">客户上传、外部来源与整理状态</div>' +
      empty("暂无原始资料", "第二阶段接入上传与来源登记后，这里显示待整理资料。") +
      '<div style="margin-top:12px"><a class="pbtn" href="#/data/sources">进入原始资料</a></div></div>' +
      '<div class="pcard"><h3>数据交付管理</h3><div class="cap">交付包、质检与客户确认</div>' +
      empty("暂无交付任务", "数据整理完成后在这里生成交付记录。") +
      '<div style="margin-top:12px"><a class="pbtn" href="#/data/deliveries">进入交付管理</a></div></div></div></div>');
  }

  function renderDataTasks() {
    return node("<div>" + head(
      "我的工作任务",
      "数据人员的任务列表；本阶段为空状态。",
      "我的工作任务"
    ) + '<div class="pcard">' +
      table(["任务编号", "类型", "优先级", "状态", "截止时间"], "还没有分配给我的任务") + "</div></div>");
  }

  function renderDataSources() {
    return node("<div>" + head(
      "原始资料管理",
      "客户资料与外部来源的登记；本阶段为空状态。",
      "原始资料管理"
    ) + '<div class="pcard">' +
      table(["资料编号", "来源", "类型", "接收时间", "状态"], "还没有原始资料记录") + "</div></div>");
  }

  function renderDataDeliveries() {
    return node("<div>" + head(
      "数据交付管理",
      "交付包与客户确认；本阶段为空状态。",
      "数据交付管理"
    ) + '<div class="pcard">' +
      table(["交付编号", "客户", "关联需求", "状态", "交付时间"], "还没有交付记录") + "</div></div>");
  }

  /* ---------- boot ---------- */
  logoutBtn.addEventListener("click", function () {
    api("/logout", { method: "POST" }).catch(function () {}).then(function () {
      saveSession(null);
      location.hash = "#/";
      route();
    });
  });
  window.addEventListener("hashchange", route);
  loadSession();
  if (SESSION && SESSION.token) {
    api("/session")
      .then(function (s) { saveSession(Object.assign({ token: SESSION.token }, s)); route(); })
      .catch(function () { saveSession(null); route(); });
  } else {
    route();
  }
})();
