/* ==========================================================================
   CampusCycle AI 3.0 — Multimodal Vision Valuation & Airy Campus App
   ========================================================================== */

const STATE = {
  tenants: [],
  activeTenantId: "tech_u",
  adminSchoolId: "tech_u",
  categories: [],
  conditions: [],
  usageDurations: [],
  pricingTags: [],
  selectedTags: new Set(),
  listings: [],
  activeMarketCat: "全部",
  uploadedImageData: "",
  uploadedImageMeta: "",
  lastValuation: null,
  apiConfigured: false,
  modelName: "deepseek-flash",
  overrideApiKey: "",
  metricsData: null,
};

const PUBLISH_PRESETS = {
  macbook: {
    name: "MacBook Air M2 16G+512G 午夜色（2022款）",
    category: "手机/平板/电脑",
    orig: 8999,
    condition: "95新（轻微使用）",
    duration: "1-2年",
    tags: ["发票/购买记录齐全", "原盒包装配件全"],
    notes: "电池健康度92%，循环120次，无磕碰无维修，支持图书馆当面验机。",
  },
  iphone: {
    name: "iPhone 14 Pro 256G 暗紫色 国行双卡",
    category: "手机/平板/电脑",
    orig: 8899,
    condition: "9成新（正常痕迹）",
    duration: "2年以上",
    tags: ["原盒包装配件全", "电池健康<85%/有小暗病"],
    notes: "电池健康81%，边框轻微戴壳痕，屏幕无划痕，全原装无拆修。",
  },
  switch: {
    name: "任天堂 Switch《塞尔达传说：王国之泪》港版中文实体卡带",
    category: "文创/潮玩/游戏卡带",
    orig: 349,
    condition: "99新（几乎无痕）",
    duration: "1-6个月",
    tags: ["原盒包装配件全"],
    notes: "通关回血，金手指几乎全新，盒子完好，校内自提。",
  },
  book: {
    name: "2026 考研英语一历年真题（张剑黄皮书含高分笔记）",
    category: "教材/考研/考公资料",
    orig: 78,
    condition: "95新（轻微使用）",
    duration: "1-6个月",
    tags: ["含高价值赠品/学霸笔记"],
    notes: "无缺页，铅笔勾画已擦净，附送整理好的大小作文模板活页。",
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
    style: "你是清华园接地气的学长/学姐，常用‘紫荆自提’、‘期末回血’、‘不墨迹’，干练真诚。",
    rule: "紫荆学生公寓单件合规电器功率不得超过 1000W，严禁使用电热锅、电磁炉、热得快等违禁烹饪发热电器，严禁电动车锂电池带入室内充电。",
  },
  fudan: {
    name: "复旦大学",
    domain: "@fudan.edu.cn",
    power: 800,
    spots: "光华楼前 / 南区快递站 / 北区体育馆",
    style: "你是复旦校园热心校友，口吻温和实在，习惯标注‘南区/北区自提’、‘光华楼面交’。",
    rule: "学生园区宿舍限电 800W，允许合规护眼台灯及低功率小家电，严禁违章大功率发热器具与私拉乱接电源。",
  },
  whu: {
    name: "武汉大学",
    domain: "@whu.edu.cn",
    power: 600,
    spots: "信息学部快递点 / 樱顶 / 桂园食堂门口",
    style: "你是珞珈山爽朗热心的武大校友，熟悉‘信部/文理学部/工学部自提’，大方实用。",
    rule: "学生宿舍限电 600W，严禁使用电煮锅、小太阳、卷发棒等无温控发热电器，校内二手交易须坚持当面验货防骗。",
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
  const stack = document.getElementById("toastStack");
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  stack.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateY(8px)";
    el.style.transition = "all 0.2s";
    setTimeout(() => el.remove(), 220);
  }, 2800);
}

function getActiveTenant() {
  return STATE.tenants.find((t) => t.id === STATE.activeTenantId) || STATE.tenants[0];
}

function openModal(id) {
  document.getElementById(id).classList.add("open");
}

function closeModal(id) {
  document.getElementById(id).classList.remove("open");
}

function toggleTheme() {
  const root = document.documentElement;
  const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
  root.setAttribute("data-theme", next);
  localStorage.setItem("cc_theme", next);
  updateThemeIcon(next);
}

function updateThemeIcon(mode) {
  const btn = document.getElementById("themeBtn");
  btn.innerHTML =
    mode === "dark"
      ? `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>`
      : `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`;
}

