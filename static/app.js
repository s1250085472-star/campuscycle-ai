/* ==========================================================================
   CampusCycle AI 2.0 — Frontend Application Controller
   ========================================================================== */

const STATE = {
  tenants: [],
  activeTenantId: "tech_u",
  adminSchoolId: "tech_u",
  categories: [],
  conditions: [],
  usageDurations: [],
  pricingTags: [],
  selectedTags: new Set(["在保修期内", "发票/购买记录齐全", "原盒包装配件全"]),
  listings: [],
  activeMarketCat: "全部",
  uploadedImageData: "",
  lastPublishResult: null,
  apiConfigured: false,
  modelName: "deepseek-chat",
  overrideApiKey: "",
  metricsData: null,
};

const VIEW_META = {
  publish: {
    title: "AI 精细估价与智能发布",
    desc: "10大细分品类差异化折旧曲线 × DeepSeek 市场行情校准 × 校规风控审核",
  },
  marketplace: {
    title: "本校实名闲置集市",
    desc: "多租户校园圈严格隔离，支持搜索筛选、查看估价与一键发起本校校规检测",
  },
  rag: {
    title: "校友级 RAG 校规导购实验室",
    desc: "挂载当前高校专属规章知识库，支持「无 RAG vs 有 RAG」同屏防幻觉对比",
  },
  schools: {
    title: "高校租户与校规知识库管理",
    desc: "自由新增任意高校、自定义限电标准与校园风格，动态维护本校 RAG 条款",
  },
  analytics: {
    title: "AI 化改造实测效能监控面板",
    desc: "实时记录真实推理延迟、Token 消耗与单次成本，支持一键导出 CSV",
  },
};

const PUBLISH_PRESETS = {
  macbook: {
    name: "MacBook Air M2 16G+512G 午夜色",
    category: "手机/平板/电脑",
    orig: 8999,
    condition: "95新（轻微使用）",
    duration: "6-12个月",
    tags: ["在保修期内", "发票/购买记录齐全", "原盒包装配件全"],
    notes: "电池健康度96%，循环42次，仅写代码和看论文，支持图书馆当面验机。",
  },
  switch: {
    name: "任天堂 Switch《塞尔达传说：王国之泪》实体卡带（港版中文）",
    category: "文创/潮玩/游戏卡带",
    orig: 349,
    condition: "99新（几乎无痕）",
    duration: "1-6个月",
    tags: ["原盒包装配件全"],
    notes: "通关回血，金手指无划痕，盒子完好，校内自提。",
  },
  book: {
    name: "2026 考研英语一历年真题（张剑黄皮书含高分整理笔记）",
    category: "教材/考研/考公资料",
    orig: 78,
    condition: "95新（轻微使用）",
    duration: "1-6个月",
    tags: ["含高价值赠品/学霸笔记"],
    notes: "无缺页，铅笔做题已擦净，附送自己整理的英语作文模板活页。",
  },
  cable: {
    name: "倍思 65W Type-C 快充数据线（1.5米）",
    category: "外设/数码配件",
    orig: 18,
    condition: "9成新（正常痕迹）",
    duration: "6-12个月",
    tags: [],
    notes: "多买了一根闲置，充电正常无破皮，宿舍楼下自提。",
  },
  hairdryer: {
    name: "飞科 450W 折叠电吹风 + 迷你电煮锅打包",
    category: "台灯/宿舍小家电",
    orig: 129,
    condition: "9成新（正常痕迹）",
    duration: "6-12个月",
    tags: [],
    notes: "宿舍用了一学期，联系我手机 13812345678，或者加我微信发闲鱼外链拍。",
  },
};

const SCHOOL_SAMPLES = {
  tsinghua: {
    name: "清华大学",
    domain: "@tsinghua.edu.cn",
    power: 1000,
    spots: "紫荆公寓楼下 / 万人食堂门口 / C楼快递站",
    style: "你是清华园接地气的学长/学姐，常用‘紫荆自提’、‘期末回血’、‘不墨迹直接来’，干练真诚有性价比感。",
    rule: "紫荆学生公寓单件合规电器功率不得超过 1000W，严禁使用电热锅、电磁炉、热得快等违禁烹饪发热电器，严禁电动车锂电池带入室内充电。",
  },
  fudan: {
    name: "复旦大学",
    domain: "@fudan.edu.cn",
    power: 800,
    spots: "光华楼前 / 南区快递站 / 本部北区体育馆",
    style: "你是复旦校园热心校友，口吻温和文艺又实在，习惯标注‘南区/北区自提’、‘光华楼面交’，强调成色干净省心。",
    rule: "学生园区宿舍限电 800W，允许合规护眼台灯及低功率小家电，严禁一切违章大功率发热器具与私拉乱接电源。",
  },
  whu: {
    name: "武汉大学",
    domain: "@whu.edu.cn",
    power: 600,
    spots: "信息学部快递点 / 樱顶 / 桂园食堂门口",
    style: "你是珞珈山爽朗热心的武大校友，熟悉‘信部/文理学部/工学部自提’，幽默大方，突出实用与顺路交接。",
    rule: "学生宿舍限电 600W，严禁使用电煮锅、小太阳、卷发棒等无温控发热电器，校内二手交易须坚持当面验货防止站外定金诈骗。",
  },
};

