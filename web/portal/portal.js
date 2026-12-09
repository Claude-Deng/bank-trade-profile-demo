/* GEI customer service portal — phase 2 (real accounts, requests, files). */
(function () {
  "use strict";

  var view = document.getElementById("view");
  var rail = document.getElementById("prail");
  var ctxEl = document.getElementById("pctx");
  var roleEl = document.getElementById("prole");
  var logoutBtn = document.getElementById("plogout");

  var PT = window.PT || { t: function (x) { return x; }, pick: function (o) {
    return typeof o === "string" ? o : (o && (o.zh || o.en)) || "";
  }, apply: function () {} };
  var T = function (x) { return PT.t(x); };
  var PICK = function (o) { return PT.pick(o); };

  var STATE = { customer: null, csrf: null, config: null, catalog: null };
  var W = null; // request wizard state

  var STATUS = {
    submitted: { zh: T("已提交"), en: "Submitted", vi: "Đã gửi" },
    processing: { zh: T("处理中"), en: "Processing", vi: "Đang xử lý" },
    waiting_customer: { zh: T("等待客户补充"), en: "Waiting for customer", vi: "Chờ khách bổ sung" },
    completed: { zh: T("已完成"), en: "Completed", vi: "Hoàn thành" },
    closed: { zh: T("已关闭"), en: "Closed", vi: "Đã đóng" }
  };

  var ROLES = {
    customer: { cn: T("客户"), home: "#/customer" },
    admin: { cn: T("内部员工"), home: "#/admin" },
    data: { cn: T("数据人员"), home: "#/data" },
    sys: { cn: T("系统管理员"), home: "#/sys" }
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
  function bytes(n) {
    if (n == null) return "—";
    if (n < 1024) return n + " B";
    if (n < 1048576) return (n / 1024).toFixed(1) + " KB";
    return (n / 1048576).toFixed(1) + " MB";
  }
  function fmt(ts) {
    if (!ts) return "—";
    var d = new Date(ts);
    if (isNaN(d.getTime())) return ts;
    var p = function (x) { return String(x).padStart(2, "0"); };
    return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()) + " " + p(d.getHours()) + ":" + p(d.getMinutes());
  }
  function pill(status) {
    var m = STATUS[status] || { zh: status, en: status, vi: status };
    return '<span class="pill ' + esc(status) + '">' + esc(m[0]) + "</span>";
  }
  function api(path, opts) {
    opts = opts || {};
    var headers = opts.headers || {};
    var init = { method: opts.method || "GET", headers: headers, credentials: "same-origin" };
    if (opts.body !== undefined) {
      headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(opts.body);
    }
    if (opts.form) init.body = opts.form;
    if (init.method !== "GET" && STATE.csrf) headers["X-CSRF-Token"] = STATE.csrf;
    return fetch("/v1/portal" + path, init).then(function (r) {
      var ct = r.headers.get("content-type") || "";
      var parse = ct.indexOf("application/json") >= 0 ? r.json() : r.text();
      return parse.catch(function () { return {}; }).then(function (body) {
        if (!r.ok) {
          var err = new Error((body && (body.detail || body.message)) || ("HTTP " + r.status));
          err.status = r.status;
          err.data = body;
          throw err;
        }
        return body;
      });
    });
  }
  function fail(el, e) {
    var msg = e && e.message ? e.message : String(e);
    if (el) el.innerHTML = '<div class="notice err">' + esc(msg) + "</div>";
  }

  /* ---------------- chrome ---------------- */
  var NAVS = {
    landing: [["#/", T("入口总览")], ["#/sys", T("系统管理（预留）")]],
    customer: [
      ["#/customer", T("客户工作台")],
      ["#/customer/requests", T("我的需求")],
      ["#/customer/requests/new", T("创建需求")],
      ["#/account", T("账户资料")]
    ]
  };

  function activeKey() {
    var h = location.hash.replace(/^#\/?/, "");
    if (!h) return "#/";
    var path = "#/" + h.split("?")[0];
    if (path.indexOf("#/customer/requests/") === 0 && path !== "#/customer/requests/new") return "#/customer/requests";
    return path;
  }
  function paintChrome(area) {
    var items = NAVS[area] || NAVS.landing;
    var active = activeKey();
    rail.innerHTML =
      '<div class="ghost">' + (area === "customer" ? T("客户工作区") : T("工作入口")) + "</div>" +
      '<nav class="pnav">' + items.map(function (it) {
        return '<a class="' + (active === it[0] ? "on" : "") + '" href="' + it[0] + '"><span class="dot"></span>' + esc(it[1]) + "</a>";
      }).join("") + "</nav>" +
      (area === "customer" ? "" :
        '<div class="ghost" style="margin-top:16px">角色入口</div><nav class="pnav">' +
        [["customer", T("客户")], ["admin", T("内部员工")], ["data", T("数据人员")]].map(function (r) {
          return '<a href="#/' + r[0] + '/login"><span class="dot"></span>' + T("登录") + " · " + esc(r[1]) + "</a>";
        }).join("") + "</nav>");

    if (STATE.customer) {
      roleEl.hidden = false;
      roleEl.textContent = T("客户");
      ctxEl.textContent = (STATE.customer.company_name || "") + " · " + (STATE.customer.contact_name || "");
      logoutBtn.hidden = false;
    } else {
      roleEl.hidden = true;
      logoutBtn.hidden = true;
      ctxEl.textContent = T("真实客户账户 · 数据与情报平台分离");
    }
  }

  function head(title, sub, where) {
    return '<div class="crumb">GEI 客户服务 / ' + esc(where) + "</div>" +
      '<h1 class="ph">' + esc(title) + "</h1><p class=\"psub\">" + esc(sub) + "</p>";
  }

  /* ---------------- routes ---------------- */
  function route() {
    var raw = location.hash.replace(/^#\/?/, "");
    var path = raw.split("?")[0].replace(/\/+$/, "");
    var guard = /^customer(\/|$)/.test(path) || path === "account";
    if (guard && !STATE.customer) {
      location.hash = "#/login";
      return;
    }
    if (path === "" ) return paintLanding();
    if (path === "login") return paintLogin();
    if (path === "register") return paintRegister();
    if (path === "verify") return paintVerify();
    if (path === "customer") return paintDashboard();
    if (path === "customer/requests") return paintRequests();
    if (path === "customer/requests/new") return paintWizard();
    if (/^customer\/requests\/[^/]+$/.test(path)) return paintRequestDetail(path.split("/")[2]);
    if (path === "account") return paintAccount();
    if (path === "admin" || path === "data" || path === "sys") return paintPlaceholder(path);
    location.hash = "#/";
  }

  function paintLanding() {
    paintChrome("landing");
    var s = STATE.customer;
    view.innerHTML =
      '<div class="pcard" style="background:linear-gradient(120deg,#143A5A,#1C4C73 60%,#146B6B);color:#fff;border:0">' +
      '<div style="font-size:11.5px;letter-spacing:.14em;opacity:.75">CUSTOMER SERVICE · PHASE 2</div>' +
      '<h1 style="margin:8px 0 6px;font-size:28px">客户查询服务</h1>' +
      '<p style="margin:0;opacity:.85;max-width:720px;line-height:1.8">注册客户账户，按企业或行业提交查询需求，选择所需的数据维度，上传参考附件；需求与附件只对所属客户可见。</p>' +
      '<div style="margin-top:16px" class="actions">' +
      (s ? '<a class="pbtn" href="#/customer">进入客户工作台</a><a class="pbtn ghost" href="#/customer/requests/new">创建需求</a>'
         : '<a class="pbtn" href="#/register">注册客户账户</a><a class="pbtn ghost" href="#/login">客户登录</a>') +
      "</div></div>" +
      '<div class="pgrid g3">' +
      cardEnt(T("客户入口"), "Customer Portal", T("注册 / 登录 / 工作台 / 我的需求 / 创建需求"), s ? "#/customer" : "#/login", T("已开放")) +
      cardEnt(T("内部管理入口"), "Admin Portal", T("客户与需求管理；将在后续阶段开放"), "#/admin", T("后续阶段")) +
      cardEnt(T("数据处理入口"), "Data Operations", T("任务、原始资料与交付；将在后续阶段开放"), "#/data", T("后续阶段")) +
      "</div>" +
      '<div class="pcard"><h3>本阶段已实现</h3><div class="cap">真实数据库账户、邮箱验证、需求提交、附件上传与客户隔离</div>' +
      '<div><span class="chip">Argon2id 密码哈希</span><span class="chip">HttpOnly 会话</span><span class="chip">CSRF 防护</span>' +
      '<span class="chip">登录失败限制</span><span class="chip">邮箱验证</span><span class="chip">私有文件存储</span></div></div>';
  }
  function cardEnt(title, en, desc, href, tag) {
    return '<div class="pcard ent"><div class="top"><span class="ico">' + esc(title.slice(0, 1)) + "</span>" +
      "<div><h3>" + esc(title) + '</h3><div class="cap" style="margin:0">' + esc(en) + "</div></div></div>" +
      "<p>" + esc(desc) + "</p>" +
      '<div class="foot"><span class="tag ' + (tag === T("已开放") ? "ok" : "mut") + '">' + esc(tag) + "</span>" +
      '<a class="pbtn" style="padding:7px 12px" href="' + href + '">进入</a></div></div>';
  }

  /* ---------------- auth ---------------- */
  function paintLogin() {
    paintChrome("landing");
    view.innerHTML = head(T("客户登录"), T("使用注册邮箱与密码登录；未验证邮箱需要先完成验证。"), T("客户登录")) +
      '<div class="pcard" style="max-width:520px"><form class="pform" id="f">' +
      '<div class="field"><label>' + esc(T("工作邮箱")) + '</label><input id="email" type="email" autocomplete="username"></div>' +
      '<div class="field"><label>' + esc(T("密码")) + '</label><input id="password" type="password" autocomplete="current-password"></div>' +
      '<button class="pbtn" style="width:100%">' + esc(T("登录")) + '</button><div id="msg"></div>' +
      '<p class="hint">' + esc(T("还没有账户？")) + '<a href="#/register">' + esc(T("注册客户账户")) + '</a> · <a href="#/">' + esc(T("返回入口总览")) + '</a></p>' +
      "</form></div>";
    var msg = view.querySelector("#msg");
    view.querySelector("#f").addEventListener("submit", function (ev) {
      ev.preventDefault();
      msg.innerHTML = "";
      api("/login", {
        method: "POST",
        body: {
          email: view.querySelector("#email").value.trim(),
          password: view.querySelector("#password").value
        }
      }).then(function (res) {
        STATE.customer = res.customer;
        STATE.csrf = res.csrf;
        sessionStorage.setItem("cs.csrf", res.csrf);
        location.hash = "#/customer";
      }).catch(function (e) {
        if (e.status === 403 && /验证/.test(e.message)) {
          msg.innerHTML = '<div class="notice warn">' + esc(T("邮箱尚未验证。请查收验证邮件，或")) + ' <a href="#" id="resend">' + esc(T("重新发送验证邮件")) + '</a>。</div>';
          var rs = msg.querySelector("#resend");
          if (rs) rs.addEventListener("click", function (ev2) {
            ev2.preventDefault();
            api("/resend-verification", { method: "POST", body: { email: view.querySelector("#email").value.trim() } })
              .then(function (r) {
                msg.innerHTML = '<div class="notice ' + (r.verification === "sent" ? "ok" : "warn") + '">' +
                  esc(r.message || T("已处理")) + "</div>";
              }).catch(function (e2) { fail(msg, e2); });
          });
        } else if (e.status === 423) {
          fail(msg, e);
        } else if (e.status === 401) {
          msg.innerHTML = '<div class="notice err">' + esc(T("邮箱或密码不正确。")) + '</div>';
        } else {
          fail(msg, e);
        }
      });
    });
  }

  function paintRegister() {
    paintChrome("landing");
    view.innerHTML = head(T("注册客户账户"), T("账户写入独立客户数据库；提交后需完成邮箱验证。"), T("客户注册")) +
      '<div class="pcard" style="max-width:640px"><form class="pform" id="f" style="max-width:none">' +
      '<div class="form2">' +
      '<div class="field"><label>' + esc(T("联系人姓名 *")) + '</label><input id="contact_name" autocomplete="name"></div>' +
      '<div class="field"><label>' + esc(T("工作邮箱 *")) + '</label><input id="email" type="email" autocomplete="email"></div>' +
      '<div class="field"><label>' + esc(T("公司名称 *")) + '</label><input id="company_name" autocomplete="organization"></div>' +
      '<div class="field"><label>' + esc(T("联系电话（可选）")) + '</label><input id="phone" autocomplete="tel"></div>' +
      '<div class="field"><label>' + esc(T("国家或地区 *")) + '</label><input id="country" placeholder="' + esc(T("例如：中国 / 越南 / 马来西亚")) + '"></div>' +
      "</div>" +
      '<div class="form2">' +
      '<div class="field"><label>' + esc(T("密码 *")) + '</label><input id="password" type="password" autocomplete="new-password">' +
      '<p class="hint">' + esc(T("至少 10 位，包含大写、小写、数字、符号中的至少三类。")) + '</p></div>' +
      '<div class="field"><label>' + esc(T("确认密码 *")) + '</label><input id="password_confirm" type="password" autocomplete="new-password"></div>' +
      "</div>" +
      '<button class="pbtn" style="width:100%">' + esc(T("注册")) + '</button><div id="msg"></div>' +
      '<p class="hint">' + esc(T("已有账户？")) + '<a href="#/login">' + esc(T("直接登录")) + '</a> · <a href="#/">' + esc(T("返回入口总览")) + '</a></p>' +
      "</form></div>";
    var msg = view.querySelector("#msg");
    view.querySelector("#f").addEventListener("submit", function (ev) {
      ev.preventDefault();
      msg.innerHTML = "";
      api("/register", {
        method: "POST",
        body: {
          contact_name: view.querySelector("#contact_name").value.trim(),
          email: view.querySelector("#email").value.trim(),
          company_name: view.querySelector("#company_name").value.trim(),
          phone: view.querySelector("#phone").value.trim(),
          country: view.querySelector("#country").value.trim(),
          password: view.querySelector("#password").value,
          password_confirm: view.querySelector("#password_confirm").value
        }
      }).then(function (res) {
        var v = res.verification;
        var html = "";
        if (v === "sent") html = '<div class="notice ok">验证邮件已发送至 ' + esc(res.customer.email) + "，请查收并完成验证。</div>";
        else if (v === "dev_auto_verified") html = '<div class="notice ok">开发模式已自动完成邮箱验证，可直接登录。</div>';
        else {
          html = '<div class="notice warn"><b>验证邮件未发送。</b> ' + esc(res.message || "") +
            (res.smtp && res.smtp.detail ? "<br>原因：" + esc(res.smtp.detail) : "") +
            (res.dev_verification_link ? '<br>开发模式验证链接：<a href="' + esc(res.dev_verification_link) + '">立即验证</a>' : "") +
            "</div>";
        }
        msg.innerHTML = html + '<p class="hint"><a href="#/login">前往登录</a></p>';
        view.querySelector("#f").querySelectorAll("input,button").forEach(function (el) { el.disabled = true; });
      }).catch(function (e) { fail(msg, e); });
    });
  }

  function paintVerify() {
    paintChrome("landing");
    var q = (location.hash.split("?")[1] || "");
    var token = "";
    q.split("&").forEach(function (kv) {
      var p = kv.split("=");
      if (p[0] === "token") token = decodeURIComponent(p[1] || "");
    });
    view.innerHTML = head(T("邮箱验证"), T("验证链接只能使用一次；过期后可重新发送。"), T("邮箱验证")) +
      '<div class="pcard" style="max-width:560px"><div id="msg">' +
      (token ? T("正在验证…") : '<div class="notice warn">链接中缺少验证令牌，请从验证邮件重新打开。</div>') +
      '</div><p class="hint"><a href="#/login">返回登录</a> · <a href="#/">入口总览</a></p></div>';
    var msg = view.querySelector("#msg");
    if (!token) return;
    api("/verify-email", { method: "POST", body: { token: token } }).then(function (r) {
      msg.innerHTML = '<div class="notice ok">' + esc(r.message || T("邮箱验证成功，请登录。")) + "</div>" +
        '<div style="margin-top:10px"><a class="pbtn" href="#/login">前往登录</a></div>';
    }).catch(function (e) { fail(msg, e); });
  }

  /* ---------------- customer ---------------- */
  function paintDashboard() {
    paintChrome("customer");
    view.innerHTML = head(T("客户工作台"), T("查看需求进度、补充资料与账户信息。"), T("客户工作台")) +
      '<div class="pgrid g4" id="kpis"><div class="pcard"><div class="pskel"></div></div></div>' +
      '<div class="pgrid g2"><div class="pcard"><h3>最近需求</h3><div class="cap">按更新时间排序</div><div id="recent"><div class="pskel"></div><div class="pskel short"></div></div>' +
      '<div style="margin-top:12px"><a class="pbtn" href="#/customer/requests/new">创建需求</a> <a class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" href="#/customer/requests">查看全部</a></div></div>' +
      '<div class="pcard"><h3>账户</h3><div class="cap">当前登录客户</div><dl class="kv" id="acct"></dl>' +
      '<div style="margin-top:10px"><a class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" href="#/account">账户资料</a></div></div></div>';
    api("/dashboard").then(function (d) {
      var kp = [[T("需求总数"), d.total], [T("已提交"), d.by_status.submitted], [T("处理中"), d.by_status.processing], [T("已完成"), d.by_status.completed]];
      view.querySelector("#kpis").innerHTML = kp.map(function (x) {
        return '<a class="pcard kpi" style="text-decoration:none;color:inherit" href="#/customer/requests"><div class="lab">' + esc(x[0]) +
          '</div><div class="val">' + esc(x[1]) + "</div><div class=\"note\">需求</div></a>";
      }).join("");
      var c = STATE.customer;
      view.querySelector("#acct").innerHTML =
        "<dt>联系人</dt><dd>" + esc(c.contact_name) + "</dd><dt>公司</dt><dd>" + esc(c.company_name) + "</dd>" +
        "<dt>邮箱</dt><dd>" + esc(c.email) + "</dd><dt>国家/地区</dt><dd>" + esc(c.country) + "</dd>" +
        "<dt>注册时间</dt><dd>" + esc(fmt(c.created_at)) + "</dd>";
      return api("/requests?page=1&page_size=5");
    }).then(function (list) {
      var host = view.querySelector("#recent");
      if (!list.items.length) {
        host.innerHTML = '<div class="empty"><b>还没有需求</b>点击“创建需求”开始第一条查询。</div>';
        return;
      }
      host.innerHTML = table([
        [T("编号"), function (r) { return '<a href="#/customer/requests/' + esc(r.request_no) + '">' + esc(r.request_no) + "</a>"; }],
        [T("标题"), function (r) { return esc(r.title); }],
        [T("状态"), function (r) { return pill(r.status); }],
        [T("更新"), function (r) { return esc(fmt(r.updated_at)); }]
      ], list.items);
    }).catch(function (e) { fail(view.querySelector("#recent"), e); });
  }

  function table(cols, rows) {
    return '<table class="ptable"><thead><tr>' + cols.map(function (c) { return "<th>" + esc(c[0]) + "</th>"; }).join("") +
      "</tr></thead><tbody>" + rows.map(function (r) {
        return "<tr>" + cols.map(function (c) {
          var v = typeof c[1] === "function" ? c[1](r) : c[1];
          return "<td>" + v + "</td>";
        }).join("") + "</tr>";
      }).join("") + "</tbody></table>";
  }

  var PAGE = 1;
  function paintRequests() {
    paintChrome("customer");
    var q = location.hash.split("?")[1] || "";
    q.split("&").forEach(function (kv) {
      var p = kv.split("=");
      if (p[0] === "page") PAGE = Math.max(1, parseInt(p[1], 10) || 1);
    });
    view.innerHTML = head(T("我的需求"), T("只显示当前账户提交的需求；点击编号查看详情。"), T("我的需求")) +
      '<div class="pcard"><div class="rowline"><div class="cap" style="margin:0" id="cnt">共 0 条</div>' +
      '<a class="pbtn" style="padding:7px 12px" href="#/customer/requests/new">创建需求</a></div><div id="list"><div class="pskel"></div></div><div id="pager"></div></div>';
    api("/requests?page=" + PAGE + "&page_size=20").then(function (list) {
      view.querySelector("#cnt").textContent = T("共") + " " + list.total + " " + T("条");
      var host = view.querySelector("#list");
      if (!list.items.length) {
        host.innerHTML = '<div class="empty"><b>还没有需求</b>点击右上角“创建需求”提交第一条查询。</div>';
        return;
      }
      host.innerHTML = table([
        [T("编号"), function (r) { return '<a href="#/customer/requests/' + esc(r.request_no) + '">' + esc(r.request_no) + "</a>"; }],
        [T("标题"), function (r) { return esc(r.title); }],
        [T("类型"), function (r) { return esc(r.type === "enterprise" ? T("指定企业") : T("行业与市场")); }],
        [T("状态"), function (r) { return pill(r.status); }],
        [T("文件"), function (r) { return r.file_count || 0; }],
        [T("提交"), function (r) { return esc(fmt(r.created_at)); }],
        [T("更新"), function (r) { return esc(fmt(r.updated_at)); }]
      ], list.items);
      var pages = Math.max(1, Math.ceil(list.total / list.page_size));
      view.querySelector("#pager").innerHTML = '<div class="pager"><span>第 ' + list.page + " / " + pages + " 页</span>" +
        '<span class="sp" style="flex:1"></span>' +
        (list.page > 1 ? '<a class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" href="#/customer/requests?page=' + (list.page - 1) + '">上一页</a>' : "") +
        (list.page < pages ? '<a class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" href="#/customer/requests?page=' + (list.page + 1) + '">下一页</a>' : "") +
        "</div>";
    }).catch(function (e) { fail(view.querySelector("#list"), e); });
  }

  /* ---------------- request detail ---------------- */
  function paintRequestDetail(no) {
    paintChrome("customer");
    view.innerHTML = head(T("需求详情"), T("需求提交后原始内容不可覆盖，可通过补充说明与附件追加信息。"), T("需求详情")) +
      '<div class="pcard" id="main"><div class="pskel"></div><div class="pskel short"></div></div>';
    var host = view.querySelector("#main");
    api("/requests/" + encodeURIComponent(no)).then(function (d) {
      var r = d.request || d;
      host.innerHTML = '<div class="rowline"><div><h3 style="margin:0">' + esc(r.title) + "</h3>" +
        '<div class="cap" style="margin:4px 0 0">' + esc(r.request_no) + " · " + pill(r.status) + "</div></div>" +
        '<a class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" href="#/customer/requests">返回列表</a></div>' +
        '<dl class="kv" style="margin-top:14px">' +
        "<dt>需求类型</dt><dd>" + esc(r.type === "enterprise" ? T("指定企业查询") : T("行业与市场查询")) + "</dd>" +
        "<dt>需求用途</dt><dd>" + esc(r.purpose || "—") + "</dd>" +
        "<dt>期望交付日期</dt><dd>" + esc(r.due_date || "—") + "</dd>" +
        "<dt>提交时间</dt><dd>" + esc(fmt(r.created_at)) + "</dd>" +
        "<dt>更新时间</dt><dd>" + esc(fmt(r.updated_at)) + "</dd>" +
        "<dt>补充说明</dt><dd>" + esc(r.notes || "—") + "</dd></dl>" +
        "<h3 style=\"margin-top:18px\">查询范围</h3>" + scopeHtml(r, d.companies) +
        "<h3 style=\"margin-top:18px\">数据维度</h3>" + dimHtml(d.dimensions) +
        "<h3 style=\"margin-top:18px\">附件</h3>" +
        '<div id="upload-state"></div><div id="files"></div>' +
        '<div class="actions" style="margin-top:10px"><input type="file" id="fup" multiple style="font-size:12px">' +
        '<button class="pbtn" id="upbtn" style="padding:7px 12px">上传附件</button></div><div id="fmsg"></div>' +
        "<h3 style=\"margin-top:20px\">补充说明</h3>" +
        '<textarea id="note" rows="3" style="width:100%;border:1px solid var(--line);border-radius:9px;padding:10px" placeholder="' + esc(T("补充信息或说明（提交后不可修改原始需求）")) + '"></textarea>' +
        '<div class="wfoot"><span class="sp"></span><button class="pbtn" id="notebtn" style="padding:7px 12px">提交补充</button></div><div id="nmsg"></div>' +
        "<h3 style=\"margin-top:20px\">进度记录</h3><ul class=\"timeline\">" +
        d.events.map(function (e) {
          return "<li><div class=\"n\">" + esc(eventText(e)) + '</div><div class="t">' + esc(fmt(e.created_at)) + "</div></li>";
        }).join("") + "</ul>";
      renderFiles(d.files);
      renderUploadState(no, d.files);
      var upbtn = host.querySelector("#upbtn");
      upbtn.addEventListener("click", function () {
        var input = host.querySelector("#fup");
        if (!input.files.length || upbtn.disabled) return;
        host.querySelector("#fmsg").innerHTML = "";
        uploadFiles(no, input.files, upbtn).then(function () { input.value = ""; });
      });
      host.querySelector("#notebtn").addEventListener("click", function () {
        var note = host.querySelector("#note").value.trim();
        if (!note) return;
        api("/requests/" + encodeURIComponent(no) + "/notes", { method: "POST", body: { note: note } }).then(function () {
          host.querySelector("#nmsg").innerHTML = '<div class="notice ok">补充说明已保存。</div>';
          host.querySelector("#note").value = "";
        }).catch(function (e) { fail(host.querySelector("#nmsg"), e); });
      });
    }).catch(function (e) {
      host.innerHTML = "";
      fail(host, e);
      host.insertAdjacentHTML("beforeend", '<p class="hint"><a href="#/customer/requests">返回我的需求</a></p>');
    });
  }

  function eventText(e) {
    var kind = e.kind || e.event;
    var map = {
      submitted: T("需求已提交"), note_added: T("客户补充说明"), file_uploaded: T("客户上传附件")
    };
    return map[kind] || kind;
  }
  function scopeHtml(r, companies) {
    if (r.type === "enterprise") {
      if (!companies.length) return '<div class="muted">未记录企业清单</div>';
      return '<ul class="filelist">' + companies.map(function (c) {
        return '<li><span class="nm">' + esc(c.name) + '</span><span class="muted">' + esc(c.reg_no || T("未填注册号")) + "</span></li>";
      }).join("") + "</ul>";
    }
    var s = r.scope || {};
    return '<dl class="kv"><dt>国家/地区</dt><dd>' + esc(s.country || "—") + "</dd>" +
      "<dt>行业</dt><dd>" + esc(s.industry || "—") + "</dd>" +
      "<dt>细分行业</dt><dd>" + esc(s.sub_industry || "—") + "</dd>" +
      "<dt>其他筛选</dt><dd>" + esc(s.filters || "—") + "</dd></dl>";
  }
  function dimHtml(dims) {
    if (!dims) return '<div class="muted">未选择数据维度</div>';
    var list = dims;
    if (!Array.isArray(dims)) {
      list = Object.keys(dims).map(function (k) {
        var mod = (STATE.catalog && STATE.catalog.modules || []).find(function (x) { return x.key === k; });
        var v = dims[k];
        var fields = v === "*" ? [T("整个模块")] : (Array.isArray(v) ? (v.indexOf("*") >= 0 ? [T("整个模块")] : v.map(function (f) {
          var fd = mod && mod.fields.find(function (x) { return x.key === f; });
          return fd ? PICK(fd.label) : f;
        })) : [String(v)]);
        return { label: mod ? mod.label : { zh: k }, fields: fields };
      });
    }
    if (!list.length) return '<div class="muted">未选择数据维度</div>';
    return list.map(function (m) {
      var label = m.label ? PICK(m.label) : m.module;
      var fields = (m.fields || []).map(function (f) { return typeof f === "string" ? f : (f.zh || f.en || ""); });
      return '<div style="margin-bottom:8px"><b>' + esc(label) + "</b><div>" +
        fields.map(function (f) { return '<span class="chip">' + esc(f) + "</span>"; }).join("") + "</div></div>";
    }).join("");
  }
  function renderFiles(files) {
    var host = document.getElementById("files");
    if (!files || !files.length) { host.innerHTML = '<div class="muted">暂无附件</div>'; return; }
    host.innerHTML = '<ul class="filelist">' + files.map(function (f) {
      return '<li><span class="nm">' + esc(f.original_name) + '</span><span class="muted">' + esc(bytes(f.size_bytes)) + "</span>" +
        '<a class="pbtn ghost" style="color:var(--ink);border-color:var(--line);padding:4px 10px" href="/v1/portal/files/' + f.id + '">下载</a></li>';
    }).join("") + "</ul>";
  }

  /* ---------------- wizard ---------------- */
  function newWizard() {
    return { step: 1, type: "enterprise", companies: [], scope: { country: "", industry: "", sub_industry: "", filters: "" }, dims: {}, meta: { title: "", purpose: "", due_date: "", notes: "" }, files: [] };
  }
  function paintWizard() {
    paintChrome("customer");
    if (!W) W = newWizard();
    view.innerHTML = head(T("创建需求"), T("五步完成：选择类型 → 查询对象 → 数据维度 → 补充要求 → 检查提交。"), T("创建需求")) +
      '<div class="steps" id="steps"></div><div id="stage"></div>';
    renderWizard();
  }
  function renderWizard() {
    var stepsEl = view.querySelector("#steps");
    var names = [T("查询类型"), T("查询对象"), T("数据维度"), T("补充要求"), T("检查提交")];
    stepsEl.innerHTML = names.map(function (n, i) {
      var s = i + 1;
      return '<div class="step ' + (W.step === s ? "on" : "") + (W.step > s ? " done" : "") + '"><b>' + s + "</b>" + esc(n) + "</div>";
    }).join("");
    var stage = view.querySelector("#stage");
    if (W.step === 1) stage.innerHTML = stepType();
    if (W.step === 2) stage.innerHTML = stepScope();
    if (W.step === 3) stage.innerHTML = stepDims();
    if (W.step === 4) stage.innerHTML = stepMeta();
    if (W.step === 5) stage.innerHTML = stepReview();
    bindWizard(stage);
  }
  function stepType() {
    return '<div class="wcard"><h3>第一步：选择查询类型</h3><div class="cap">两种类型共用数据维度选择。</div>' +
      '<div class="choice">' +
      '<label class="' + (W.type === "enterprise" ? "on" : "") + '" data-type="enterprise"><b>指定企业查询</b><span>按企业名称查询；可一次提交多家企业，支持粘贴名单。</span></label>' +
      '<label class="' + (W.type === "industry" ? "on" : "") + '" data-type="industry"><b>行业与市场查询</b><span>按国家/地区、行业与筛选条件查询一类市场。</span></label>' +
      "</div><div class=\"wfoot\"><span class=\"sp\"></span><button class=\"pbtn\" id=\"next\">下一步</button></div></div>";
  }
  function stepScope() {
    if (W.type === "enterprise") {
      var lines = W.companies.map(function (c) { return c.name + (c.reg_no ? " | " + c.reg_no : ""); }).join("\n");
      return '<div class="wcard"><h3>第二步：填写查询对象</h3><div class="cap">每行一家企业，格式：企业名称 或 企业名称 | 注册编号；也可上传名单文件（txt/csv 自动解析，其他格式仅作为附件）。</div>' +
        '<div class="field"><label>企业名单（最多 200 家）</label><textarea id="companies" rows="8" placeholder="' + esc(T("示例：企业名单格式")) + '">' + esc(lines) + "</textarea></div>" +
        '<div class="field"><label>企业名单文件（可选）</label><input type="file" id="listfile" accept=".txt,.csv,.xlsx,.xls,.doc,.docx,.pdf"></div>' +
        '<div id="lmsg"></div>' +
        '<div class="wfoot"><button class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" id="prev">上一步</button><span class="sp"></span><button class="pbtn" id="next">下一步</button></div></div>';
    }
    return '<div class="wcard"><h3>第二步：填写行业与市场范围</h3><div class="cap">选择国家/地区并填写行业；可补充细分行业与其他筛选条件。</div>' +
      '<div class="form2">' +
      '<div class="field"><label>' + esc(T("国家或地区 *")) + '</label><select id="country"><option value="">请选择</option></select></div>' +
      '<div class="field"><label>行业 *</label><input id="industry" list="indlist" placeholder="' + esc(T("例如：咖啡 / 电子 / 塑料")) + '"><datalist id="indlist"></datalist></div>' +
      '<div class="field"><label>细分行业（可选）</label><input id="sub_industry" placeholder="' + esc(T("例如：速溶咖啡")) + '"></div>' +
      '<div class="field"><label>其他筛选条件（可选）</label><input id="filters" placeholder="' + esc(T("例如：HS 0901、年进口额 > 100 万美元")) + '"></div>' +
      "</div>" +
      '<div class="wfoot"><button class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" id="prev">上一步</button><span class="sp"></span><button class="pbtn" id="next">下一步</button></div></div>';
  }
  function stepDims() {
    var cat = STATE.catalog;
    if (!cat) return '<div class="wcard"><div class="pskel"></div></div>';
    return '<div class="wcard"><h3>第三步：选择数据维度</h3><div class="cap">' + esc(cat.note) +
      '</div><div class="notice">不同企业的数据覆盖不同；勾选仅表示希望查询，提交需求不代表一定存在可交付数据。</div>' +
      '<div id="mods">' + cat.modules.map(function (m) {
        var sel = W.dims[m.key] || [];
        var all = sel.indexOf("*") >= 0;
        return '<div class="dim-module" data-mod="' + esc(m.key) + '">' +
          '<div class="dim-head"><input type="checkbox" data-all="1" ' + (all ? "checked" : "") + '>' +
          '<div class="meta"><b>' + esc(PICK(m.label)) + "</b><div class=\"cap\">" + esc(m.desc) + "</div></div></div>" +
          '<div class="dim-body">' + m.fields.map(function (f) {
            var on = all || sel.indexOf(f.key) >= 0;
            return '<label class="chk"><input type="checkbox" data-field="' + esc(f.key) + '" ' + (on ? "checked" : "") + '>' +
              "<span>" + esc(f.label.zh) + "<i>" + esc(f.label.en) + "</i></span></label>";
          }).join("") + "</div></div>";
      }).join("") + "</div>" +
      '<div class="wfoot"><button class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" id="prev">上一步</button><span class="sp"></span><button class="pbtn" id="next">下一步</button></div></div>';
  }
  function stepMeta() {
    return '<div class="wcard"><h3>第四步：补充要求与附件</h3><div class="cap">标题与用途会显示在需求列表；附件上传后只对当前客户可见。</div>' +
      '<div class="form2">' +
      '<div class="field"><label>需求标题 *</label><input id="title" value="' + esc(W.meta.title) + '" placeholder="' + esc(T("例如：越南咖啡进口商初步筛选")) + '"></div>' +
      '<div class="field"><label>需求用途</label><input id="purpose" value="' + esc(W.meta.purpose) + '" placeholder="' + esc(T("例如：客户开发 / 授信评估")) + '"></div>' +
      '<div class="field"><label>期望交付日期（可选）</label><input id="due_date" type="date" value="' + esc(W.meta.due_date) + '"></div>' +
      "</div>" +
      '<div class="field"><label>补充说明</label><textarea id="notes" rows="4" placeholder="' + esc(T("希望了解的重点、排除条件、交付形式等")) + '">' + esc(W.meta.notes) + "</textarea></div>" +
      '<div class="field"><label>参考附件（可选，多个）</label><input type="file" id="files" multiple>' +
      '<div class="hint" id="flim"></div></div><ul class="filelist" id="qfiles"></ul>' +
      '<div class="wfoot"><button class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" id="prev">上一步</button><span class="sp"></span><button class="pbtn" id="next">下一步</button></div></div>';
  }
  function stepReview() {
    var cat = STATE.catalog || { modules: [] };
    var dimLines = Object.keys(W.dims).map(function (k) {
      var m = cat.modules.find(function (x) { return x.key === k; });
      var sel = W.dims[k];
      var label = m ? PICK(m.label) : k;
      var fields = sel.indexOf("*") >= 0 ? [T("整个模块")] : sel.map(function (f) {
        var fld = m && m.fields.find(function (x) { return x.key === f; });
        return fld ? PICK(fld.label) : f;
      });
      return label + "：" + fields.join("、");
    });
    var scope = W.type === "enterprise"
      ? W.companies.map(function (c) { return c.name + (c.reg_no ? "（" + c.reg_no + "）" : ""); }).join("；")
      : [W.scope.country, W.scope.industry, W.scope.sub_industry, W.scope.filters].filter(Boolean).join(" · ");
    return '<div class="wcard"><h3>第五步：检查并提交</h3><div class="cap">提交后生成唯一需求编号，原始内容不可直接覆盖。</div>' +
      '<dl class="kv"><dt>查询类型</dt><dd>' + (W.type === "enterprise" ? T("指定企业查询") : T("行业与市场查询")) + "</dd>" +
      "<dt>查询范围</dt><dd>" + esc(scope || "—") + "</dd>" +
      "<dt>数据维度</dt><dd>" + esc(dimLines.join("；") || T("未选择")) + "</dd>" +
      "<dt>需求标题</dt><dd>" + esc(W.meta.title || "—") + "</dd>" +
      "<dt>需求用途</dt><dd>" + esc(W.meta.purpose || "—") + "</dd>" +
      "<dt>期望日期</dt><dd>" + esc(W.meta.due_date || "—") + "</dd>" +
      "<dt>补充说明</dt><dd>" + esc(W.meta.notes || "—") + "</dd>" +
      "<dt>附件</dt><dd>" + (W.files.length ? W.files.map(function (f) { return esc(f.name); }).join("、") : "—") + "</dd></dl>" +
      '<div id="smsg"></div><div class="wfoot"><button class="pbtn ghost" style="color:var(--ink);border-color:var(--line)" id="prev">上一步</button><span class="sp"></span>' +
      '<button class="pbtn" id="submit">确认提交</button></div></div>';
  }

  function bindWizard(stage) {
    var prev = stage.querySelector("#prev");
    if (prev) prev.addEventListener("click", function () { harvest(); W.step = Math.max(1, W.step - 1); renderWizard(); });
    var next = stage.querySelector("#next");
    if (next) next.addEventListener("click", function () {
      var msg = stage.querySelector("#lmsg") || stage.querySelector("#smsg");
      if (!harvest(msg)) return;
      W.step = Math.min(5, W.step + 1);
      renderWizard();
    });
    stage.querySelectorAll("[data-type]").forEach(function (el) {
      el.addEventListener("click", function () { W.type = el.getAttribute("data-type"); harvest(); renderWizard(); });
    });
    if (W.step === 3) {
      stage.querySelectorAll(".dim-module").forEach(function (mod) {
        var key = mod.getAttribute("data-mod");
        var all = mod.querySelector('input[data-all="1"]');
        var fields = mod.querySelectorAll("input[data-field]");
        all.addEventListener("change", function () {
          fields.forEach(function (f) { f.checked = all.checked; });
          W.dims[key] = all.checked ? ["*"] : [];
        });
        fields.forEach(function (f) {
          f.addEventListener("change", function () {
            var picked = [];
            fields.forEach(function (x) { if (x.checked) picked.push(x.getAttribute("data-field")); });
            W.dims[key] = picked.length === fields.length ? ["*"] : picked;
            all.checked = picked.length === fields.length;
          });
        });
      });
    }
    if (W.step === 2 && W.type === "enterprise") {
      var input = stage.querySelector("#listfile");
      if (input) input.addEventListener("change", function () {
        var f = input.files[0];
        if (!f) return;
        W.files.push(f);
        var lmsg = stage.querySelector("#lmsg");
        if (/\.(txt|csv)$/i.test(f.name)) {
          f.text().then(function (txt) {
            var added = 0;
            txt.split(/\r?\n/).forEach(function (line) {
              var s = line.trim();
              if (!s) return;
              var parts = s.split(/[|,;\t]/);
              var name = (parts[0] || "").trim();
              if (!name) return;
              if (!W.companies.some(function (c) { return c.name === name; })) {
                W.companies.push({ name: name.slice(0, 200), reg_no: (parts[1] || "").trim().slice(0, 60) });
                added += 1;
              }
            });
            var ta = stage.querySelector("#companies");
            ta.value = W.companies.map(function (c) { return c.name + (c.reg_no ? " | " + c.reg_no : ""); }).join("\n");
            lmsg.innerHTML = '<div class="notice ok">已从名单解析 ' + added + " 家企业。</div>";
          });
        } else {
          lmsg.innerHTML = '<div class="notice">已添加附件：' + esc(f.name) + "（不自动解析，提交时一并上传）。</div>";
        }
      });
    }
    if (W.step === 2 && W.type === "industry") {
      var sel = stage.querySelector("#country");
      var ind = stage.querySelector("#industry");
      var dl = stage.querySelector("#indlist");
      if (!sel.options.length) {
        (STATE.countries || []).forEach(function (c) {
          var o = document.createElement("option");
          o.value = c.code;
          var lb = typeof c.label === "string" ? c.label : (c.label && PICK(c.label)) || c.code;
          o.textContent = lb + "（" + c.code + "）";
          sel.appendChild(o);
        });
        sel.value = W.scope.country || "";
      }
      (STATE.industries || []).forEach(function (x) {
        var o = document.createElement("option");
        o.value = x.label;
        dl.appendChild(o);
      });
      ind.value = W.scope.industry || "";
      stage.querySelector("#sub_industry").value = W.scope.sub_industry || "";
      stage.querySelector("#filters").value = W.scope.filters || "";
    }
    if (W.step === 4) {
      var fl = stage.querySelector("#files");
      if (fl) {
        var lim = stage.querySelector("#flim");
        if (lim && STATE.config) lim.textContent = T("允许：") + (STATE.config.allowed_extensions || []).join(" / ") + "；单文件最大 " + STATE.config.max_upload_mb + " MB。";
        fl.addEventListener("change", function () {
          for (var i = 0; i < fl.files.length; i += 1) W.files.push(fl.files[i]);
          renderWizard();
        });
        var q = stage.querySelector("#qfiles");
        if (q) q.innerHTML = W.files.map(function (f, i) {
          return '<li><span class="nm">' + esc(f.name) + '</span><span class="muted">' + esc(bytes(f.size)) + '</span>' +
            '<a href="#" class="muted" data-rm="' + i + '">移除</a></li>';
        }).join("");
        stage.querySelectorAll("[data-rm]").forEach(function (a) {
          a.addEventListener("click", function (ev) {
            ev.preventDefault();
            W.files.splice(parseInt(a.getAttribute("data-rm"), 10), 1);
            renderWizard();
          });
        });
      }
    }
    if (W.step === 5) {
      var btn = stage.querySelector("#submit");
      btn.addEventListener("click", function () {
        if (!W.meta.title.trim()) { stage.querySelector("#smsg").innerHTML = '<div class="notice err">请填写需求标题。</div>'; return; }
        submitWizard(btn, stage.querySelector("#smsg"));
      });
    }
  }

  function harvest(msgEl) {
    var stage = view.querySelector("#stage");
    if (!stage) return true;
    if (W.step === 1) {
      // type already set by click handler
    } else if (W.step === 2) {
      if (W.type === "enterprise") {
        var ta = stage.querySelector("#companies");
        if (ta) {
          var list = [];
          ta.value.split(/\r?\n/).forEach(function (line) {
            var s = line.trim();
            if (!s) return;
            var parts = s.split("|");
            var name = (parts[0] || "").trim();
            if (!name) return;
            if (!list.some(function (c) { return c.name === name; })) {
              list.push({ name: name.slice(0, 200), reg_no: (parts[1] || "").trim().slice(0, 60) });
            }
          });
          W.companies = list;
          if (!list.length) { if (msgEl) msgEl.innerHTML = '<div class="notice err">请至少填写一家企业。</div>'; return false; }
          if (list.length > 200) { if (msgEl) msgEl.innerHTML = '<div class="notice err">单次最多 200 家企业。</div>'; return false; }
        }
      } else {
        var s = stage.querySelector("#country").value;
        var ind = stage.querySelector("#industry").value.trim();
        if (!s || !ind) { if (msgEl) msgEl.innerHTML = '<div class="notice err">请选择国家/地区并填写行业。</div>'; return false; }
        W.scope = {
          country: s,
          industry: ind.slice(0, 120),
          sub_industry: stage.querySelector("#sub_industry").value.trim().slice(0, 120),
          filters: stage.querySelector("#filters").value.trim().slice(0, 300)
        };
      }
    } else if (W.step === 3) {
      var picked = Object.keys(W.dims).filter(function (k) { return (W.dims[k] || []).length; });
      if (!picked.length) { if (msgEl) msgEl.innerHTML = '<div class="notice err">请至少选择一个数据模块或字段。</div>'; return false; }
      W.dims = Object.fromEntries(picked.map(function (k) { return [k, W.dims[k]]; }));
    } else if (W.step === 4) {
      var title = stage.querySelector("#title").value.trim();
      if (!title) { if (msgEl) msgEl.innerHTML = '<div class="notice err">请填写需求标题。</div>'; return false; }
      W.meta = {
        title: title.slice(0, 120),
        purpose: stage.querySelector("#purpose").value.trim().slice(0, 200),
        due_date: stage.querySelector("#due_date").value,
        notes: stage.querySelector("#notes").value.trim().slice(0, 2000)
      };
    }
    return true;
  }

  var US = window.GEIUploadState;

  function safeStore() {
    try { return window.localStorage; } catch (e) { return null; }
  }

  function readPending(no) { return US.loadPending(safeStore(), no); }

  function sha256Hex(buf) {
    return window.crypto.subtle.digest("SHA-256", buf).then(function (d) {
      return Array.prototype.map.call(new Uint8Array(d), function (b) {
        return ("00" + b.toString(16)).slice(-2);
      }).join("");
    });
  }

  /* Content identity: SHA-256 of the bytes. Name and size are display only. */
  function fileMeta(f) {
    if (!(window.crypto && window.crypto.subtle)) return Promise.reject(new Error("no_crypto"));
    return f.arrayBuffer().then(sha256Hex).then(function (hex) {
      return { name: String(f.name || ""), size: Number(f.size || 0), sha256: hex };
    });
  }

  function submitWizard(btn, msgEl) {
    btn.disabled = true;
    if (W && W.createdNo) {
      location.hash = "#/customer/requests/" + W.createdNo;
      return;
    }
    var payload = {
      type: W.type,
      title: W.meta.title,
      purpose: W.meta.purpose,
      notes: W.meta.notes,
      due_date: W.meta.due_date || "",
      scope: W.type === "enterprise" ? { companies: W.companies } : W.scope,
      dimensions: W.dims
    };
    var files = W.files.slice();
    api("/requests", { method: "POST", body: payload }).then(function (res) {
      var no = res.request_no;
      W.createdNo = no;
      STATE.lastCreated = no;
      if (msgEl) {
        msgEl.innerHTML = '<div class="notice ok">' + esc(T("需求已创建，编号")) + ' <b>' + esc(no) +
          '</b>。 ' + esc(T("附件正在上传，失败不会影响需求本身。")) + '</div>';
      }
      return uploadFiles(no, files, btn).then(function () {
        W = null;
        location.hash = "#/customer/requests/" + no;
      });
    }).catch(function (e) {
      btn.disabled = false;
      if (W) W.createdNo = "";
      fail(msgEl, e);
    });
  }

  /* Single upload path for the wizard, the detail-page button and retries. */
  function uploadFiles(no, files, btn) {
    var arr = Array.prototype.slice.call(files || []);
    if (!arr.length) return Promise.resolve(false);
    if (btn) btn.disabled = true;
    return Promise.all(arr.map(fileMeta)).then(function (metas) {
      var items = arr.map(function (f, i) { return { file: f, meta: metas[i] }; });
      return US.runUploads({
        requestNo: no,
        items: items,
        store: safeStore(),
        inflight: STATE.inflight,
        post: function (meta, file) {
          var fm = new FormData();
          fm.append("file", file);
          return api("/requests/" + encodeURIComponent(no) + "/files", { method: "POST", form: fm });
        },
      });
    }).then(function (r) {
      var status = r && r.status;
      return api("/requests/" + encodeURIComponent(no)).then(function (d) {
        renderFiles(d.files);
        renderUploadState(no, d.files, status);
        if (r && r.aborted) {
          var host = document.getElementById("fmsg");
          if (host) {
            host.innerHTML = '<div class="notice err">' +
              esc(T("浏览器无法可靠保存附件状态，本次上传尚未开始，请处理浏览器存储问题后重试。")) +
              "</div>";
          }
          return false;
        }
        return true;
      });
    }).catch(function (e) {
      var host = document.getElementById("fmsg");
      if (host) fail(host, e);
      return false;
    }).then(function (ok) {
      if (btn) btn.disabled = false;
      return ok;
    });
  }

  function renderUploadState(no, files, storageStatus) {
    var host = document.getElementById("upload-state");
    if (!host) return;
    var read = readPending(no);
    var status = storageStatus || read.status;
    var pending = read.list;

    if (status !== "ok") {
      host.innerHTML = '<div class="notice warn"><b>' +
        esc(T("浏览器无法保存或读取附件状态，当前无法确认附件是否全部上传。")) +
        "</b><br>" +
        esc(T("请以服务端文件列表为准核对；需要补传时请重新选择文件。")) +
        '<div style="margin-top:8px"><input type="file" id="retry-files" multiple> ' +
        '<button class="pbtn" id="retry-btn">' + esc(T("重新上传")) + "</button></div></div>";
      wireRetry(no, host);
      return;
    }

    var sum = US.summarize(pending, files || [], status);
    if (!sum.remainingCount) {
      host.innerHTML = sum.complete
        ? '<div class="notice ok">' + esc(T("全部附件已上传。")) + " (" + sum.serverCount + ")</div>"
        : "";
      return;
    }
    var known = sum.remaining.filter(function (x) { return !!x.sha256; });
    var unknown = sum.remaining.filter(function (x) { return !x.sha256; });
    host.innerHTML = '<div class="notice warn"><b>' + esc(T("以下附件尚未确认上传成功：")) + "</b><ul>" +
      known.map(function (x) {
        return "<li>" + esc(x.name) + " (" + esc(String(x.size)) + " bytes)</li>";
      }).join("") +
      unknown.map(function (x) {
        return "<li>" + esc(x.name) + " — " + esc(T("无法确认（缺少内容指纹）")) + "</li>";
      }).join("") +
      "</ul>" +
      esc(T("这些文件仍需补传。刷新后原始文件无法恢复，请重新选择它们；已成功的附件不会重复。")) +
      '<div style="margin-top:8px"><input type="file" id="retry-files" multiple> ' +
      '<button class="pbtn" id="retry-btn">' + esc(T("重新上传")) + "</button></div></div>";
    wireRetry(no, host);
  }

  function wireRetry(no, host) {
    var btn = host.querySelector("#retry-btn");
    var input = host.querySelector("#retry-files");
    if (!btn || !input) return;
    btn.addEventListener("click", function () {
      if (!input.files.length || btn.disabled) return;
      uploadFiles(no, input.files, btn).then(function () { input.value = ""; });
    });
  }

  /* ---------------- account ---------------- */
  function paintAccount() {
    paintChrome("customer");
    view.innerHTML = head(T("账户资料"), T("可修改联系人、公司、电话与国家/地区；邮箱不可在此修改。"), T("账户资料")) +
      '<div class="pcard" style="max-width:640px"><form class="pform" id="f" style="max-width:none">' +
      '<div class="form2">' +
      '<div class="field"><label>' + esc(T("工作邮箱")) + '</label><input id="email" disabled></div>' +
      '<div class="field"><label>' + esc(T("账户状态")) + '</label><input id="status" disabled></div>' +
      '<div class="field"><label>' + esc(T("联系人姓名 *")) + '</label><input id="contact_name"></div>' +
      '<div class="field"><label>' + esc(T("公司名称 *")) + '</label><input id="company_name"></div>' +
      '<div class="field"><label>' + esc(T("联系电话")) + '</label><input id="phone"></div>' +
      '<div class="field"><label>' + esc(T("国家或地区 *")) + '</label><input id="country"></div>' +
      "</div><button class=\"pbtn\">" + esc(T("保存资料")) + "</button><div id=\"msg\"></div></form></div>";
    var f = view.querySelector("#f");
    var msg = view.querySelector("#msg");
    api("/me").then(function (d) {
      var c = d.customer;
      STATE.customer = c;
      f.querySelector("#email").value = c.email;
      f.querySelector("#status").value = c.status + (c.email_verified ? " · " + T("已验证") : " · " + T("未验证"));
      ["contact_name", "company_name", "phone", "country"].forEach(function (k) { f.querySelector("#" + k).value = c[k] || ""; });
    }).catch(function (e) { fail(msg, e); });
    f.addEventListener("submit", function (ev) {
      ev.preventDefault();
      msg.innerHTML = "";
      api("/me", {
        method: "PATCH",
        body: {
          contact_name: f.querySelector("#contact_name").value.trim(),
          company_name: f.querySelector("#company_name").value.trim(),
          phone: f.querySelector("#phone").value.trim(),
          country: f.querySelector("#country").value.trim()
        }
      }).then(function (d) {
        STATE.customer = d.customer;
        msg.innerHTML = '<div class="notice ok">' + esc(T("资料已保存。")) + '</div>';
      }).catch(function (e) { fail(msg, e); });
    });
  }

  function paintPlaceholder(kind) {
    paintChrome("landing");
    var names = { admin: T("内部管理入口"), data: T("数据处理入口"), sys: T("系统管理") };
    view.innerHTML = head(names[kind], T("该入口属于后续阶段，本阶段只实现客户侧真实账户与需求。"), names[kind]) +
      '<div class="pcard" style="max-width:680px"><div class="notice warn">' + esc(T("第二阶段范围：客户账户、邮箱验证、需求提交、附件与客户隔离。")) + '' +
      T("内部员工、数据人员与系统管理将在后续阶段开放。</div>") +
      '<p class="hint"><a href="#/">' + esc(T("返回入口总览")) + '</a></p></div>';
  }

  /* ---------------- boot ---------------- */
  logoutBtn.addEventListener("click", function () {
    api("/logout", { method: "POST" }).catch(function () {}).then(function () {
      STATE.customer = null;
      STATE.csrf = null;
      sessionStorage.removeItem("cs.csrf");
      location.hash = "#/";
    });
  });

  window.addEventListener("hashchange", route);
  if (window.PT) {
    window.PT.onChange = function () { route(); };
  }

  function boot() {
    Promise.all([
      api("/config").catch(function () { return null; }),
      api("/session").catch(function (e) { if (e.status === 401) return null; throw e; })
    ]).then(function (res) {
      STATE.config = res[0];
      if (res[1]) {
        STATE.customer = res[1].customer;
        STATE.csrf = res[1].csrf || sessionStorage.getItem("cs.csrf");
        if (STATE.csrf) sessionStorage.setItem("cs.csrf", STATE.csrf);
      }
      return fetch("/v1/intelligence/countries").then(function (r) { return r.ok ? r.json() : []; }).catch(function () { return []; });
    }).then(function (countries) {
      STATE.countries = Array.isArray(countries) ? countries : (countries.countries || []);
      return Promise.all([
        api("/catalog").then(function (c) { STATE.catalog = c; }).catch(function () { STATE.catalog = { modules: [], note: "" }; }),
        fetch("/v1/intelligence/overview").then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; })
      ]);
    }).then(function (r) {
      var ov = r[1] || {};
      STATE.industries = (ov.industries || []).slice(0, 24).map(function (x) {
        var lb = typeof x.label === "string" ? x.label : (x.label && PICK(x.label)) || x.industry || "";
        return { label: lb };
      }).filter(function (x) { return !!x.label; });
      route();
    }).catch(function (e) {
      view.innerHTML = '<div class="notice err">页面初始化失败：' + esc(e.message) + "</div>";
    });
  }

  if (window.PT) window.PT.apply();
  boot();
})();