/* ---------- Topbar School Dropdown ---------- */
function toggleSchoolMenu(e) {
  e.stopPropagation();
  document.getElementById("schoolDropdown").classList.toggle("open");
}

function closeSchoolMenu() {
  document.getElementById("schoolDropdown").classList.remove("open");
}

document.addEventListener("click", (e) => {
  const dd = document.getElementById("schoolDropdown");
  const btn = document.getElementById("schoolTriggerBtn");
  if (dd && !dd.contains(e.target) && !btn.contains(e.target)) {
    dd.classList.remove("open");
  }
});

/* ---------- Navigation ---------- */
function switchView(viewId) {
  document.querySelectorAll(".view-panel").forEach((el) => el.classList.remove("active"));
  document.querySelectorAll(".nav-pill").forEach((el) => el.classList.remove("active"));
  document.getElementById(`view-${viewId}`)?.classList.add("active");
  document.querySelector(`.nav-pill[data-view="${viewId}"]`)?.classList.add("active");
  window.scrollTo({ top: 0, behavior: "smooth" });

  if (viewId === "marketplace") loadListings();
  if (viewId === "schools") renderSchoolAdmin();
  if (viewId === "analytics") refreshMetrics();
}

/* ---------- Bootstrap ---------- */
async function initApp() {
  const savedTheme = localStorage.getItem("cc_theme") || "light";
  document.documentElement.setAttribute("data-theme", savedTheme);
  updateThemeIcon(savedTheme);

  setupDragAndPaste();

  const resp = await fetch("/api/bootstrap");
  const d = await resp.json();
  STATE.tenants = d.tenants || [];
  STATE.categories = d.categories || [];
  STATE.conditions = d.conditions || [];
  STATE.usageDurations = d.usage_durations || [];
  STATE.pricingTags = d.pricing_tags || [];
  STATE.apiConfigured = !!d.api_configured;
  STATE.modelName = d.model_name || "deepseek-flash";

  if (STATE.tenants.length && !STATE.tenants.find((t) => t.id === STATE.activeTenantId)) {
    STATE.activeTenantId = STATE.tenants[0].id;
  }
  STATE.adminSchoolId = STATE.activeTenantId;

  populateFormOptions();
  renderTenantUI();
  updateApiStatus();
  await loadListings();
  refreshMetrics();
}

function updateApiStatus() {
  const el = document.getElementById("apiMiniStatus");
  const active = STATE.apiConfigured || !!STATE.overrideApiKey;
  el.textContent = active ? `${STATE.modelName} 就绪` : "演示模式";
  el.style.color = active ? "var(--accent)" : "var(--warn)";
}

function renderTenantUI() {
  const cur = getActiveTenant();
  if (!cur) return;

  document.getElementById("navSchoolName").textContent = cur.name;
  document.getElementById("navSchoolPower").textContent = `${cur.dorm_power_limit_w}W`;
  document.getElementById("navSchoolCount").textContent = STATE.tenants.length;
  document.getElementById("heroSchoolTag").textContent = `${cur.name} (${cur.domain}) · 限电 ${cur.dorm_power_limit_w}W · DeepSeek 视觉估价`;
  document.getElementById("marketTitle").textContent = `${cur.name} · 闲置集市`;
  document.getElementById("marketSubtitle").textContent = `仅展示 ${cur.domain} 认证校友发布的合规闲置`;
  document.getElementById("ragTenantBadge").textContent = `${cur.name} · 已载入 ${(cur.rules || []).length} 条校规`;

  document.getElementById("schoolDropdownList").innerHTML = STATE.tenants
    .map(
      (t) => `
      <button class="school-opt ${t.id === STATE.activeTenantId ? "active" : ""}" onclick="onSwitchTenant('${esc(t.id)}')">
        <div>
          <div style="font-weight:700;font-size:13.5px;">${esc(t.name)}</div>
          <div style="font-size:11.5px;color:var(--ink-muted);">${esc(t.domain)} · ${(t.rules || []).length} 条校规</div>
        </div>
        <span class="badge badge-neutral tabular">${t.dorm_power_limit_w}W</span>
      </button>`
    )
    .join("");
}