/* ---------- Utilities ---------- */
function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showToast(msg) {
  const box = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateY(6px)";
    el.style.transition = "all 0.2s";
    setTimeout(() => el.remove(), 220);
  }, 2800);
}

function getActiveTenant() {
  return STATE.tenants.find((t) => t.id === STATE.activeTenantId) || STATE.tenants[0];
}

function toggleSidebar() {
  document.getElementById("sidebar").classList.toggle("open");
}

function toggleTheme() {
  const root = document.documentElement;
  const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
  root.setAttribute("data-theme", next);
  localStorage.setItem("cc_theme", next);
  const btn = document.getElementById("themeBtn");
  btn.innerHTML =
    next === "dark"
      ? `<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>`
      : `<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`;
}

function openModal(id) {
  document.getElementById(id).classList.add("open");
}

function closeModal(id) {
  document.getElementById(id).classList.remove("open");
}

/* ---------- Navigation ---------- */
function switchView(viewId) {
  document.querySelectorAll(".view-panel").forEach((el) => el.classList.remove("active"));
  document.querySelectorAll(".nav-item").forEach((el) => el.classList.remove("active"));
  const target = document.getElementById(`view-${viewId}`);
  if (target) target.classList.add("active");
  const navBtn = document.querySelector(`.nav-item[data-view="${viewId}"]`);
  if (navBtn) navBtn.classList.add("active");

  const meta = VIEW_META[viewId];
  if (meta) {
    document.getElementById("topbarTitle").textContent = meta.title;
    document.getElementById("topbarDesc").textContent = meta.desc;
  }
  document.getElementById("sidebar").classList.remove("open");

  if (viewId === "marketplace") loadListings();
  if (viewId === "schools") renderSchoolAdmin();
  if (viewId === "analytics") refreshMetrics();
}

/* ---------- Bootstrap & Tenant Sync ---------- */
async function initApp() {
  const savedTheme = localStorage.getItem("cc_theme");
  if (savedTheme === "dark") {
    document.documentElement.setAttribute("data-theme", "dark");
    toggleTheme();
    toggleTheme();
  }

  const resp = await fetch("/api/bootstrap");
  const d = await resp.json();
  STATE.tenants = d.tenants || [];
  STATE.categories = d.categories || [];
  STATE.conditions = d.conditions || [];
  STATE.usageDurations = d.usage_durations || [];
  STATE.pricingTags = d.pricing_tags || [];
  STATE.apiConfigured = !!d.api_configured;
  STATE.modelName = d.model_name || "deepseek-chat";

  if (STATE.tenants.length && !STATE.tenants.find((t) => t.id === STATE.activeTenantId)) {
    STATE.activeTenantId = STATE.tenants[0].id;
  }
  STATE.adminSchoolId = STATE.activeTenantId;

  populatePublishOptions();
  renderTenantUI();
  updateApiStatusPill();
  await loadListings();
  refreshMetrics();
}

function updateApiStatusPill() {
  const dot = document.getElementById("apiStatusDot");
  const text = document.getElementById("apiStatusText");
  const active = STATE.apiConfigured || !!STATE.overrideApiKey;
  if (active) {
    dot.classList.add("live");
    text.textContent = `DeepSeek (${STATE.modelName}) 已就绪`;
  } else {
    dot.classList.remove("live");
    text.textContent = "离线演示模式（点击配 Key）";
  }
}

function renderTenantUI() {
  const sel = document.getElementById("globalTenantSelect");
  sel.innerHTML = STATE.tenants
    .map(
      (t) =>
        `<option value="${esc(t.id)}" ${t.id === STATE.activeTenantId ? "selected" : ""}>${esc(t.name)}（限电 ${t.dorm_power_limit_w}W）</option>`
    )
    .join("");

  const cur = getActiveTenant();
  if (!cur) return;
  document.getElementById("sidebarDomain").textContent = cur.domain;
  document.getElementById("sidebarPower").textContent = `⚡ ${cur.dorm_power_limit_w}W 限电`;
  document.getElementById("sidebarRuleSummary").textContent = `本校已载入 ${(cur.rules || []).length} 条校规`;
  document.getElementById("navSchoolCount").textContent = STATE.tenants.length;

  document.getElementById("pubSchoolBadge").textContent = `${cur.name} · 限电 ${cur.dorm_power_limit_w}W`;
  document.getElementById("marketTenantBadge").textContent = `${cur.name} (${cur.domain})`;
  document.getElementById("ragTenantBadge").textContent = `${cur.name} · ${(cur.rules || []).length} 条专属校规`;
}

function onSwitchTenant(tid) {
  STATE.activeTenantId = tid;
  STATE.adminSchoolId = tid;
  renderTenantUI();
  loadListings();
  renderSchoolAdmin();
  const cur = getActiveTenant();
  showToast(`已切换至「${cur.name}」多租户空间（限电 ${cur.dorm_power_limit_w}W）`);
}