function onSwitchTenant(tid) {
  STATE.activeTenantId = tid;
  STATE.adminSchoolId = tid;
  closeSchoolMenu();
  renderTenantUI();
  loadListings();
  renderSchoolAdmin();
  const cur = getActiveTenant();
  showToast(`已切换至「${cur.name}」（宿舍限电 ${cur.dorm_power_limit_w}W）`);
}

/* ---------- Image Upload, Compression, Drag-Drop & Ctrl+V Paste ---------- */
function setupDragAndPaste() {
  const dz = document.getElementById("visionDropzone");
  ["dragenter", "dragover"].forEach((ev) => {
    dz.addEventListener(ev, (e) => {
      e.preventDefault();
      dz.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach((ev) => {
    dz.addEventListener(ev, (e) => {
      e.preventDefault();
      dz.classList.remove("dragover");
    });
  });
  dz.addEventListener("drop", (e) => {
    const file = e.dataTransfer?.files?.[0];
    if (file && file.type.startsWith("image/")) processImageFile(file);
  });

  window.addEventListener("paste", (e) => {
    const publishVisible = document.getElementById("view-publish")?.classList.contains("active");
    if (!publishVisible) return;
    const items = e.clipboardData?.items || [];
    for (const it of items) {
      if (it.type.startsWith("image/")) {
        const file = it.getAsFile();
        if (file) {
          processImageFile(file);
          break;
        }
      }
    }
  });
}

function handlePhotoSelected(e) {
  const file = e.target.files?.[0];
  if (file) processImageFile(file);
  e.target.value = "";
}

function compressImageToDataUrl(file, maxDim = 1024, quality = 0.82) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const img = new Image();
      img.onload = () => {
        let { width, height } = img;
        if (width > maxDim || height > maxDim) {
          if (width >= height) {
            height = Math.round((height * maxDim) / width);
            width = maxDim;
          } else {
            width = Math.round((width * maxDim) / height);
            height = maxDim;
          }
        }
        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(img, 0, 0, width, height);
        const dataUrl = canvas.toDataURL("image/jpeg", quality);
        resolve({ dataUrl, width, height });
      };
      img.onerror = reject;
      img.src = reader.result;
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

async function processImageFile(file) {
  try {
    const { dataUrl, width, height } = await compressImageToDataUrl(file);
    STATE.uploadedImageData = dataUrl;
    const kb = Math.round((dataUrl.length * 0.75) / 1024);
    STATE.uploadedImageMeta = `${width}×${height} · 约 ${kb} KB`;

    document.getElementById("visionDropzone").style.display = "none";
    document.getElementById("visionPreviewImg").src = dataUrl;
    document.getElementById("visionFileMeta").textContent = STATE.uploadedImageMeta;
    document.getElementById("visionPreviewCard").classList.add("visible");

    // 上传图片后立即自动调用 DeepSeek 视觉大模型识物 + 估价！
    await runVisionValuation();
  } catch (err) {
    showToast("图片读取失败，请换一张 JPG/PNG 图片重试");
  }
}

function clearUploadedPhoto() {
  STATE.uploadedImageData = "";
  STATE.uploadedImageMeta = "";
  document.getElementById("visionPreviewCard").classList.remove("visible");
  document.getElementById("visionObsBox").style.display = "none";
  document.getElementById("visionDropzone").style.display = "block";
}

async function runVisionValuation() {
  if (!STATE.uploadedImageData) {
    showToast("请先上传商品实拍图");
    return;
  }
  const badge = document.getElementById("visionStatusBadge");
  const btn = document.getElementById("btnReVision");
  const obsBox = document.getElementById("visionObsBox");

  badge.innerHTML = `<span class="spinner" style="width:12px;height:12px;"></span> DeepSeek 正在识图鉴定与估价...`;
  btn.disabled = true;
  obsBox.style.display = "block";
  obsBox.textContent = "正在分析图片中的品牌型号、外观新旧、可见配件与 2026 闲鱼真实成交行情，请稍候约 4~8 秒...";

  try {
    const resp = await fetch("/api/vision_analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        tenant_id: STATE.activeTenantId,
        image_data: STATE.uploadedImageData,
        hint: document.getElementById("pubName").value.trim(),
        api_key: STATE.overrideApiKey,
      }),
    });
    const d = await resp.json();
    if (!resp.ok) {
      badge.textContent = "识图失败";
      obsBox.textContent = d.error || "视觉识别失败，可手动在下方填写商品信息估价。";
      showToast(d.error || "识图失败");
      return;
    }

    // 自动回填识别结果到下方表单，方便用户继续微调！
    const det = d.detected;
    document.getElementById("pubName").value = det.item_name;
    document.getElementById("pubCategory").value = det.category;
    document.getElementById("pubCondition").value = det.condition;
    document.getElementById("pubDuration").value = det.usage_duration;
    if (det.current_new_price) {
      document.getElementById("pubOrigPrice").value = det.current_new_price;
    }

    badge.textContent = `✨ 已识别：${det.item_name}`;
    obsBox.innerHTML = `<strong>AI 视觉鉴定：</strong>${esc(det.visual_observations || "已自动识别商品特征与外观成色。")}`;

    STATE.lastValuation = {
      input: {
        item_name: det.item_name,
        category: det.category,
        condition: det.condition,
        usage_duration: det.usage_duration,
        tags: Array.from(STATE.selectedTags),
      },
      result: d,
    };
    renderValuationShowcase(det.item_name, d);
    refreshMetrics();
    showToast("✨ 图片识别与行情估价完成！");
  } catch (err) {
    badge.textContent = "网络异常";
    obsBox.textContent = "请求超时或网络异常，请重试。";
  } finally {
    btn.disabled = false;
  }
}

/* ---------- Form Options & Text/Multimodal Valuation ---------- */
function populateFormOptions() {
  document.getElementById("pubCategory").innerHTML = STATE.categories
    .map((c) => `<option value="${esc(c.name)}">${esc(c.name)}</option>`)
    .join("");

  document.getElementById("pubCondition").innerHTML = STATE.conditions
    .map((c) => `<option value="${esc(c)}" ${c.startsWith("95新") ? "selected" : ""}>${esc(c)}</option>`)
    .join("");

  document.getElementById("pubDuration").innerHTML = STATE.usageDurations
    .map((u) => `<option value="${esc(u)}" ${u === "6-12个月" ? "selected" : ""}>${esc(u)}</option>`)
    .join("");

  renderTagChips();
  renderMarketCatBar();
}

function renderTagChips() {
  document.getElementById("pubTagChips").innerHTML = STATE.pricingTags
    .map((tag) => {
      const neg = tag.includes("划痕") || tag.includes("暗病");
      const sel = STATE.selectedTags.has(tag) ? "selected" : "";
      return `<button type="button" class="chip-btn ${neg ? "neg" : ""} ${sel}" onclick="toggleTag('${esc(tag)}')">${esc(tag)}</button>`;
    })
    .join("");
}

function toggleTag(tag) {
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
  renderTagChips();
  showToast(`已填入样例：${p.name}`);
}

async function runSmartPublish() {
  const name = document.getElementById("pubName").value.trim();
  if (!name && !STATE.uploadedImageData) {
    showToast("请上传商品照片，或填写商品品牌与型号");
    return;
  }
  const btn = document.getElementById("btnRunPublish");
  const origText = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner"></span> 正在检索 2026 二手市场行情并估价...`;

  try {
    const payload = {
      tenant_id: STATE.activeTenantId,
      item_name: name,
      category: document.getElementById("pubCategory").value,
      condition: document.getElementById("pubCondition").value,
      usage_duration: document.getElementById("pubDuration").value,
      original_price: document.getElementById("pubOrigPrice").value
        ? Number(document.getElementById("pubOrigPrice").value)
        : null,
      tags: Array.from(STATE.selectedTags),
      notes: document.getElementById("pubNotes").value.trim(),
      image_data: STATE.uploadedImageData,
      api_key: STATE.overrideApiKey,
    };

    const resp = await fetch("/api/publish", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const d = await resp.json();
    if (!resp.ok) {
      showToast(d.error || "估价失败");
      return;
    }

    const finalName = d.item_name || name || "校园闲置";
    if (!name && d.item_name) document.getElementById("pubName").value = d.item_name;
    if (d.visual_observations && STATE.uploadedImageData) {
      const obsBox = document.getElementById("visionObsBox");
      obsBox.style.display = "block";
      obsBox.innerHTML = `<strong>AI 视觉鉴定：</strong>${esc(d.visual_observations)}`;
    }

    STATE.lastValuation = { input: { ...payload, item_name: finalName }, result: d };
    renderValuationShowcase(finalName, d);
    refreshMetrics();
    document.getElementById("valuationCard").scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (err) {
    showToast("请求失败，请检查网络连接");
  } finally {
    btn.disabled = false;
    btn.innerHTML = origText;
  }
}

function renderValuationShowcase(itemName, d) {
  const card = document.getElementById("valuationCard");
  card.classList.add("visible");

  const p = d.pricing;
  const a = d.audit;

  document.getElementById("resItemHeading").textContent = itemName || "AI 精准二手行情估价报告";
  document.getElementById("resSubMeta").textContent = `${p.category_normalized} · 耗时 ${d.llm.latency_ms}ms · 成本 ¥${d.llm.cost_cny}`;
  document.getElementById("resPricingSource").textContent = p.pricing_source || "AI 行情估价";

  // Audit Strip
  const strip = document.getElementById("resAuditStrip");
  const isDanger = a.status.includes("拦截");
  const isWarn = a.status.includes("提醒");
  strip.className = `audit-strip ${isDanger ? "danger" : isWarn ? "warn" : "ok"}`;
  const alerts = [...(a.risk_alerts || []), ...(a.privacy_warnings || [])];
  strip.innerHTML = alerts.length
    ? `<strong>${esc(a.status)}：</strong>${alerts.map((x) => esc(x)).join("；")}`
    : `<strong>${esc(a.status)}：</strong>符合当前高校宿舍限电与交易安全规定，无隐私泄露风险。`;

  // Market Stats
  document.getElementById("resCurrentNew").textContent = `¥${p.current_new_price || p.estimated_msrp}`;
  document.getElementById("resMarketRange").textContent = `闲鱼参考：${p.market_range || `¥${p.fast_price}-¥${p.patient_price}`}`;
  document.getElementById("resRetention").textContent = `残值比 ${p.retention_pct}%`;

  // 3 Tiers
  document.getElementById("resFastPrice").textContent = `¥${p.fast_price}`;
  document.getElementById("resRecPrice").textContent = `¥${p.recommend_price}`;
  document.getElementById("resPatPrice").textContent = `¥${p.patient_price}`;

  document.getElementById("resRationale").textContent = p.rationale || "";
  document.getElementById("resBargainTip").textContent = p.bargain_tip ? `💡 挂价建议：${p.bargain_tip}` : "";

  document.getElementById("resFactors").innerHTML = (p.breakdown || [])
    .map(
      (b) => `
      <div class="factor-tile">
        <div class="factor-top">
          <span class="factor-name">${esc(b.label)}</span>
          <span class="factor-impact tabular">${esc(b.value)}</span>
        </div>
        <div class="factor-desc">${esc(b.note || "")}</div>
      </div>`
    )
    .join("");

  document.getElementById("resCopyText").value = d.copy || "";
  document.getElementById("resLlmMeta").textContent = `${d.llm.model}`;
  selectPriceTier("rec", false);
}

function selectPriceTier(tier, toast = true) {
  if (!STATE.lastValuation) return;
  const p = STATE.lastValuation.result.pricing;
  ["tierFast", "tierRec", "tierPat"].forEach((id) => document.getElementById(id).classList.remove("active"));
  if (tier === "fast") {
    document.getElementById("tierFast").classList.add("active");
    document.getElementById("finalListingPrice").value = p.fast_price;
  } else if (tier === "pat") {
    document.getElementById("tierPat").classList.add("active");
    document.getElementById("finalListingPrice").value = p.patient_price;
  } else {
    document.getElementById("tierRec").classList.add("active");
    document.getElementById("finalListingPrice").value = p.recommend_price;
  }
  if (toast) showToast("已选中该档位作为最终上架售价");
}

async function publishToMarketplace() {
  if (!STATE.lastValuation) return;
  const { input, result } = STATE.lastValuation;
  if (result.audit.status.includes("拦截")) {
    showToast("⚠️ 触发本校违禁品/高风险风控拦截，禁止上架集市！");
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
      original_price: result.pricing.current_new_price || result.pricing.estimated_msrp,
      price: finalPrice,
      fast_price: result.pricing.fast_price,
      patient_price: result.pricing.patient_price,
      copy: copyText,
      tags: input.tags || [],
      audit_status: result.audit.status,
      image_data: STATE.uploadedImageData,
    }),
  });
  if (resp.ok) {
    showToast("🎉 已成功上架到本校闲置集市！");
    await loadListings();
    switchView("marketplace");
  }
}