/* ---------- Smart Publish & Multi-Factor Valuation ---------- */
function populatePublishOptions() {
  const catSel = document.getElementById("pubCategory");
  catSel.innerHTML = STATE.categories
    .map((c) => `<option value="${esc(c.name)}">${esc(c.name)}</option>`)
    .join("");
  onCategoryHintChange();

  document.getElementById("pubCondition").innerHTML = STATE.conditions
    .map((c) => `<option value="${esc(c)}" ${c.startsWith("95新") ? "selected" : ""}>${esc(c)}</option>`)
    .join("");

  document.getElementById("pubDuration").innerHTML = STATE.usageDurations
    .map((u) => `<option value="${esc(u)}" ${u === "6-12个月" ? "selected" : ""}>${esc(u)}</option>`)
    .join("");

  renderTagChips();
  renderMarketCatBar();
}

function onCategoryHintChange() {
  const val = document.getElementById("pubCategory").value;
  const found = STATE.categories.find((c) => c.name === val);
  document.getElementById("categoryHintBox").textContent = found
    ? `📊 品类特征：${found.desc}`
    : "";
}

function renderTagChips() {
  const container = document.getElementById("pubTagChips");
  container.innerHTML = STATE.pricingTags
    .map((tag) => {
      const isNeg = tag.includes("划痕") || tag.includes("暗病");
      const sel = STATE.selectedTags.has(tag) ? "selected" : "";
      return `<button type="button" class="tag-toggle ${isNeg ? "negative" : ""} ${sel}" onclick="togglePricingTag('${esc(tag)}')">${esc(tag)}</button>`;
    })
    .join("");
}

function togglePricingTag(tag) {
  if (STATE.selectedTags.has(tag)) STATE.selectedTags.delete(tag);
  else STATE.selectedTags.add(tag);
  renderTagChips();
}

function applyPublishPreset(key) {
  const p = PUBLISH_PRESETS[key];
  if (!p) return;
  document.getElementById("pubName").value = p.name;
  document.getElementById("pubCategory").value = p.category;
  document.getElementById("pubOrigPrice").value = p.orig;
  document.getElementById("pubCondition").value = p.condition;
  document.getElementById("pubDuration").value = p.duration;
  document.getElementById("pubNotes").value = p.notes;
  STATE.selectedTags = new Set(p.tags);
  onCategoryHintChange();
  renderTagChips();
  showToast(`已载入测试样例：${p.name}`);
}

function handleImageUpload(e) {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    STATE.uploadedImageData = reader.result;
    const img = document.getElementById("pubImgPreview");
    img.src = reader.result;
    img.style.display = "block";
    document.getElementById("pubImgTitle").textContent = `已选择：${file.name}`;
  };
  reader.readAsDataURL(file);
}