/* ---------- Marketplace ---------- */
function renderMarketCatBar() {
  const cats = ["全部", ...STATE.categories.map((c) => c.name)];
  document.getElementById("marketCatBar").innerHTML = cats
    .map(
      (c) =>
        `<button class="cat-tab ${STATE.activeMarketCat === c ? "active" : ""}" onclick="setMarketCat('${esc(c)}')">${esc(c)}</button>`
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
      <div class="card" style="grid-column:1/-1;text-align:center;padding:56px 24px;">
        <div style="font-size:16px;font-weight:700;margin-bottom:8px;">当前分类下暂无本校在售商品</div>
        <div style="font-size:14px;color:var(--ink-muted);margin-bottom:20px;">上传一张闲置照片，10 秒完成 AI 估价与上架</div>
        <button class="btn btn-primary" onclick="switchView('publish')">去拍照发布</button>
      </div>`;
    return;
  }

  grid.innerHTML = filtered
    .map((item) => {
      const media = item.image_data
        ? `<img src="${item.image_data}" alt="${esc(item.item_name)}" />`
        : `<div style="text-align:center;color:var(--ink-muted);font-size:13px;">
             <div style="font-weight:700;margin-bottom:4px;">${esc(item.category)}</div>
             <div style="font-size:12px;">本校实名认证好物</div>
           </div>`;
      return `
      <article class="product-card" onclick="openListingDetail('${esc(item.id)}')">
        <div class="product-media">
          ${media}
          <span class="product-cond">${esc(item.condition)}</span>
        </div>
        <div class="product-body">
          <div class="product-title">${esc(item.item_name)}</div>
          <div class="product-copy">${esc(item.copy)}</div>
          <div class="product-footer">
            <div>
              <span class="price-big tabular">¥${item.price}</span>
              ${item.original_price ? `<span class="price-strike tabular">¥${item.original_price}</span>` : ""}
            </div>
            <span style="font-size:12px;color:var(--ink-muted);">${esc(item.created_at || "")}</span>
          </div>
        </div>
      </article>`;
    })
    .join("");
}

function openListingDetail(id) {
  const item = STATE.listings.find((x) => x.id === id);
  if (!item) return;
  document.getElementById("listingModalContent").innerHTML = `
    <div class="modal-head">
      <div>
        <div class="section-title">${esc(item.item_name)}</div>
        <div class="section-sub">${esc(item.seller)} · ${esc(item.created_at)}</div>
      </div>
      <button class="icon-circle" onclick="closeModal('listingModal')">✕</button>
    </div>
    ${item.image_data ? `<img src="${item.image_data}" style="width:100%;max-height:280px;object-fit:cover;border-radius:16px;margin-bottom:18px;" />` : ""}
    <div style="display:flex;align-items:baseline;gap:10px;margin-bottom:16px;">
      <span class="price-big tabular" style="font-size:32px;">¥${item.price}</span>
      ${item.original_price ? `<span class="price-strike tabular">参考新品 ¥${item.original_price}</span>` : ""}
      <span class="badge badge-ok" style="margin-left:auto;">${esc(item.audit_status || "合规")}</span>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:18px;">
      <span class="badge badge-accent">${esc(item.category)}</span>
      <span class="badge badge-neutral">${esc(item.condition)}</span>
      ${(item.tags || []).map((t) => `<span class="badge badge-neutral">${esc(t)}</span>`).join("")}
    </div>
    <div style="padding:18px;border-radius:14px;background:var(--surface-muted);font-size:14.5px;line-height:1.75;">
      ${esc(item.copy)}
    </div>
    <div class="modal-foot">
      <button class="btn btn-danger-text btn-sm" onclick="deleteListing('${esc(item.id)}')">下架商品</button>
      <button class="btn btn-outline btn-sm" onclick="closeModal('listingModal');askRagAboutItem('${esc(item.id)}')">查本校合规</button>
      <button class="btn btn-primary btn-sm" onclick="closeModal('listingModal');showToast('已发送校内当面验货意向！')">发起校内交易</button>
    </div>
  `;
  openModal("listingModal");
}

function askRagAboutItem(id) {
  const item = STATE.listings.find((x) => x.id === id);
  if (!item) return;
  const cur = getActiveTenant();
  switchView("rag");
  document.getElementById("ragQuestion").value = `我想买校内挂出的「${item.item_name}」（售价¥${item.price}），在${cur.name}宿舍能正常使用吗？交易时要注意什么防骗细节？`;
  runRagCompare();
}

async function deleteListing(id) {
  await fetch(`/api/listings/${encodeURIComponent(id)}/delete`, { method: "POST" });
  closeModal("listingModal");
  showToast("已下架该商品");
  loadListings();
}

/* ---------- RAG Guide ---------- */
function setRagQuestion(text) {
  document.getElementById("ragQuestion").value = text;
}

function renderRagPane(title, data, featured) {
  const hits = (data.matched_rules || []).length
    ? data.matched_rules
        .map(
          (r) => `
          <div class="citation-card">
            <div style="display:flex;justify-content:space-between;font-weight:700;margin-bottom:4px;">
              <span>${esc(r.source)}</span>
              <span class="tabular" style="color:var(--accent);">相关度 ${Math.round(r.score * 100)}%</span>
            </div>
            <div style="color:var(--ink-secondary);">${esc(r.text)}</div>
          </div>`
        )
        .join("")
    : `<div style="margin-top:12px;font-size:12.5px;color:var(--ink-muted);">${
        data.use_rag ? "未命中高于阈值的本校条款（已触发防幻觉保守拒答）" : "未挂载校规知识库（纯裸模型自由回答）"
      }</div>`;

  return `
    <div class="rag-pane ${featured ? "featured" : ""}">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
        <strong style="font-size:14.5px;">${esc(title)}</strong>
        <span class="badge ${data.use_rag ? "badge-accent" : "badge-warn"} tabular">${data.llm.latency_ms}ms</span>
      </div>
      <div class="rag-answer">${esc(data.answer)}</div>
      <div style="margin-top:14px;font-size:12.5px;font-weight:700;color:var(--ink-muted);">溯源条款依据</div>
      ${hits}
    </div>
  `;
}

async function runRagSingle() {
  const q = document.getElementById("ragQuestion").value.trim();
  if (!q) return;
  const useRag = document.getElementById("ragEnableCheck").checked;
  const area = document.getElementById("ragResultArea");
  area.innerHTML = `<div style="text-align:center;padding:36px;color:var(--ink-muted);"><span class="spinner"></span> 正在检索本校规章并生成回复...</div>`;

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
  area.innerHTML = `<div style="margin-top:22px;">${renderRagPane(
    useRag ? `本校专属 RAG · ${cur.name}` : "无 RAG 裸模型",
    d,
    useRag
  )}</div>`;
  refreshMetrics();
}

async function runRagCompare() {
  const q = document.getElementById("ragQuestion").value.trim();
  if (!q) return;
  const btn = document.getElementById("btnRagCompare");
  btn.disabled = true;
  const area = document.getElementById("ragResultArea");
  area.innerHTML = `<div style="text-align:center;padding:36px;color:var(--ink-muted);"><span class="spinner"></span> 正在同步请求「无 RAG」与「本校专属 RAG」进行双栏对比...</div>`;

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
      <div class="rag-split">
        ${renderRagPane("对照组 · 无 RAG 裸模型", d.no_rag, false)}
        ${renderRagPane(`实验组 · ${cur.name} 专属 RAG`, d.with_rag, true)}
      </div>`;
    refreshMetrics();
  } finally {
    btn.disabled = false;
  }
}