async function runSmartPublish() {
  const btn = document.getElementById("btnRunPublish");
  const origHtml = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner"></span><span>正在调用模型校准行情与审核合规性...</span>`;

  try {
    const payload = {
      tenant_id: STATE.activeTenantId,
      item_name: document.getElementById("pubName").value.trim(),
      category: document.getElementById("pubCategory").value,
      condition: document.getElementById("pubCondition").value,
      usage_duration: document.getElementById("pubDuration").value,
      original_price: document.getElementById("pubOrigPrice").value
        ? Number(document.getElementById("pubOrigPrice").value)
        : null,
      tags: Array.from(STATE.selectedTags),
      notes: document.getElementById("pubNotes").value.trim(),
      api_key: STATE.overrideApiKey,
    };

    const resp = await fetch("/api/publish", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const d = await resp.json();
    STATE.lastPublishResult = { input: payload, result: d };
    renderPublishResult(d);
    refreshMetrics();
  } catch (err) {
    showToast("请求失败，请检查本地服务状态");
  } finally {
    btn.disabled = false;
    btn.innerHTML = origHtml;
  }
}

function renderPublishResult(d) {
  document.getElementById("publishEmptyState").style.display = "none";
  document.getElementById("publishResultBody").style.display = "block";

  const p = d.pricing;
  const a = d.audit;

  document.getElementById("pubPricingSourceBadge").textContent = p.pricing_source || "混合估价";
  document.getElementById("pubPricingSourceBadge").className = "badge badge-primary";

  // Audit Banner
  const banner = document.getElementById("pubAuditBanner");
  const isDanger = a.status.includes("拦截");
  const isWarn = a.status.includes("提醒");
  banner.className = `audit-banner ${isDanger ? "danger" : isWarn ? "warn" : "ok"}`;
  const alerts = [...(a.risk_alerts || []), ...(a.privacy_warnings || [])];
  banner.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;font-weight:700;">
      <span>校规风控与隐私安全检测</span>
      <span class="badge ${isDanger ? "badge-danger" : isWarn ? "badge-warn" : "badge-ok"}">${esc(a.status)}</span>
    </div>
    ${
      alerts.length
        ? `<div style="margin-top:6px;font-size:12.5px;">${alerts.map((x) => `<div>• ${esc(x)}</div>`).join("")}</div>`
        : `<div style="margin-top:4px;font-size:12.5px;opacity:.85;">符合本校宿舍限电与交易安全规定，无隐私泄露风险。</div>`
    }
  `;

  // Price Hero
  document.getElementById("resMsrp").textContent = `¥${p.estimated_msrp}${p.has_original_price ? "（用户填入）" : "（AI 估算新品价）"}`;
  document.getElementById("resRetention").textContent = `综合残值率 ${p.retention_pct}%`;
  document.getElementById("resFastPrice").textContent = `¥${p.fast_price}`;
  document.getElementById("resRecPrice").textContent = `¥${p.recommend_price}`;
  document.getElementById("resPatPrice").textContent = `¥${p.patient_price}`;
  document.getElementById("resRationale").textContent = p.rationale || "";
  document.getElementById("resBargainTip").textContent = p.bargain_tip ? `💡 挂价策略：${p.bargain_tip}` : "";

  document.getElementById("finalListingPrice").value = p.recommend_price;
  selectListingPrice("rec", false);

  // Breakdown
  document.getElementById("resBreakdown").innerHTML = (p.breakdown || [])
    .map(
      (b) => `
      <div class="breakdown-row">
        <div>
          <div class="b-label">${esc(b.label)}</div>
          <div class="b-note">${esc(b.note || "")}</div>
        </div>
        <div class="b-val tabular">${esc(b.value)}</div>
      </div>`
    )
    .join("");

  // Copy
  document.getElementById("resCopyText").value = d.copy || "";
  document.getElementById("resLlmMeta").textContent = `${d.llm.model} · ${d.llm.latency_ms}ms · ¥${d.llm.cost_cny}`;
}

function selectListingPrice(tier, toast = true) {
  if (!STATE.lastPublishResult) return;
  const p = STATE.lastPublishResult.result.pricing;
  ["tierFast", "tierRec", "tierPat"].forEach((id) => document.getElementById(id).classList.remove("recommended"));
  if (tier === "fast") {
    document.getElementById("tierFast").classList.add("recommended");
    document.getElementById("finalListingPrice").value = p.fast_price;
  } else if (tier === "pat") {
    document.getElementById("tierPat").classList.add("recommended");
    document.getElementById("finalListingPrice").value = p.patient_price;
  } else {
    document.getElementById("tierRec").classList.add("recommended");
    document.getElementById("finalListingPrice").value = p.recommend_price;
  }
  if (toast) showToast("已更新最终上架售价");
}

async function publishToMarketplace() {
  if (!STATE.lastPublishResult) return;
  const { input, result } = STATE.lastPublishResult;
  if (result.audit.status.includes("拦截")) {
    showToast("⚠️ 该商品触发高风险校规拦截，禁止直接上架集市！");
    return;
  }
  const finalPrice = Number(document.getElementById("finalListingPrice").value || result.pricing.recommend_price);
  const copyText = document.getElementById("resCopyText").value.trim();

  const resp = await fetch("/api/listings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      tenant_id: STATE.activeTenantId,
      item_name: input.item_name,
      category: input.category,
      condition: input.condition,
      usage_duration: input.usage_duration,
      original_price: result.pricing.estimated_msrp,
      price: finalPrice,
      fast_price: result.pricing.fast_price,
      patient_price: result.pricing.patient_price,
      copy: copyText,
      tags: input.tags,
      audit_status: result.audit.status,
      image_data: STATE.uploadedImageData,
    }),
  });
  if (resp.ok) {
    showToast("🎉 商品已成功上架至本校闲置集市！");
    await loadListings();
    switchView("marketplace");
  }
}

/* ---------- Marketplace ---------- */
function renderMarketCatBar() {
  const bar = document.getElementById("marketCatBar");
  const cats = ["全部", ...STATE.categories.map((c) => c.name)];
  bar.innerHTML = cats
    .map(
      (c) =>
        `<button class="cat-pill ${STATE.activeMarketCat === c ? "active" : ""}" onclick="setMarketCat('${esc(c)}')">${esc(c)}</button>`
    )
    .join("");
}

function setMarketCat(cat) {
  STATE.activeMarketCat = cat;
  renderMarketCatBar();
  renderMarketplace();
}

async function loadListings() {
  const resp = await fetch(`/api/listings?tenant_id=${encodeURIComponent(STATE.activeTenantId)}`);
  const d = await resp.json();
  STATE.listings = d.listings || [];
  document.getElementById("navListingCount").textContent = STATE.listings.length;
  renderMarketplace();
}

function renderMarketplace() {
  const grid = document.getElementById("marketGrid");
  const q = (document.getElementById("marketSearch")?.value || "").trim().toLowerCase();
  const filtered = STATE.listings.filter((item) => {
    const matchCat = STATE.activeMarketCat === "全部" || item.category === STATE.activeMarketCat;
    const matchQ = !q || item.item_name.toLowerCase().includes(q) || (item.copy || "").toLowerCase().includes(q);
    return matchCat && matchQ;
  });

  if (!filtered.length) {
    grid.innerHTML = `
      <div class="card" style="grid-column:1/-1;">
        <div class="empty-state">
          <div style="font-weight:700;color:var(--text);margin-bottom:6px;">当前筛选条件下暂无本校在售商品</div>
          <div style="font-size:12.5px;margin-bottom:14px;">去“AI 估价与智能发布”页面发布本校第一件闲置好物吧！</div>
          <button class="btn btn-primary btn-sm" onclick="switchView('publish')">去发布闲置</button>
        </div>
      </div>`;
    return;
  }

  grid.innerHTML = filtered
    .map((item) => {
      const thumb = item.image_data
        ? `<img src="${item.image_data}" alt="${esc(item.item_name)}" />`
        : `<div class="item-thumb-placeholder">
             <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>
             <span>${esc(item.category)}</span>
           </div>`;
      return `
      <article class="item-card">
        <div class="item-thumb">
          ${thumb}
          <span class="badge badge-primary item-thumb-badge">${esc(item.category)}</span>
          <span class="item-thumb-cond">${esc(item.condition)}</span>
        </div>
        <div class="item-body">
          <div class="item-name">${esc(item.item_name)}</div>
          <div class="item-copy">${esc(item.copy)}</div>
          <div style="display:flex;flex-wrap:wrap;gap:5px;margin-bottom:10px;">
            ${(item.tags || []).slice(0, 3).map((t) => `<span class="badge badge-neutral">${esc(t)}</span>`).join("")}
          </div>
          <div class="item-price-row">
            <div>
              <span class="price-now tabular">¥${item.price}</span>
              ${item.original_price ? `<span class="price-orig tabular">原价 ¥${item.original_price}</span>` : ""}
            </div>
            <span style="font-size:11.5px;color:var(--text-muted);">${esc(item.created_at || "")}</span>
          </div>
          <div class="item-actions">
            <button class="btn btn-outline btn-sm" onclick="askRagAboutItem('${esc(item.id)}')">查本校合规</button>
            <button class="btn btn-primary btn-sm" onclick="openListingDetail('${esc(item.id)}')">查看详情</button>
          </div>
        </div>
      </article>`;
    })
    .join("");
}

function askRagAboutItem(id) {
  const item = STATE.listings.find((x) => x.id === id);
  if (!item) return;
  const cur = getActiveTenant();
  switchView("rag");
  document.getElementById("ragQuestion").value = `我想买校内同学挂的「${item.item_name}」（${item.condition}，售价¥${item.price}），在${cur.name}宿舍使用合规吗？交易时需要注意什么？`;
  runRagCompare();
}

function openListingDetail(id) {
  const item = STATE.listings.find((x) => x.id === id);
  if (!item) return;
  const modal = document.getElementById("listingModalContent");
  modal.innerHTML = `
    <div class="modal-header">
      <div>
        <div class="card-title">${esc(item.item_name)}</div>
        <div class="card-sub">${esc(item.seller)} · ${esc(item.created_at)}</div>
      </div>
      <button class="icon-btn" onclick="closeModal('listingModal')">✕</button>
    </div>
    ${item.image_data ? `<img src="${item.image_data}" style="width:100%;max-height:240px;object-fit:cover;border-radius:12px;margin-bottom:14px;border:1px solid var(--border);" />` : ""}
    <div style="display:flex;align-items:baseline;gap:10px;margin-bottom:12px;">
      <span class="price-now tabular" style="font-size:28px;">¥${item.price}</span>
      ${item.original_price ? `<span class="price-orig tabular">参考新品价 ¥${item.original_price}</span>` : ""}
      <span class="badge badge-ok" style="margin-left:auto;">${esc(item.audit_status || "合规")}</span>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:14px;">
      <span class="badge badge-primary">${esc(item.category)}</span>
      <span class="badge badge-neutral">${esc(item.condition)}</span>
      <span class="badge badge-neutral">使用 ${esc(item.usage_duration || "未知")}</span>
      ${(item.tags || []).map((t) => `<span class="badge badge-neutral">${esc(t)}</span>`).join("")}
    </div>
    <div style="padding:14px;border-radius:10px;background:var(--bg-subtle);font-size:13.5px;line-height:1.7;margin-bottom:14px;">
      ${esc(item.copy)}
    </div>
    <div class="modal-footer">
      <button class="btn btn-danger-ghost btn-sm" onclick="deleteListing('${esc(item.id)}')">下架该商品</button>
      <button class="btn btn-outline" onclick="closeModal('listingModal');askRagAboutItem('${esc(item.id)}')">用本校 RAG 导购咨询</button>
      <button class="btn btn-primary" onclick="closeModal('listingModal');showToast('已发送校内担保交易意向给卖家！')">发起校内担保交易</button>
    </div>
  `;
  openModal("listingModal");
}

async function deleteListing(id) {
  await fetch(`/api/listings/${encodeURIComponent(id)}/delete`, { method: "POST" });
  closeModal("listingModal");
  showToast("商品已下架");
  loadListings();
}

/* ---------- RAG Guide & Side-by-Side Comparison ---------- */
function setRagQuestion(text) {
  document.getElementById("ragQuestion").value = text;
}

function renderRagColumn(title, data, highlight) {
  const hitsHtml = (data.matched_rules || []).length
    ? data.matched_rules
        .map(
          (r) => `
          <div class="rule-citation">
            <div style="display:flex;justify-content:space-between;gap:8px;font-weight:700;">
              <span>${esc(r.source)}</span>
              <span class="tabular" style="color:var(--emerald);">相关度 ${Math.round(r.score * 100)}%</span>
            </div>
            <div style="margin-top:4px;color:var(--text-secondary);">${esc(r.text)}</div>
            <div class="score-bar-track"><div class="score-bar-fill" style="width:${Math.min(100, Math.round(r.score * 100))}%"></div></div>
          </div>`
        )
        .join("")
    : `<div style="margin-top:10px;font-size:12px;color:var(--text-muted);">${
        data.use_rag ? "本校知识库未命中高于阈值的条款（已触发防幻觉保守拒答保护）" : "未开启校规知识库检索（纯裸模型自由生成）"
      }</div>`;

  return `
    <div class="rag-col ${highlight ? "highlight" : ""}">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
        <span style="font-weight:700;font-size:14px;">${esc(title)}</span>
        <span class="badge ${data.use_rag ? "badge-ok" : "badge-warn"} tabular">${esc(data.llm.model)} · ${data.llm.latency_ms}ms</span>
      </div>
      <div class="rag-answer-text">${esc(data.answer)}</div>
      <div style="margin-top:12px;font-size:12px;font-weight:700;color:var(--text-secondary);">知识库溯源依据：</div>
      ${hitsHtml}
    </div>
  `;
}

async function runRagSingle() {
  const q = document.getElementById("ragQuestion").value.trim();
  if (!q) return;
  const useRag = document.getElementById("ragEnableCheck").checked;
  const area = document.getElementById("ragResultArea");
  area.innerHTML = `<div class="empty-state"><span class="spinner" style="border-color:var(--border-strong);border-top-color:var(--primary);display:inline-block;"></span><div style="margin-top:10px;">正在检索本校规章并生成回复...</div></div>`;

  const resp = await fetch("/api/guide", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      tenant_id: STATE.activeTenantId,
      question: q,
      use_rag: useRag,
      api_key: STATE.overrideApiKey,
    }),
  });
  const d = await resp.json();
  const cur = getActiveTenant();
  area.innerHTML = renderRagColumn(
    useRag ? `实验组：已挂载「${cur.name}」专属校规 RAG` : "对照组：未开启 RAG 裸模型回答",
    d,
    useRag
  );
  refreshMetrics();
}

async function runRagCompare() {
  const q = document.getElementById("ragQuestion").value.trim();
  if (!q) return;
  const btn = document.getElementById("btnRagCompare");
  btn.disabled = true;
  const area = document.getElementById("ragResultArea");
  area.innerHTML = `<div class="empty-state"><span class="spinner" style="border-color:var(--border-strong);border-top-color:var(--primary);display:inline-block;"></span><div style="margin-top:10px;">正在同步请求「无 RAG 裸模型」与「本校专属 RAG」进行双栏防幻觉对照...</div></div>`;

  try {
    const resp = await fetch("/api/guide_compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        tenant_id: STATE.activeTenantId,
        question: q,
        api_key: STATE.overrideApiKey,
      }),
    });
    const d = await resp.json();
    const cur = getActiveTenant();
    area.innerHTML = `
      <div class="rag-compare-grid">
        ${renderRagColumn("对照组 · 无 RAG 裸模型（易模糊/跨校幻觉）", d.no_rag, false)}
        ${renderRagColumn(`实验组 · 挂载「${cur.name}」专属 RAG（精准溯源）`, d.with_rag, true)}
      </div>
    `;
    refreshMetrics();
  } finally {
    btn.disabled = false;
  }
}

/* ---------- Schools & Knowledge Base Management ---------- */
function renderSchoolAdmin() {
  const listEl = document.getElementById("schoolAdminList");
  if (!STATE.tenants.find((t) => t.id === STATE.adminSchoolId) && STATE.tenants.length) {
    STATE.adminSchoolId = STATE.tenants[0].id;
  }

  listEl.innerHTML = STATE.tenants
    .map(
      (t) => `
      <div class="school-item ${t.id === STATE.adminSchoolId ? "active" : ""}" onclick="selectAdminSchool('${esc(t.id)}')">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <strong style="font-size:14px;">${esc(t.name)}</strong>
          ${t.id === STATE.activeTenantId ? `<span class="badge badge-primary">当前浏览</span>` : ""}
        </div>
        <div style="font-size:12px;color:var(--text-muted);margin-top:4px;">
          ${esc(t.domain)} · 限电 ${t.dorm_power_limit_w}W · ${(t.rules || []).length} 条校规
        </div>
      </div>`
    )
    .join("");

  const cur = STATE.tenants.find((t) => t.id === STATE.adminSchoolId);
  if (!cur) return;

  document.getElementById("adminSchoolName").textContent = cur.name;
  document.getElementById("editSchoolName").value = cur.name || "";
  document.getElementById("editSchoolDomain").value = cur.domain || "";
  document.getElementById("editSchoolPower").value = cur.dorm_power_limit_w || 500;
  document.getElementById("editSchoolSpots").value = cur.campus_spots || "";
  document.getElementById("editSchoolStyle").value = cur.style_prompt || "";
  document.getElementById("btnDeleteSchool").style.display = STATE.tenants.length > 1 ? "inline-flex" : "none";

  const rules = cur.rules || [];
  document.getElementById("adminRuleCount").textContent = `${rules.length} 条条款`;
  document.getElementById("adminRulesList").innerHTML = rules.length
    ? rules
        .map(
          (r) => `
          <div class="rule-list-item">
            <div>
              <div style="font-weight:700;font-size:13px;color:var(--text);">${esc(r.source)}</div>
              <div style="font-size:12.5px;color:var(--text-secondary);margin-top:3px;line-height:1.55;">${esc(r.text)}</div>
            </div>
            <button class="btn btn-danger-ghost btn-sm" onclick="deleteRuleFromSchool('${esc(r.id)}')">删除</button>
          </div>`
        )
        .join("")
    : `<div style="font-size:12.5px;color:var(--text-muted);padding:12px 0;">暂无校规条款，请在下方添加。</div>`;
}

function selectAdminSchool(tid) {
  STATE.adminSchoolId = tid;
  renderSchoolAdmin();
}

function useAdminSchoolAsActive() {
  onSwitchTenant(STATE.adminSchoolId);
}

async function saveSchoolSettings() {
  const tid = STATE.adminSchoolId;
  const resp = await fetch(`/api/tenants/${encodeURIComponent(tid)}/update`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: document.getElementById("editSchoolName").value.trim(),
      domain: document.getElementById("editSchoolDomain").value.trim(),
      dorm_power_limit_w: Number(document.getElementById("editSchoolPower").value || 500),
      campus_spots: document.getElementById("editSchoolSpots").value.trim(),
      style_prompt: document.getElementById("editSchoolStyle").value.trim(),
    }),
  });
  const d = await resp.json();
  if (resp.ok) {
    STATE.tenants = d.tenants;
    renderTenantUI();
    renderSchoolAdmin();
    showToast("✅ 学校配置已保存并持久化");
  }
}

async function addRuleToSchool() {
  const source = document.getElementById("newRuleSource").value.trim();
  const text = document.getElementById("newRuleText").value.trim();
  if (!source || !text) {
    showToast("请填写条款出处与正文内容");
    return;
  }
  const resp = await fetch(`/api/tenants/${encodeURIComponent(STATE.adminSchoolId)}/rules`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source, text }),
  });
  if (resp.ok) {
    const d = await resp.json();
    const idx = STATE.tenants.findIndex((t) => t.id === STATE.adminSchoolId);
    if (idx !== -1) STATE.tenants[idx] = d.tenant;
    document.getElementById("newRuleSource").value = "";
    document.getElementById("newRuleText").value = "";
    renderTenantUI();
    renderSchoolAdmin();
    showToast("✅ 新校规条款已入库，RAG 导购即刻生效！");
  }
}

async function deleteRuleFromSchool(rid) {
  const resp = await fetch(
    `/api/tenants/${encodeURIComponent(STATE.adminSchoolId)}/rules/${encodeURIComponent(rid)}/delete`,
    { method: "POST" }
  );
  if (resp.ok) {
    const d = await resp.json();
    const idx = STATE.tenants.findIndex((t) => t.id === STATE.adminSchoolId);
    if (idx !== -1) STATE.tenants[idx] = d.tenant;
    renderTenantUI();
    renderSchoolAdmin();
    showToast("已移除该条校规");
  }
}

async function deleteSelectedSchool() {
  const cur = STATE.tenants.find((t) => t.id === STATE.adminSchoolId);
  if (!cur) return;
  if (!confirm(`确定要删除高校租户「${cur.name}」吗？`)) return;
  const resp = await fetch(`/api/tenants/${encodeURIComponent(cur.id)}/delete`, { method: "POST" });
  const d = await resp.json();
  if (resp.ok) {
    STATE.tenants = d.tenants;
    if (STATE.activeTenantId === cur.id) STATE.activeTenantId = STATE.tenants[0].id;
    STATE.adminSchoolId = STATE.tenants[0].id;
    renderTenantUI();
    renderSchoolAdmin();
    loadListings();
    showToast(`已删除高校「${cur.name}」`);
  } else {
    showToast(d.error || "删除失败");
  }
}

/* ---------- Add School Modal ---------- */
function openAddSchoolModal() {
  document.getElementById("newSchoolName").value = "";
  document.getElementById("newSchoolDomain").value = "";
  document.getElementById("newSchoolPower").value = 600;
  document.getElementById("newSchoolSpots").value = "";
  document.getElementById("newSchoolStyle").value = "";
  document.getElementById("newSchoolFirstRule").value = "";
  openModal("addSchoolModal");
}

function fillSchoolSample(key) {
  const s = SCHOOL_SAMPLES[key];
  if (!s) return;
  document.getElementById("newSchoolName").value = s.name;
  document.getElementById("newSchoolDomain").value = s.domain;
  document.getElementById("newSchoolPower").value = s.power;
  document.getElementById("newSchoolSpots").value = s.spots;
  document.getElementById("newSchoolStyle").value = s.style;
  document.getElementById("newSchoolFirstRule").value = s.rule;
}

async function submitNewSchool() {
  const name = document.getElementById("newSchoolName").value.trim();
  const domain = document.getElementById("newSchoolDomain").value.trim();
  if (!name) {
    showToast("请输入学校名称");
    return;
  }
  const firstRule = document.getElementById("newSchoolFirstRule").value.trim();
  const rules = firstRule
    ? [{ source: `《${name}学生宿舍与校园安全管理规定》核心条款`, text: firstRule }]
    : [];

  const resp = await fetch("/api/tenants", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name,
      domain,
      dorm_power_limit_w: Number(document.getElementById("newSchoolPower").value || 600),
      campus_spots: document.getElementById("newSchoolSpots").value.trim(),
      style_prompt: document.getElementById("newSchoolStyle").value.trim(),
      rules,
    }),
  });
  const d = await resp.json();
  if (resp.ok) {
    STATE.tenants = d.tenants;
    STATE.activeTenantId = d.tenant.id;
    STATE.adminSchoolId = d.tenant.id;
    closeModal("addSchoolModal");
    renderTenantUI();
    renderSchoolAdmin();
    loadListings();
    showToast(`🎓 已成功接入新高校「${d.tenant.name}」并自动切换！`);
  } else {
    showToast(d.error || "新增失败");
  }
}

/* ---------- API Override Modal ---------- */
function openApiModal() {
  document.getElementById("overrideApiKey").value = STATE.overrideApiKey;
  openModal("apiModal");
}

function saveApiKeyOverride() {
  STATE.overrideApiKey = document.getElementById("overrideApiKey").value.trim();
  updateApiStatusPill();
  closeModal("apiModal");
  showToast("API 配置已更新");
}

/* ---------- Analytics & Metrics ---------- */
async function refreshMetrics() {
  const resp = await fetch("/api/metrics");
  const d = await resp.json();
  STATE.metricsData = d;

  document.getElementById("kpiCount").textContent = d.summary.count;
  document.getElementById("kpiLatency").textContent = d.summary.count ? `${d.summary.avg_latency_ms} ms` : "-- ms";
  document.getElementById("kpiCost").textContent = d.summary.count ? `¥${d.summary.avg_cost_cny}` : "-- 元";
  document.getElementById("kpiSpeedup").textContent = d.summary.count ? `${d.summary.speedup_x}x` : "-- x";
  document.getElementById("kpiTokens").textContent = `总计 ${d.summary.total_tokens || 0} Tokens`;

  const logs = d.logs || [];
  const barsEl = document.getElementById("latencyBars");
  if (logs.length) {
    const maxLat = Math.max(...logs.map((x) => x.latency_ms), 500);
    barsEl.innerHTML = logs
      .slice(-18)
      .map((r) => {
        const pct = Math.max(8, Math.round((r.latency_ms / maxLat) * 100));
        return `
        <div class="mini-bar-wrap" title="${esc(r.module)} · ${r.latency_ms}ms">
          <span class="tabular" style="font-size:10px;color:var(--text-muted);">${r.latency_ms}</span>
          <div class="mini-bar" style="height:${pct}%"></div>
          <span style="font-size:10px;color:var(--text-muted);">${esc(r.time.slice(0, 5))}</span>
        </div>`;
      })
      .join("");
  }

  const tbody = document.getElementById("metricsBody");
  if (!logs.length) return;
  tbody.innerHTML = logs
    .slice()
    .reverse()
    .map(
      (r) => `
      <tr>
        <td class="tabular">${esc(r.time)}</td>
        <td><strong>${esc(r.tenant_name)}</strong></td>
        <td>${esc(r.module)}</td>
        <td><span class="badge badge-neutral">${esc(r.mode_label)}</span></td>
        <td class="tabular">${r.latency_ms} ms</td>
        <td class="tabular">${r.prompt_tokens} / ${r.completion_tokens}</td>
        <td class="tabular">¥${r.cost_cny}</td>
      </tr>`
    )
    .join("");
}

function exportMetricsCsv() {
  const logs = STATE.metricsData?.logs || [];
  if (!logs.length) {
    showToast("暂无日志可导出");
    return;
  }
  const header = ["time", "tenant_name", "module", "mode_label", "latency_ms", "prompt_tokens", "completion_tokens", "cost_cny"];
  const rows = [header.join(","), ...logs.map((r) => header.map((k) => `"${String(r[k] ?? "").replace(/"/g, '""')}"`).join(","))];
  const blob = new Blob(["\uFEFF" + rows.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `campuscycle_metrics_${Date.now()}.csv`;
  a.click();
  URL.revokeObjectURL(url);
  showToast("已导出实测性能日志 CSV");
}

window.addEventListener("DOMContentLoaded", initApp);