/* ---------- Schools & Rules Admin ---------- */
function renderSchoolAdmin() {
  if (!STATE.tenants.find((t) => t.id === STATE.adminSchoolId) && STATE.tenants.length) {
    STATE.adminSchoolId = STATE.tenants[0].id;
  }
  document.getElementById("schoolAdminList").innerHTML = STATE.tenants
    .map(
      (t) => `
      <button class="school-card-btn ${t.id === STATE.adminSchoolId ? "active" : ""}" onclick="selectAdminSchool('${esc(t.id)}')">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong style="font-size:15px;">${esc(t.name)}</strong>
          ${t.id === STATE.activeTenantId ? `<span class="badge badge-accent">当前</span>` : ""}
        </div>
        <div style="font-size:12.5px;color:var(--ink-muted);margin-top:6px;">
          ${esc(t.domain)} · 限电 ${t.dorm_power_limit_w}W · ${(t.rules || []).length} 条校规
        </div>
      </button>`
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
  document.getElementById("adminRuleCount").textContent = `${rules.length} 条`;
  document.getElementById("adminRulesList").innerHTML = rules.length
    ? rules
        .map(
          (r) => `
          <div class="rule-row">
            <div>
              <div style="font-weight:700;font-size:14px;">${esc(r.source)}</div>
              <div style="font-size:13.5px;color:var(--ink-secondary);margin-top:4px;line-height:1.6;">${esc(r.text)}</div>
            </div>
            <button class="btn btn-danger-text btn-sm" onclick="deleteRuleFromSchool('${esc(r.id)}')">删除</button>
          </div>`
        )
        .join("")
    : `<div style="color:var(--ink-muted);font-size:13.5px;">暂无校规条款</div>`;
}

function selectAdminSchool(tid) {
  STATE.adminSchoolId = tid;
  renderSchoolAdmin();
}

function useAdminSchoolAsActive() {
  onSwitchTenant(STATE.adminSchoolId);
}

async function saveSchoolSettings() {
  const resp = await fetch(`/api/tenants/${encodeURIComponent(STATE.adminSchoolId)}/update`, {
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
    showToast("学校配置已保存");
  }
}

async function addRuleToSchool() {
  const source = document.getElementById("newRuleSource").value.trim();
  const text = document.getElementById("newRuleText").value.trim();
  if (!source || !text) {
    showToast("请填写条款出处与正文");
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
    showToast("新校规已加入知识库并即刻生效");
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
    showToast("已删除该条款");
  }
}

async function deleteSelectedSchool() {
  const cur = STATE.tenants.find((t) => t.id === STATE.adminSchoolId);
  if (!cur || !confirm(`确定要删除高校「${cur.name}」吗？`)) return;
  const resp = await fetch(`/api/tenants/${encodeURIComponent(cur.id)}/delete`, { method: "POST" });
  const d = await resp.json();
  if (resp.ok) {
    STATE.tenants = d.tenants;
    if (STATE.activeTenantId === cur.id) STATE.activeTenantId = STATE.tenants[0].id;
    STATE.adminSchoolId = STATE.tenants[0].id;
    renderTenantUI();
    renderSchoolAdmin();
    loadListings();
    showToast(`已删除「${cur.name}」`);
  }
}

/* ---------- Add School Modal ---------- */
function openAddSchoolModal() {
  ["newSchoolName", "newSchoolDomain", "newSchoolSpots", "newSchoolStyle", "newSchoolFirstRule"].forEach(
    (id) => (document.getElementById(id).value = "")
  );
  document.getElementById("newSchoolPower").value = 600;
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
  if (!name) {
    showToast("请填写学校名称");
    return;
  }
  const firstRule = document.getElementById("newSchoolFirstRule").value.trim();
  const resp = await fetch("/api/tenants", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name,
      domain: document.getElementById("newSchoolDomain").value.trim(),
      dorm_power_limit_w: Number(document.getElementById("newSchoolPower").value || 600),
      campus_spots: document.getElementById("newSchoolSpots").value.trim(),
      style_prompt: document.getElementById("newSchoolStyle").value.trim(),
      rules: firstRule ? [{ source: `《${name}宿舍安全管理规定》核心条款`, text: firstRule }] : [],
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
    showToast(`🎓 已新增「${d.tenant.name}」并自动切换`);
  }
}

/* ---------- API Modal & Analytics ---------- */
function openApiModal() {
  document.getElementById("overrideApiKey").value = STATE.overrideApiKey;
  openModal("apiModal");
}

function saveApiKeyOverride() {
  STATE.overrideApiKey = document.getElementById("overrideApiKey").value.trim();
  updateApiStatus();
  closeModal("apiModal");
  showToast("API 设置已更新");
}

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
  if (logs.length) {
    const maxLat = Math.max(...logs.map((x) => x.latency_ms), 500);
    document.getElementById("latencyBars").innerHTML = logs
      .slice(-18)
      .map((r) => {
        const pct = Math.max(10, Math.round((r.latency_ms / maxLat) * 100));
        return `
        <div class="bar-col" title="${esc(r.module)} · ${r.latency_ms}ms">
          <span class="tabular" style="font-size:11px;color:var(--ink-muted);">${r.latency_ms}</span>
          <div class="bar-stick" style="height:${pct}%"></div>
          <span style="font-size:11px;color:var(--ink-muted);">${esc(r.time.slice(0, 5))}</span>
        </div>`;
      })
      .join("");

    document.getElementById("metricsBody").innerHTML = logs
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
  showToast("已导出 CSV 日志");
}

window.addEventListener("DOMContentLoaded", initApp);
