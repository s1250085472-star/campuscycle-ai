#!/usr/bin/env python3
"""
CampusCycle AI 3.0 — 校园多租户 AI 二手流转平台（多模态识图估价 + 精准二手行情版）
核心能力：
1. 零第三方依赖（纯 Python 3 标准库），支持本地运行与多云端一键部署。
2. 原生多模态图片识物与估价（DeepSeek-V4.1-Flash Vision）：上传/拖拽/粘贴商品实拍图，自动识别品牌型号、目测成色、可见配件与瑕疵，并直接估算当前二手市场成交价。
3. 精准二手行情估价模型：摆脱旧版简单原价打折的失真做法，直接基于当前渠道全新价 + 迭代周期折价 + 闲鱼/转转/校园实测成交行情进行估价，并给出透明因子拆解。
4. 完整多租户高校管理与 RAG 校规知识库 CRUD，支持本地持久化与公开防刷保护。
"""

from __future__ import annotations

import copy
import json
import math
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DATA_FILE = Path(os.environ.get("CAMPUSCYCLE_DATA_FILE", str(BASE_DIR / "campuscycle_data.json")))

PORT = int(os.environ.get("PORT") or os.environ.get("CAMPUSCYCLE_PORT") or "8080")
HOST = os.environ.get("CAMPUSCYCLE_HOST") or ("0.0.0.0" if os.environ.get("PORT") else "127.0.0.1")
DEFAULT_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
# deepseek-flash (DeepSeek-V4.1-Flash) 原生支持 text + image 多模态输入且速度极快
DEFAULT_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-flash")
VISION_MODEL = os.environ.get("DEEPSEEK_VISION_MODEL", "deepseek-flash")
DEFAULT_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")

DAILY_API_LIMIT = int(os.environ.get("CAMPUSCYCLE_DAILY_LIMIT", "200"))
_DAILY_USAGE = {"date": time.strftime("%Y-%m-%d"), "count": 0}

INPUT_PRICE_PER_1M_CNY = 2.0
OUTPUT_PRICE_PER_1M_CNY = 8.0

# =============================================================================
# 1. 多租户高校与集市种子数据（支持本地持久化与动态增删改）
# =============================================================================
DEFAULT_TENANTS: dict[str, dict[str, Any]] = {
    "tech_u": {
        "id": "tech_u",
        "name": "星河理工大学",
        "short_tag": "租户 A",
        "domain": "@xinghe.edu.cn",
        "campus_spots": "南区宿舍楼下 / 东门快递站 / 图书馆一楼",
        "style_prompt": (
            "你是星河理工大学的懂行学长/学姐，说话真诚接地气，熟悉本校交接习惯"
            "（如‘南区宿舍自提’、‘图书馆门口当面验机’、‘不墨迹可小刀’），"
            "文案简短有重点、突出成色细节和性价比，绝不说官话和机械客服语。"
        ),
        "dorm_power_limit_w": 300,
        "builtin": True,
        "rules": [
            {
                "id": "TECH-DORM-01",
                "source": "《星河理工大学学生宿舍安全管理规定》第十二条",
                "text": "学生宿舍严格实行智能限电管理，单间宿舍照明及学习类小电器允许使用，额定功率超过 300W 的电器严禁接入插座；所有电热类发热器具（如电煮锅、热得快、卷发棒、电吹风、小太阳）无论功率大小一律禁止在宿舍内使用。",
            },
            {
                "id": "TECH-DORM-02",
                "source": "《星河理工大学学生宿舍安全管理规定》第十五条",
                "text": "合规护眼台灯（额定功率 ≤ 40W）、笔记本电脑、平板电脑、电动牙刷、USB 迷你桌面小风扇（≤ 15W）允许在宿舍正常使用，需具备 3C 认证标识。",
            },
            {
                "id": "TECH-DORM-03",
                "source": "《星河理工大学校园电动车与代步工具管理办法》第六条",
                "text": "校园内二手自行车、合规新国标电动自行车需凭校园卡完成实名过户登记；严禁将电动车锂电池带入宿舍楼内充电，违者取消住宿资格。",
            },
            {
                "id": "TECH-SAFE-01",
                "source": "《星河理工大学保卫处防诈骗指南（2026版）》第三条",
                "text": "校内二手交易须在平台内完成担保或当面验货交接，严禁点击陌生人发送的站外虚假闲鱼/转转链接、扫码支付保证金或脱离平台提前转账。",
            },
            {
                "id": "TECH-SAFE-02",
                "source": "《星河理工大学校园交易合规清单》第一条",
                "text": "平台严禁发布管制刀具、处方药品、校园卡/门禁卡代办、替课代考、毕业论文代写及无 3C 认证大功率电器。",
            },
        ],
    },
    "arts_u": {
        "id": "arts_u",
        "name": "青禾综合大学",
        "short_tag": "租户 B",
        "domain": "@qinghe.edu.cn",
        "campus_spots": "东苑快递站 / 樱花大道 / 西区食堂门口",
        "style_prompt": (
            "你是青禾综合大学的温柔热心校友，擅长用轻松生活化的校园口吻写二手文案"
            "（如‘退坑回血’、‘东苑快递站门口面交’），语言真诚自然，突出性价比和省心。"
        ),
        "dorm_power_limit_w": 500,
        "builtin": True,
        "rules": [
            {
                "id": "ARTS-DORM-01",
                "source": "《青禾综合大学学生公寓管理条例》第九条",
                "text": "公寓内普通电器单件功率上限为 500W。允许使用 500W 以下合规电吹风（需在公共吹风区或指定插座使用），但严禁使用电煮锅、电磁炉、电烤盘等明火或烹饪类发热电器。",
            },
            {
                "id": "ARTS-DORM-02",
                "source": "《青禾综合大学学生公寓管理条例》第十一条",
                "text": "学习用 LED 台灯（≤ 40W）、加湿器（≤ 50W）、电子词典、蓝牙键盘与电脑显示器均可正常带入宿舍使用。",
            },
            {
                "id": "ARTS-SAFE-01",
                "source": "《青禾综合大学学生处防骗提示》第二条",
                "text": "凡是以‘账号异常需解冻’‘先付定金再看货’‘加 QQ/微信发收款码’为由要求脱离校园平台交易的，均属于高危诈骗话术，请立即中止交易并举报。",
            },
        ],
    },
}

DEFAULT_LISTINGS: list[dict[str, Any]] = [
    {
        "id": "LST-1001",
        "tenant_id": "tech_u",
        "item_name": "MacBook Air M2 16G+512G 午夜色",
        "category": "手机/平板/电脑",
        "condition": "95新（轻微使用）",
        "usage_duration": "1-2年",
        "original_price": 8999,
        "price": 4650,
        "fast_price": 4300,
        "patient_price": 4950,
        "copy": "【95新自用回血】MacBook Air M2 16+512G，电池健康92%，箱说发票全！日常写代码做毕设丝滑续航顶，南区宿舍楼下或图书馆一楼当面验机，爽快送内胆包+扩展坞。",
        "tags": ["发票/购买记录齐全", "原盒包装配件全"],
        "audit_status": "通过（合规）",
        "seller": "计科23级 · 已认证",
        "created_at": "今天 14:20",
        "image_data": "",
        "status": "在售",
    },
    {
        "id": "LST-1002",
        "tenant_id": "tech_u",
        "item_name": "2026 考研英语一历年真题（张剑黄皮书含高分笔记）",
        "category": "教材/考研/考公资料",
        "condition": "95新（轻微使用）",
        "usage_duration": "1-6个月",
        "original_price": 78,
        "price": 26,
        "fast_price": 20,
        "patient_price": 32,
        "copy": "【上岸接力】张剑黄皮书全套无缺页，仅少量铅笔勾画，附带整理好的大小作文模板活页。南区自提或校园跑腿直达寝室，祝接手的同学顺利上岸！",
        "tags": ["含高价值赠品/学霸笔记"],
        "audit_status": "通过（合规）",
        "seller": "自动化22级 · 已认证",
        "created_at": "今天 16:05",
        "image_data": "",
        "status": "在售",
    },
    {
        "id": "LST-1003",
        "tenant_id": "tech_u",
        "item_name": "小米米家护眼台灯 1S 增强版（12W 带 3C）",
        "category": "台灯/宿舍小家电",
        "condition": "9成新（正常痕迹）",
        "usage_duration": "6-12个月",
        "original_price": 179,
        "price": 68,
        "fast_price": 58,
        "patient_price": 78,
        "copy": "【合规宿舍灯】米家 1S 护眼台灯 12W 远低于本校 300W 限电标准，带 3C 认证宿管检查稳过。无频闪可调色温，毕业打包出，东门快递站自提。",
        "tags": ["原盒包装配件全"],
        "audit_status": "通过（合规）",
        "seller": "机械22级 · 已认证",
        "created_at": "昨天 21:40",
        "image_data": "",
        "status": "在售",
    },
    {
        "id": "LST-2001",
        "tenant_id": "arts_u",
        "item_name": "Sony WH-1000XM5 头戴式降噪耳机（铂金银）",
        "category": "摄影/影音/耳机",
        "condition": "99新（几乎无痕）",
        "usage_duration": "1-6个月",
        "original_price": 2199,
        "price": 1350,
        "fast_price": 1220,
        "patient_price": 1480,
        "copy": "【退坑回血】图书馆自习神器 XM5，戴了不到十次耳罩干净无脱皮，原装收纳盒、音频线和电子发票都在！东苑快递站门口面交试听。",
        "tags": ["在保修期内", "发票/购买记录齐全", "原盒包装配件全"],
        "audit_status": "通过（合规）",
        "seller": "新闻24级 · 已认证",
        "created_at": "今天 11:30",
        "image_data": "",
        "status": "在售",
    },
    {
        "id": "LST-2002",
        "tenant_id": "arts_u",
        "item_name": "捷安特 ATX 720 山地自行车（27.5寸 白色）",
        "category": "自行车/电动车/滑板",
        "condition": "9成新（正常痕迹）",
        "usage_duration": "1-2年",
        "original_price": 2198,
        "price": 980,
        "fast_price": 880,
        "patient_price": 1100,
        "copy": "【校园通勤利器】捷安特 ATX 720，变速顺滑刹车灵敏，平时停在车棚保养很好。毕业带不走忍痛割爱，附送车锁+水壶架，樱花大道现场试骑！",
        "tags": ["发票/购买记录齐全", "含高价值赠品/学霸笔记"],
        "audit_status": "通过（合规）",
        "seller": "经管22级 · 已认证",
        "created_at": "昨天 19:15",
        "image_data": "",
        "status": "在售",
    },
]

TENANTS: dict[str, dict[str, Any]] = {}
LISTINGS: list[dict[str, Any]] = []
METRICS_LOG: list[dict[str, Any]] = []


def load_store() -> None:
    global TENANTS, LISTINGS
    if DATA_FILE.exists():
        try:
            saved = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            TENANTS = saved["tenants"] if isinstance(saved.get("tenants"), dict) and saved["tenants"] else copy.deepcopy(DEFAULT_TENANTS)
            LISTINGS = saved["listings"] if isinstance(saved.get("listings"), list) else copy.deepcopy(DEFAULT_LISTINGS)
            for k, v in DEFAULT_TENANTS.items():
                if k not in TENANTS:
                    TENANTS[k] = copy.deepcopy(v)
            return
        except Exception:
            pass
    TENANTS = copy.deepcopy(DEFAULT_TENANTS)
    LISTINGS = copy.deepcopy(DEFAULT_LISTINGS)
    save_store()


def save_store() -> None:
    try:
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(
            json.dumps({"tenants": TENANTS, "listings": LISTINGS}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


load_store()

# =============================================================================
# 2. 轻量级 RAG 混合检索引擎（兼容 eval_rag_benchmark.py）
# =============================================================================
def _tokenize(text: str) -> set[str]:
    text_lower = text.lower()
    words = set(re.findall(r"[a-z0-9]+", text_lower))
    zh_chars = re.findall(r"[\u4e00-\u9fff]", text_lower)
    for i in range(len(zh_chars)):
        words.add(zh_chars[i])
        if i + 1 < len(zh_chars):
            words.add(zh_chars[i] + zh_chars[i + 1])
    return words


def retrieve_rules(tenant_id: str, query: str, top_k: int = 3) -> list[dict[str, Any]]:
    tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
    q_tokens = _tokenize(query)
    if not q_tokens:
        return []
    scored = []
    for rule in tenant.get("rules", []):
        doc_tokens = _tokenize(rule.get("source", "") + " " + rule.get("text", ""))
        overlap = q_tokens & doc_tokens
        if not overlap:
            continue
        weight = sum(2.0 if len(tok) >= 2 else 0.5 for tok in overlap)
        norm = math.sqrt(len(q_tokens) * len(doc_tokens)) or 1.0
        score = round(min(0.99, weight / (norm * 0.65)), 3)
        scored.append({**rule, "score": score})
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


# =============================================================================
# 3. 贴合真实二手市场的兜底物理估价模型 + AI 风控检测
# =============================================================================
CATEGORY_PRICING_PROFILES: dict[str, dict[str, Any]] = {
    "手机/平板/电脑": {
        "base_retention": 0.60,
        "annual_decay": 0.22,
        "floor_ratio": 0.16,
        "spread_fast": 0.90,
        "spread_patient": 1.08,
        "fallback_msrp": 3800,
        "desc": "受新款换代与百亿补贴影响大，需按当前渠道全新价与代数折旧",
    },
    "摄影/影音/耳机": {
        "base_retention": 0.58,
        "annual_decay": 0.16,
        "floor_ratio": 0.20,
        "spread_fast": 0.89,
        "spread_patient": 1.09,
        "fallback_msrp": 1500,
        "desc": "镜头/热门相机保值较强，无线耳机受电池衰减影响明显",
    },
    "外设/数码配件": {
        "base_retention": 0.48,
        "annual_decay": 0.20,
        "floor_ratio": 0.15,
        "spread_fast": 0.85,
        "spread_patient": 1.12,
        "fallback_msrp": 220,
        "desc": "键鼠/显示器/充电配件，拆封后即进入二手折价区间",
    },
    "教材/考研/考公资料": {
        "base_retention": 0.35,
        "annual_decay": 0.20,
        "floor_ratio": 0.12,
        "spread_fast": 0.78,
        "spread_patient": 1.18,
        "fallback_msrp": 55,
        "desc": "时效性强，最新版与优质学霸笔记具备小幅溢价",
    },
    "台灯/宿舍小家电": {
        "base_retention": 0.40,
        "annual_decay": 0.22,
        "floor_ratio": 0.12,
        "spread_fast": 0.82,
        "spread_patient": 1.14,
        "fallback_msrp": 120,
        "desc": "校园供给充足，毕业季折旧快，合规低功率款更好出",
    },
    "自行车/电动车/滑板": {
        "base_retention": 0.52,
        "annual_decay": 0.18,
        "floor_ratio": 0.18,
        "spread_fast": 0.87,
        "spread_patient": 1.12,
        "fallback_msrp": 1100,
        "desc": "品牌车保值稳，电动车电池损耗是核心折价项",
    },
    "乐器/运动/户外装备": {
        "base_retention": 0.54,
        "annual_decay": 0.12,
        "floor_ratio": 0.20,
        "spread_fast": 0.87,
        "spread_patient": 1.12,
        "fallback_msrp": 550,
        "desc": "耐用周期长、折旧相对平缓，品牌球拍/吉他易成交",
    },
    "文创/潮玩/游戏卡带": {
        "base_retention": 0.72,
        "annual_decay": 0.08,
        "floor_ratio": 0.30,
        "spread_fast": 0.91,
        "spread_patient": 1.09,
        "fallback_msrp": 300,
        "desc": "热门 Switch 卡带/乐高流通极强，残值率最高",
    },
    "美妆/服饰/鞋包": {
        "base_retention": 0.36,
        "annual_decay": 0.24,
        "floor_ratio": 0.10,
        "spread_fast": 0.80,
        "spread_patient": 1.15,
        "fallback_msrp": 280,
        "desc": "非标贴身品类，全新未拆与已拆封/穿洗价差悬殊",
    },
    "生活日用/收纳杂物": {
        "base_retention": 0.32,
        "annual_decay": 0.25,
        "floor_ratio": 0.10,
        "spread_fast": 0.78,
        "spread_patient": 1.16,
        "fallback_msrp": 50,
        "desc": "低单价快消品，主打校内自提省运费",
    },
}

LEGACY_CATEGORY_MAP = {
    "教材教辅": "教材/考研/考公资料",
    "台灯小家电": "台灯/宿舍小家电",
    "数码配件": "外设/数码配件",
    "代步工具": "自行车/电动车/滑板",
    "生活日用": "生活日用/收纳杂物",
}

CONDITION_MULTIPLIER: dict[str, tuple[float, str]] = {
    "全新未拆": (1.28, "全新未拆封，接近当前渠道全新价"),
    "99新（几乎无痕）": (1.08, "几乎全新，仅拆封或极少使用"),
    "95新（轻微使用）": (1.00, "成色优秀，仅轻微正常使用痕迹"),
    "九五新": (1.00, "成色优秀，仅轻微正常使用痕迹"),
    "9成新（正常痕迹）": (0.86, "正常使用痕迹，功能完好"),
    "九成新": (0.86, "正常使用痕迹，功能完好"),
    "8成新（明显磨损）": (0.68, "存在明显划痕或使用磨损"),
    "八成新（有使用痕迹）": (0.68, "存在明显划痕或使用磨损"),
    "战损成色（功能正常）": (0.48, "外观磨损较重，按实用价值折价"),
    "伊拉克成色（功能正常）": (0.48, "外观磨损较重，按实用价值折价"),
}

USAGE_YEARS_MAP: dict[str, float] = {
    "未拆封 / 1个月内": 0.08,
    "1-6个月": 0.4,
    "6-12个月": 0.9,
    "1-2年": 1.6,
    "2年以上": 2.8,
}

BRAND_TIERS: list[tuple[str, float, str]] = [
    (r"富士|fujifilm|徕卡|leica|理光|gr3", 1.16, "紧俏影像品牌保值加成 (+16%)"),
    (r"apple|macbook|iphone|ipad|airpods|apple\s*watch|苹果", 1.09, "Apple 生态高流通保值 (+9%)"),
    (r"switch|任天堂|nintendo|ps5|乐高|lego", 1.10, "高流通主机/积木品牌 (+10%)"),
    (r"sony|索尼|佳能|canon|尼康|nikon|大疆|dji|bose", 1.07, "一线影像/声学品牌 (+7%)"),
    (r"捷安特|giant|美利达|merida|崔克|trek|九号|ninebot|小牛|niu", 1.08, "头部代步品牌 (+8%)"),
    (r"华为|huawei|thinkpad|rog|戴森|dyson|hhkb|罗技|logitech|尤尼克斯|yonex|雅马哈|yamaha", 1.05, "高口碑头部品牌 (+5%)"),
]

TAG_ADJUSTMENTS: dict[str, tuple[float, str]] = {
    "在保修期内": (0.05, "官方在保，买家顾虑低 (+5%)"),
    "发票/购买记录齐全": (0.03, "来源清晰可验真 (+3%)"),
    "原盒包装配件全": (0.03, "箱说配件齐全 (+3%)"),
    "含高价值赠品/学霸笔记": (0.06, "附带实用赠品或优质笔记 (+6%)"),
    "有外观划痕/磕碰": (-0.14, "外观磕碰/划痕折价 (-14%)"),
    "电池健康<85%/有小暗病": (-0.20, "电池老化或功能瑕疵折价 (-20%)"),
}

PROHIBITED_PATTERNS = [
    (r"电煮锅|热得快|小太阳|卷发棒|电烤盘|电磁炉", "疑似宿舍违禁发热电器，触发校规拦截"),
    (r"代考|替课|代写论文|假证|校园卡代办", "涉及校规严禁违规服务，已自动拦截"),
    (r"管制刀具|弹簧刀|弓弩", "涉及校园违禁危险物品，已自动拦截"),
    (r"加我微信|加v|站外链接|闲鱼外链|先转定金|扫码解冻", "检测到高危站外引流/诈骗话术"),
]

PRIVACY_PATTERNS = [
    (r"1[3-9]\d{9}", "检测到完整手机号，建议自动脱敏"),
    (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "检测到邮箱地址，建议隐藏"),
    (r"\d{1,2}栋\d{3,4}室?", "检测到具体寝室门牌号，建议仅展示楼栋区域"),
]


def _round_nice_price(val: float) -> int:
    if val <= 5:
        return max(1, round(val))
    if val < 50:
        return round(val)
    if val < 300:
        return int(round(val / 5.0) * 5)
    if val < 2000:
        return int(round(val / 10.0) * 10)
    return int(round(val / 50.0) * 50)


def compute_smart_price(
    tenant_id: str,
    category: str,
    condition: str,
    original_price: float | None,
    item_name: str = "",
    usage_duration: str = "6-12个月",
    tags: list[str] | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """兜底离线物理折旧模型（仅在无 API Key 或解析异常时启用；在线模式下以 DeepSeek 真实二手市场行情为主）。"""
    norm_cat = LEGACY_CATEGORY_MAP.get(category, category)
    profile = CATEGORY_PRICING_PROFILES.get(norm_cat, CATEGORY_PRICING_PROFILES["生活日用/收纳杂物"])
    cond_mult, cond_desc = CONDITION_MULTIPLIER.get(condition, (0.86, "正常使用成色"))
    years = USAGE_YEARS_MAP.get(usage_duration, 0.9)
    tags = tags or []

    has_orig = bool(original_price and original_price > 0)
    anchor_msrp = float(original_price) if has_orig else float(profile["fallback_msrp"])

    base_ret = profile["base_retention"]
    if norm_cat == "美妆/服饰/鞋包":
        base_ret = 0.65 if condition == "全新未拆" else 0.30

    time_factor = math.pow(1.0 - profile["annual_decay"], years)
    if condition == "全新未拆":
        time_factor = max(time_factor, 0.90)

    combined_text = f"{item_name} {notes}"
    brand_mult = 1.0
    brand_reason = "常规品牌"
    for pattern, mult, reason in BRAND_TIERS:
        if re.search(pattern, combined_text, re.I):
            brand_mult = mult
            brand_reason = reason
            break

    tag_delta = 0.0
    breakdown: list[dict[str, str]] = [
        {"label": f"品类基准（{norm_cat}）", "value": f"{round(base_ret * 100)}%", "note": profile["desc"]},
        {"label": f"成色系数（{condition}）", "value": f"×{cond_mult:.2f}", "note": cond_desc},
        {"label": f"使用时长衰减（{usage_duration}）", "value": f"×{time_factor:.2f}", "note": f"年化折旧约 {round(profile['annual_decay']*100)}%"},
        {"label": "品牌流通度", "value": f"×{brand_mult:.2f}", "note": brand_reason},
    ]
    for t in tags:
        if t in TAG_ADJUSTMENTS:
            d, desc = TAG_ADJUSTMENTS[t]
            tag_delta += d
            breakdown.append({"label": t, "value": f"{'+' if d > 0 else ''}{round(d*100)}%", "note": desc})

    raw_ratio = base_ret * cond_mult * time_factor * brand_mult * (1.0 + tag_delta)
    max_ratio = 0.90 if condition == "全新未拆" else 0.78
    final_ratio = max(profile["floor_ratio"], min(max_ratio, raw_ratio))

    rec_raw = anchor_msrp * final_ratio
    rec_price = _round_nice_price(rec_raw)
    fast_price = _round_nice_price(rec_raw * profile["spread_fast"])
    patient_price = _round_nice_price(rec_raw * profile["spread_patient"])

    if has_orig:
        cap = max(1, int(anchor_msrp * 0.94)) if anchor_msrp >= 10 else max(1, int(anchor_msrp))
        rec_price = min(rec_price, cap)
        patient_price = min(max(patient_price, rec_price + (1 if rec_price < 50 else 5)), cap)
        fast_price = min(fast_price, max(1, rec_price - (1 if rec_price < 50 else 5)))
    else:
        fast_price = max(1, min(fast_price, rec_price - 1))
        patient_price = max(patient_price, rec_price + 1)

    return {
        "fast_price": fast_price,
        "recommend_price": rec_price,
        "patient_price": patient_price,
        "current_new_price": round(anchor_msrp),
        "estimated_msrp": round(anchor_msrp),
        "market_range": f"¥{fast_price} - ¥{patient_price}",
        "has_original_price": has_orig,
        "retention_pct": round((rec_price / max(anchor_msrp, 1)) * 100, 1),
        "category_normalized": norm_cat,
        "pricing_source": "离线品类折旧模型",
        "rationale": f"基于「{norm_cat}」折旧曲线与{condition}/{usage_duration}综合估算（配置 DeepSeek API Key 可实时按闲鱼/渠道市场行情精准估价）。",
        "bargain_tip": "建议按推荐价略高 5% 挂出，给同校同学预留小刀空间。",
        "breakdown": breakdown,
    }


def run_risk_audit(text: str, tenant_id: str) -> dict[str, Any]:
    tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
    alerts: list[str] = []
    privacy_warnings: list[str] = []
    for pattern, msg in PROHIBITED_PATTERNS:
        if re.search(pattern, text, re.I):
            alerts.append(msg)
    watt_match = re.search(r"(\d{2,4})\s*[wW瓦]", text)
    if watt_match:
        watts = int(watt_match.group(1))
        limit = int(tenant.get("dorm_power_limit_w", 300))
        if watts > limit:
            alerts.append(f"检测到标称功率 {watts}W，超过{tenant['name']}宿舍限电标准（{limit}W）")
    for pattern, msg in PRIVACY_PATTERNS:
        if re.search(pattern, text):
            privacy_warnings.append(msg)
    status = "拦截（高风险）" if alerts else ("提醒（需隐私脱敏）" if privacy_warnings else "通过（合规）")
    return {
        "status": status,
        "risk_alerts": alerts,
        "privacy_warnings": privacy_warnings,
    }


# =============================================================================
# 4. DeepSeek 多模态（文本 + 图片）调用封装
# =============================================================================
def _check_daily_quota(using_server_key: bool) -> bool:
    if not using_server_key or DAILY_API_LIMIT <= 0:
        return True
    today = time.strftime("%Y-%m-%d")
    if _DAILY_USAGE["date"] != today:
        _DAILY_USAGE["date"] = today
        _DAILY_USAGE["count"] = 0
    if _DAILY_USAGE["count"] >= DAILY_API_LIMIT:
        return False
    _DAILY_USAGE["count"] += 1
    return True


def call_deepseek(
    system_prompt: str,
    user_prompt: str,
    api_key: str = "",
    base_url: str = "",
    model: str = "",
    max_tokens: int = 1600,
    temperature: float = 0.4,
    image_data: str = "",
    reasoning_effort: str = "low",
) -> dict[str, Any]:
    resolved_key = (api_key or DEFAULT_API_KEY).strip()
    resolved_url = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
    has_image = bool(image_data and image_data.startswith("data:image/"))
    resolved_model = (model or (VISION_MODEL if has_image else DEFAULT_MODEL)).strip()
    using_server_key = (not api_key.strip()) and bool(DEFAULT_API_KEY.strip())

    t0 = time.perf_counter()
    if resolved_key and not _check_daily_quota(using_server_key):
        resolved_key = ""

    if not resolved_key:
        time.sleep(0.25)
        latency_ms = round((time.perf_counter() - t0) * 1000)
        return {
            "mode": "demo_mock",
            "model": f"{resolved_model} (离线演示模式)",
            "content": "",
            "prompt_tokens": 180,
            "completion_tokens": 140,
            "cost_cny": 0.00148,
            "latency_ms": latency_ms,
        }

    user_content: Any
    if has_image:
        user_content = [
            {"type": "text", "text": user_prompt},
            {"type": "image_url", "image_url": {"url": image_data}},
        ]
    else:
        user_content = user_prompt

    req_body: dict[str, Any] = {
        "model": resolved_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    # DeepSeek-V4.1-Flash / Pro 支持 reasoning_effort，设为 low 可兼顾高准确与秒级响应
    if "flash" in resolved_model or "v4" in resolved_model:
        req_body["reasoning_effort"] = reasoning_effort

    endpoint = f"{resolved_url}/chat/completions"
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(req_body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {resolved_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        latency_ms = round((time.perf_counter() - t0) * 1000)
        usage = data.get("usage", {})
        p_tok = int(usage.get("prompt_tokens", 200))
        c_tok = int(usage.get("completion_tokens", 150))
        cost = round(
            (p_tok / 1_000_000) * INPUT_PRICE_PER_1M_CNY
            + (c_tok / 1_000_000) * OUTPUT_PRICE_PER_1M_CNY,
            6,
        )
        msg = data["choices"][0]["message"]
        content = (msg.get("content") or "").strip()
        return {
            "mode": "live_api",
            "model": resolved_model,
            "content": content,
            "prompt_tokens": p_tok,
            "completion_tokens": c_tok,
            "cost_cny": cost,
            "latency_ms": latency_ms,
        }
    except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError) as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000)
        return {
            "mode": "error",
            "model": resolved_model,
            "content": f"[API 调用失败：{exc}]",
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "cost_cny": 0.0,
            "latency_ms": latency_ms,
        }


def _extract_json_block(text: str) -> dict[str, Any] | None:
    cleaned = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.S)
    candidate = m.group(1) if m else cleaned
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        obj = json.loads(candidate[start : end + 1])
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


def finalize_ai_pricing(
    fallback_pricing: dict[str, Any],
    llm_json: dict[str, Any],
    original_price: float | None,
    used_vision: bool = False,
) -> dict[str, Any]:
    """完全尊重 DeepSeek 基于 2026 真实二手市场的独立估价结果，只做基础数学一致性校验，绝不被旧公式拉偏！"""
    merged = copy.deepcopy(fallback_pricing)
    try:
        ai_rec = float(llm_json.get("recommend_price", 0))
        ai_fast = float(llm_json.get("fast_price", 0))
        ai_pat = float(llm_json.get("patient_price", 0))
        ai_new = float(llm_json.get("current_new_price") or llm_json.get("estimated_msrp") or 0)
    except (TypeError, ValueError):
        return merged

    if ai_rec <= 0:
        return merged

    has_orig = bool(original_price and original_price > 0)
    # 展示的参考新品价：优先展示 AI 识别的当前渠道全新价，若未给则用用户填入原价
    ref_new = ai_new if ai_new > 0 else (float(original_price) if has_orig else fallback_pricing["estimated_msrp"])

    # 护栏：常规二手价不应高于参考新品价（除非明确标注稀缺溢价品，最多放宽至 1.05）
    if has_orig and ai_rec > original_price * 1.02:
        ai_rec = original_price * 0.92
    if ai_fast <= 0 or ai_fast >= ai_rec:
        ai_fast = ai_rec * 0.88
    if ai_pat <= ai_rec:
        ai_pat = ai_rec * 1.10
    if has_orig and ai_pat > original_price * 1.02:
        ai_pat = original_price * 0.96

    rec_i = _round_nice_price(ai_rec)
    step = 1 if rec_i < 40 else (5 if rec_i < 300 else 10)
    fast_i = max(1, min(rec_i - step, _round_nice_price(ai_fast))) if rec_i > step else max(1, rec_i - 1)
    pat_i = max(rec_i + step, _round_nice_price(ai_pat))

    merged["fast_price"] = fast_i
    merged["recommend_price"] = rec_i
    merged["patient_price"] = pat_i
    merged["current_new_price"] = round(ref_new)
    merged["estimated_msrp"] = round(float(original_price) if has_orig else ref_new)
    merged["market_range"] = str(llm_json.get("market_range") or f"¥{fast_i} - ¥{pat_i}").strip()
    base_denom = float(original_price) if has_orig else max(ref_new, 1.0)
    merged["retention_pct"] = round((rec_i / max(base_denom, 1.0)) * 100, 1)
    merged["pricing_source"] = "DeepSeek 视觉实拍 + 闲鱼行情估价" if used_vision else "DeepSeek 真实二手行情估价"

    if llm_json.get("rationale"):
        merged["rationale"] = str(llm_json["rationale"]).strip()
    if llm_json.get("bargain_tip"):
        merged["bargain_tip"] = str(llm_json["bargain_tip"]).strip()
    if isinstance(llm_json.get("market_factors"), list) and llm_json["market_factors"]:
        factors = []
        for item in llm_json["market_factors"][:5]:
            if isinstance(item, dict) and item.get("label"):
                factors.append(
                    {
                        "label": str(item.get("label")),
                        "value": str(item.get("impact", "参考")),
                        "note": str(item.get("detail", "")),
                    }
                )
        if factors:
            merged["breakdown"] = factors
    return merged


def build_mock_copy(tenant_id: str, item_name: str, category: str, condition: str, price_info: dict[str, Any]) -> str:
    tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
    spots = tenant.get("campus_spots", "校内快递站或宿舍楼下")
    return (
        f"【{condition}诚心出】{item_name}！\n"
        f"自用爱惜功能正常，参考当前行情定价 ¥{price_info['recommend_price']}，"
        f"支持在 {spots} 当面验货交易，同校同学爽快可小刀！"
    )


def build_mock_rag_answer(tenant_id: str, question: str, use_rag: bool, matched_rules: list[dict[str, Any]]) -> str:
    tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
    if not use_rag:
        return (
            "（未开启校规 RAG 的通用模型回答示例）一般来说，大部分大学宿舍对小家电都有一定功率限制，"
            "通常在 500W 到 1000W 左右，普通台灯和小功率电器一般可以带进宿舍使用。具体建议你再问一下宿管。"
        )
    if not matched_rules:
        return (
            f"【{tenant['name']}校规导购】当前本校知识库暂未检索到与“{question}”直接对应的明确条款。"
            "为避免误导，建议咨询宿管阿姨或查阅校保卫处最新通知。"
        )
    top = matched_rules[0]
    watt_match = re.search(r"(\d{2,4})\s*[wW瓦]", question)
    limit = int(tenant.get("dorm_power_limit_w", 300))
    if re.search(r"煮锅|热得快|小太阳|卷发棒|电磁炉|烤盘", question):
        verdict = "❌ 不建议购买带入宿舍：属于明确禁止的发热/烹饪类违禁电器。"
    elif watt_match and int(watt_match.group(1)) > limit:
        verdict = f"❌ 不合规：该商品功率 {watt_match.group(1)}W，已超过{tenant['name']}宿舍限电上限（{limit}W）。"
    elif re.search(r"微信|外链|定金|扫码|骗", question):
        verdict = "⚠️ 高危防骗预警：请勿脱离校园平台转账或点击外部链接，建议直接使用校内担保+同校当面验货。"
    else:
        verdict = f"✅ 符合本校规定：满足{tenant['name']}宿舍安全使用要求（限电标准 {limit}W）。"
    return f"{verdict}\n\n📌 引用依据（{top['source']}）：\n“{top['text']}”"


def _run_rag_query(tenant: dict[str, Any], question: str, use_rag: bool, api_key: str) -> dict[str, Any]:
    tenant_id = tenant["id"]
    matched = retrieve_rules(tenant_id, question, top_k=3) if use_rag else []
    if use_rag:
        matched_filtered = [r for r in matched if r["score"] >= 0.16]
        context = "\n".join(f"[{r['source']}] {r['text']}" for r in matched_filtered) or "（本校知识库暂未收录相关条款）"
        sys_prompt = (
            f"你是{tenant['name']}的校友级二手导购助手（本校宿舍限电标准：{tenant.get('dorm_power_limit_w', 300)}W）。"
            f"你必须严格依据以下本校官方规定作答，明确给出「合规/禁止/防骗」结论并准确引用条款出处；"
            f"若规定中未提及，请诚实说明暂未收录，绝不编造：\n{context}"
        )
        matched = matched_filtered
    else:
        sys_prompt = "你是一个通用二手交易助手，请直接简洁回答买家的问题。"

    llm = call_deepseek(sys_prompt, question, api_key=api_key, max_tokens=1000, temperature=0.3)
    answer = (
        llm["content"]
        if llm["mode"] in ("live_api", "error")
        else build_mock_rag_answer(tenant_id, question, use_rag, matched)
    )
    METRICS_LOG.append(
        {
            "time": time.strftime("%H:%M:%S"),
            "tenant_name": tenant["name"],
            "module": "校友级RAG导购",
            "mode_label": f"{llm['mode']} / RAG={'ON' if use_rag else 'OFF'}",
            "latency_ms": llm["latency_ms"],
            "prompt_tokens": llm["prompt_tokens"],
            "completion_tokens": llm["completion_tokens"],
            "cost_cny": llm["cost_cny"],
        }
    )
    return {"answer": answer, "use_rag": use_rag, "matched_rules": matched, "llm": llm}


# =============================================================================
# 5. HTTP 服务与全功能 REST API 路由
# =============================================================================
MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".json": "application/json; charset=utf-8",
}

VALID_CATEGORIES = list(CATEGORY_PRICING_PROFILES.keys())
VALID_CONDITIONS = [
    "全新未拆",
    "99新（几乎无痕）",
    "95新（轻微使用）",
    "9成新（正常痕迹）",
    "8成新（明显磨损）",
    "战损成色（功能正常）",
]


class CampusCycleHandler(BaseHTTPRequestHandler):
    def _send_json(self, data: Any, status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, file_path: Path) -> None:
        if not file_path.exists() or not file_path.is_file():
            self._send_json({"error": "Asset not found"}, status=404)
            return
        raw = file_path.read_bytes()
        ctype = MIME_TYPES.get(file_path.suffix.lower(), "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(raw)

    def _read_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return {}

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            self._send_file(STATIC_DIR / "index.html")
        elif path == "/healthz":
            self._send_json({"status": "ok", "tenants": len(TENANTS), "listings": len(LISTINGS), "vision": True})
        elif path.startswith("/static/"):
            rel = path[len("/static/") :]
            safe = (STATIC_DIR / rel).resolve()
            if str(safe).startswith(str(STATIC_DIR.resolve())):
                self._send_file(safe)
            else:
                self._send_json({"error": "Forbidden"}, status=403)
        elif path == "/api/bootstrap":
            self._send_json(
                {
                    "tenants": list(TENANTS.values()),
                    "categories": [{"name": k, "desc": v["desc"]} for k, v in CATEGORY_PRICING_PROFILES.items()],
                    "conditions": VALID_CONDITIONS,
                    "usage_durations": list(USAGE_YEARS_MAP.keys()),
                    "pricing_tags": list(TAG_ADJUSTMENTS.keys()),
                    "api_configured": bool(DEFAULT_API_KEY),
                    "model_name": DEFAULT_MODEL,
                    "vision_enabled": True,
                }
            )
        elif path == "/api/tenants":
            self._send_json({"tenants": list(TENANTS.values())})
        elif path == "/api/listings":
            tid = qs.get("tenant_id", [""])[0]
            cat = qs.get("category", [""])[0]
            q = qs.get("q", [""])[0].strip().lower()
            items = LISTINGS
            if tid:
                items = [x for x in items if x.get("tenant_id") == tid]
            if cat and cat != "全部":
                items = [x for x in items if x.get("category") == cat]
            if q:
                items = [
                    x
                    for x in items
                    if q in x.get("item_name", "").lower() or q in x.get("copy", "").lower()
                ]
            self._send_json({"listings": items})
        elif path == "/api/metrics":
            count = len(METRICS_LOG)
            avg_lat = round(sum(x["latency_ms"] for x in METRICS_LOG) / count) if count else 0
            avg_cost = round(sum(x["cost_cny"] for x in METRICS_LOG) / count, 6) if count else 0.0
            speedup = round(300_000 / max(avg_lat, 1), 1) if count else 0.0
            total_tokens = sum(x["prompt_tokens"] + x["completion_tokens"] for x in METRICS_LOG)
            self._send_json(
                {
                    "summary": {
                        "count": count,
                        "avg_latency_ms": avg_lat,
                        "avg_cost_cny": avg_cost,
                        "speedup_x": speedup,
                        "total_tokens": total_tokens,
                    },
                    "logs": METRICS_LOG[-30:],
                }
            )
        else:
            self._send_json({"error": "Not Found"}, status=404)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self._read_body()
        api_key = str(body.get("api_key", "")).strip()

        # 1. 多租户学校管理 API
        if path == "/api/tenants":
            name = str(body.get("name", "")).strip()
            if not name:
                self._send_json({"error": "学校名称不能为空"}, status=400)
                return
            tid = re.sub(r"[^a-zA-Z0-9_-]", "", str(body.get("id", "")).strip()) or f"school_{uuid.uuid4().hex[:6]}"
            if tid in TENANTS:
                tid = f"{tid}_{uuid.uuid4().hex[:4]}"
            domain = str(body.get("domain", "")).strip() or f"@{tid}.edu.cn"
            if not domain.startswith("@"):
                domain = "@" + domain
            power_limit = int(body.get("dorm_power_limit_w") or 500)
            spots = str(body.get("campus_spots", "")).strip() or "校内快递站 / 宿舍楼下 / 图书馆门口"
            style_prompt = str(body.get("style_prompt", "")).strip() or (
                f"你是{name}的校友二手小助手，风格真诚接地气，熟悉校内交接点（{spots}），突出成色与性价比。"
            )
            custom_rules = body.get("rules") if isinstance(body.get("rules"), list) else []
            rules = []
            for idx, r in enumerate(custom_rules, start=1):
                if isinstance(r, dict) and str(r.get("text", "")).strip():
                    rules.append(
                        {
                            "id": f"{tid.upper()}-R{idx:02d}",
                            "source": str(r.get("source", "")).strip() or f"《{name}校园管理规定》第{idx}条",
                            "text": str(r.get("text", "")).strip(),
                        }
                    )
            if not rules:
                rules = [
                    {
                        "id": f"{tid.upper()}-DORM-01",
                        "source": f"《{name}学生宿舍安全管理规定》第一条",
                        "text": f"本校宿舍单件电器功率上限为 {power_limit}W，严禁使用电煮锅、热得快、小太阳、电磁炉等违规大功率发热电器。",
                    },
                    {
                        "id": f"{tid.upper()}-SAFE-01",
                        "source": f"《{name}保卫处校园交易防骗提示》第一条",
                        "text": "校内二手交易请通过本校实名认证平台沟通或当面验货交接，切勿轻信站外链接、提前缴纳保证金或账号解冻诈骗话术。",
                    },
                ]
            new_tenant = {
                "id": tid,
                "name": name,
                "short_tag": "自定义高校",
                "domain": domain,
                "campus_spots": spots,
                "style_prompt": style_prompt,
                "dorm_power_limit_w": power_limit,
                "builtin": False,
                "rules": rules,
            }
            TENANTS[tid] = new_tenant
            save_store()
            self._send_json({"tenant": new_tenant, "tenants": list(TENANTS.values())}, status=201)
            return

        if path.startswith("/api/tenants/") and path.endswith("/rules"):
            tid = path.split("/")[3]
            if tid not in TENANTS:
                self._send_json({"error": "学校不存在"}, status=404)
                return
            source = str(body.get("source", "")).strip()
            text = str(body.get("text", "")).strip()
            if not source or not text:
                self._send_json({"error": "条款出处与内容均不能为空"}, status=400)
                return
            rule = {"id": f"{tid.upper()}-{uuid.uuid4().hex[:4].upper()}", "source": source, "text": text}
            TENANTS[tid].setdefault("rules", []).append(rule)
            save_store()
            self._send_json({"rule": rule, "tenant": TENANTS[tid]}, status=201)
            return

        if path.startswith("/api/tenants/") and path.endswith("/update"):
            tid = path.split("/")[3]
            if tid not in TENANTS:
                self._send_json({"error": "学校不存在"}, status=404)
                return
            t = TENANTS[tid]
            if body.get("name"):
                t["name"] = str(body["name"]).strip()
            if body.get("domain"):
                dom = str(body["domain"]).strip()
                t["domain"] = dom if dom.startswith("@") else "@" + dom
            if body.get("dorm_power_limit_w"):
                t["dorm_power_limit_w"] = int(body["dorm_power_limit_w"])
            if "campus_spots" in body:
                t["campus_spots"] = str(body["campus_spots"]).strip()
            if "style_prompt" in body and str(body["style_prompt"]).strip():
                t["style_prompt"] = str(body["style_prompt"]).strip()
            save_store()
            self._send_json({"tenant": t, "tenants": list(TENANTS.values())})
            return

        if path.startswith("/api/tenants/") and path.endswith("/delete"):
            tid = path.split("/")[3]
            if tid not in TENANTS:
                self._send_json({"error": "学校不存在"}, status=404)
                return
            if len(TENANTS) <= 1:
                self._send_json({"error": "至少需保留一所高校租户"}, status=400)
                return
            del TENANTS[tid]
            save_store()
            self._send_json({"deleted": tid, "tenants": list(TENANTS.values())})
            return

        if path.startswith("/api/tenants/") and "/rules/" in path and path.endswith("/delete"):
            parts = path.split("/")
            tid, rid = parts[3], parts[5]
            if tid not in TENANTS:
                self._send_json({"error": "学校不存在"}, status=404)
                return
            TENANTS[tid]["rules"] = [r for r in TENANTS[tid].get("rules", []) if r.get("id") != rid]
            save_store()
            self._send_json({"tenant": TENANTS[tid]})
            return

        # 2. 校园集市商品管理
        if path == "/api/listings":
            tid = str(body.get("tenant_id", "tech_u"))
            if tid not in TENANTS:
                tid = next(iter(TENANTS.keys()))
            item = {
                "id": f"LST-{uuid.uuid4().hex[:6].upper()}",
                "tenant_id": tid,
                "item_name": str(body.get("item_name", "")).strip() or "校园闲置好物",
                "category": str(body.get("category", "生活日用/收纳杂物")),
                "condition": str(body.get("condition", "95新（轻微使用）")),
                "usage_duration": str(body.get("usage_duration", "6-12个月")),
                "original_price": float(body.get("original_price") or 0),
                "price": int(round(float(body.get("price") or 0))),
                "fast_price": int(round(float(body.get("fast_price") or 0))),
                "patient_price": int(round(float(body.get("patient_price") or 0))),
                "copy": str(body.get("copy", "")).strip(),
                "tags": body.get("tags") if isinstance(body.get("tags"), list) else [],
                "audit_status": str(body.get("audit_status", "通过（合规）")),
                "seller": str(body.get("seller", "")).strip() or f"{TENANTS[tid]['name']}实名校友",
                "created_at": time.strftime("今天 %H:%M"),
                "image_data": str(body.get("image_data", ""))[:1_500_000],
                "status": "在售",
            }
            LISTINGS.insert(0, item)
            save_store()
            self._send_json({"listing": item}, status=201)
            return

        if path.startswith("/api/listings/") and path.endswith("/delete"):
            lid = path.split("/")[3]
            LISTINGS[:] = [x for x in LISTINGS if x.get("id") != lid]
            save_store()
            self._send_json({"deleted": lid})
            return

        # 3. 拍照/传图 AI 识物 + 一键估价 (/api/vision_analyze)
        if path == "/api/vision_analyze":
            tenant_id = str(body.get("tenant_id", "tech_u"))
            tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
            image_data = str(body.get("image_data", "")).strip()
            user_hint = str(body.get("hint", "")).strip()

            if not image_data.startswith("data:image/"):
                self._send_json({"error": "请上传有效的商品图片"}, status=400)
                return

            system_prompt = (
                "你是一位极其精通 2026 年中国二手市场（闲鱼、转转、拍拍、爱回收、高校二手墙）真实成交价的视觉鉴定与估价专家。"
                f"当前服务高校：{tenant['name']}（宿舍限电 {tenant.get('dorm_power_limit_w', 300)}W），文案人设：{tenant['style_prompt']}。\n"
                "请你仔细观察用户上传的商品实拍图，精准识别具体品牌、型号、外观新旧程度、可见瑕疵/配件/功率标识，并按【2026 年中国闲鱼真实成交行情】给出客观、不虚高的二手估价！\n"
                "关键估价纪律（非常重要）：\n"
                "1. 绝不要用历史发售价简单乘以 70%~80%！请先评估该型号【当前全新电商百亿补贴/渠道到手价】，再按当前闲鱼真实成交价区间定价。\n"
                "2. 老款数码产品（如前几代 MacBook/iPhone/耳机/相机）必须充分计入换代贬值；普通小家电/教材/日用品二手价通常在全新价的 25%~45%；热门 Switch 卡带/新款 Apple/紧俏相机则保值较高。\n"
                "3. 必须严格输出合法 JSON，不要输出任何额外解释文本。"
            )
            user_prompt = (
                f"请鉴定这张商品实拍图并完成估价（用户补充线索：{user_hint or '无，请完全凭图片识别'}）。\n"
                f"可选分类仅限：{', '.join(VALID_CATEGORIES)}\n"
                f"可选成色仅限：{', '.join(VALID_CONDITIONS)}\n"
                f"校内常见交接点：{tenant.get('campus_spots', '校内当面交易')}\n\n"
                "严格返回如下 JSON：\n"
                "{\n"
                '  "item_name": "识别出的具体品牌+型号/商品全称",\n'
                '  "category": "从上面可选分类中精准选一个",\n'
                '  "condition": "从上面可选成色中根据图片目测选一个",\n'
                '  "usage_duration": "推测使用时长，从 未拆封 / 1个月内, 1-6个月, 6-12个月, 1-2年, 2年以上 中选一个",\n'
                '  "visual_observations": "简明描述你在图中看到的细节：外观成色、型号特征、配件、是否有划痕/包装/功率标注等",\n'
                '  "detected_power_w": 0,\n'
                '  "current_new_price": 数字(当前全新渠道到手价元),\n'
                '  "fast_price": 数字(闲鱼/校内极速秒出价元),\n'
                '  "recommend_price": 数字(最合理的真实成交推荐价元),\n'
                '  "patient_price": 数字(佛系挂价元),\n'
                '  "market_range": "例如 ¥320 - ¥380（2026 闲鱼实测成交区间）",\n'
                '  "rationale": "一句大白话点明为什么值这个价（对比当前全新价与闲鱼均价）",\n'
                '  "bargain_tip": "一句实用挂价/验货建议",\n'
                '  "market_factors": [\n'
                '    {"label": "当前全新渠道价", "impact": "¥xxxx", "detail": "说明当前电商/补贴全新行情"},\n'
                '    {"label": "图测外观与成色", "impact": "目测xx新", "detail": "结合照片细节说明"},\n'
                '    {"label": "闲鱼真实成交定位", "impact": "¥xxx-¥xxx", "detail": "说明同类二手供需与保值情况"}\n'
                '  ],\n'
                '  "copy": "70-100字真诚自然的本校二手发布文案"\n'
                "}"
            )

            llm = call_deepseek(
                system_prompt,
                user_prompt,
                api_key=api_key,
                model=VISION_MODEL,
                max_tokens=1800,
                temperature=0.35,
                image_data=image_data,
                reasoning_effort="low",
            )

            if llm["mode"] != "live_api":
                self._send_json(
                    {
                        "error": llm["content"] or "当前处于离线演示模式，无法调用视觉大模型识别图片，请配置 DeepSeek API Key。",
                        "llm": llm,
                    },
                    status=400 if llm["mode"] == "demo_mock" else 502,
                )
                return

            parsed_json = _extract_json_block(llm["content"])
            if not parsed_json:
                self._send_json({"error": "AI 识图结果解析失败，请换一张清晰图片重试", "raw": llm["content"]}, status=502)
                return

            det_name = str(parsed_json.get("item_name") or "未识别商品").strip()
            det_cat = str(parsed_json.get("category") or "生活日用/收纳杂物").strip()
            if det_cat not in VALID_CATEGORIES:
                det_cat = "生活日用/收纳杂物"
            det_cond = str(parsed_json.get("condition") or "9成新（正常痕迹）").strip()
            if det_cond not in VALID_CONDITIONS:
                det_cond = "9成新（正常痕迹）"
            det_dur = str(parsed_json.get("usage_duration") or "6-12个月").strip()
            if det_dur not in USAGE_YEARS_MAP:
                det_dur = "6-12个月"
            visual_obs = str(parsed_json.get("visual_observations") or "").strip()
            det_power = parsed_json.get("detected_power_w") or 0

            fallback = compute_smart_price(
                tenant_id=tenant["id"],
                category=det_cat,
                condition=det_cond,
                original_price=parsed_json.get("current_new_price"),
                item_name=det_name,
                usage_duration=det_dur,
                notes=visual_obs,
            )
            pricing = finalize_ai_pricing(fallback, parsed_json, None, used_vision=True)

            audit_text = f"{det_name} {visual_obs} {user_hint}"
            if isinstance(det_power, (int, float)) and det_power > 0:
                audit_text += f" {int(det_power)}W"
            audit = run_risk_audit(audit_text, tenant["id"])
            copy_text = str(parsed_json.get("copy") or "").strip() or build_mock_copy(
                tenant["id"], det_name, det_cat, det_cond, pricing
            )

            METRICS_LOG.append(
                {
                    "time": time.strftime("%H:%M:%S"),
                    "tenant_name": tenant["name"],
                    "module": "拍照AI识图+行情估价",
                    "mode_label": f"{llm['mode']} / Vision",
                    "latency_ms": llm["latency_ms"],
                    "prompt_tokens": llm["prompt_tokens"],
                    "completion_tokens": llm["completion_tokens"],
                    "cost_cny": llm["cost_cny"],
                }
            )
            self._send_json(
                {
                    "detected": {
                        "item_name": det_name,
                        "category": det_cat,
                        "condition": det_cond,
                        "usage_duration": det_dur,
                        "visual_observations": visual_obs,
                        "current_new_price": pricing["current_new_price"],
                    },
                    "pricing": pricing,
                    "audit": audit,
                    "copy": copy_text,
                    "llm": llm,
                }
            )
            return

        # 4. 智能发布 + 图文联合精准行情估价 + 风控审核 (/api/publish)
        if path == "/api/publish":
            tenant_id = str(body.get("tenant_id", "tech_u"))
            tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
            item_name = str(body.get("item_name", "")).strip()
            category = str(body.get("category", "生活日用/收纳杂物"))
            condition = str(body.get("condition", "95新（轻微使用）"))
            usage_duration = str(body.get("usage_duration", "6-12个月"))
            orig_price_raw = body.get("original_price")
            orig_price = float(orig_price_raw) if orig_price_raw not in (None, "", 0, "0") else None
            tags = body.get("tags") if isinstance(body.get("tags"), list) else []
            notes = str(body.get("notes", "")).strip()
            image_data = str(body.get("image_data", "")).strip()
            has_image = image_data.startswith("data:image/")

            if not item_name and not has_image:
                self._send_json({"error": "请填写商品名称或上传一张商品实拍图"}, status=400)
                return

            fallback_pricing = compute_smart_price(
                tenant_id=tenant["id"],
                category=category,
                condition=condition,
                original_price=orig_price,
                item_name=item_name or "图片商品",
                usage_duration=usage_duration,
                tags=tags,
                notes=notes,
            )

            # 不向 LLM 注入任何“初步参考价”锚点，让模型完全凭 2026 真实闲鱼/渠道二手行情独立客观估价！
            system_prompt = (
                "你是极其精通 2026 年中国二手市场（闲鱼、转转、拍拍、爱回收、高校二手墙）真实成交价的资深估价师与校园文案专家。"
                f"当前服务高校：「{tenant['name']}」，文案人设：{tenant['style_prompt']}。\n"
                "极其重要的估价原则（必须严格遵守）：\n"
                "1. 严禁机械地用用户当年的购入原价乘以 70%~80%！很多老款数码产品（如 2022 年的 MacBook Air M2、iPhone 13/14、旧款显卡/耳机）"
                "在 2026 年已经经历了多代新品降价，必须先锚定该型号【当前 2026 年全新渠道到手价/百亿补贴价】与【当前闲鱼真实成交价】再做加减。\n"
                "2. 不同商品二手保值差异巨大：热门 Switch 实体卡带/新款旗舰数码/热门相机镜头保值较高；老款电子产品、普通小家电、教材、日用品、已拆封美妆服饰折旧极大。\n"
                "3. 闲鱼上标价常虚高 10%~15%，你给出的 recommend_price 必须是【能真正卖出去的真实成交价】，fast_price 为【当天可被秒拍的急出价】，patient_price 为【不急着出可慢慢等的挂价】。\n"
                "4. 若用户同时上传了实拍图，请务必结合图片里的型号细节、成色新旧与肉眼可见瑕疵修正估价，并在 visual_observations 中说明。\n"
                "5. 严格只输出一个合法 JSON 对象，不要包含任何多余文字。"
            )
            user_prompt = (
                f"请按 2026 年中国二手市场真实成交行情评估以下商品并生成本校发布文案：\n"
                f"- 商品名称/型号：{item_name or '（请根据附图直接识别品牌与型号）'}\n"
                f"- 品类：{fallback_pricing['category_normalized']}\n"
                f"- 成色：{condition}\n"
                f"- 已使用时长：{usage_duration}\n"
                f"- 用户购入原价：{f'¥{orig_price}（仅作历史购入参考，请以当前渠道价和闲鱼真实成交行情为准）' if orig_price else '未填写（请按该型号真实行情估算）'}\n"
                f"- 状态标签：{', '.join(tags) if tags else '无'}\n"
                f"- 补充说明：{notes or '无'}\n"
                f"- 是否附带实拍图：{'是，请仔细观察图片成色与型号细节' if has_image else '否'}\n"
                f"- 校内常用交接点：{tenant.get('campus_spots', '校内当面交易')}\n\n"
                "请严格返回如下 JSON：\n"
                "{\n"
                '  "item_name": "确认或识别后的商品名称",\n'
                '  "visual_observations": "若有附图，简述图片观察到的成色/配件/细节；无附图返回空字符串",\n'
                '  "current_new_price": 数字(当前2026年全新渠道参考价元),\n'
                '  "fast_price": 数字(极速秒出价元),\n'
                '  "recommend_price": 数字(真实合理成交推荐价元),\n'
                '  "patient_price": 数字(佛系挂价元),\n'
                '  "market_range": "例如 ¥4200 - ¥4900（2026 闲鱼真实成交区间）",\n'
                '  "rationale": "一句犀利客观的估价依据：明确点出当前全新价/换代情况以及闲鱼常见成交价",\n'
                '  "bargain_tip": "一句实用挂价与谈价技巧",\n'
                '  "market_factors": [\n'
                '    {"label": "2026渠道全新价/迭代折价", "impact": "参考¥xxxx", "detail": "说明当前全新价或换代影响"},\n'
                '    {"label": "闲鱼/校园真实成交水位", "impact": "¥xxx-¥xxx", "detail": "说明真实流通行情"},\n'
                '    {"label": "成色与时长/配件影响", "impact": "+/-xx%", "detail": "结合成色、电池/发票/瑕疵说明"}\n'
                '  ],\n'
                '  "copy": "70-100字真诚自然、带有本校风格的二手发布文案"\n'
                "}"
            )

            llm = call_deepseek(
                system_prompt,
                user_prompt,
                api_key=api_key,
                model=VISION_MODEL if has_image else DEFAULT_MODEL,
                max_tokens=1800,
                temperature=0.35,
                image_data=image_data if has_image else "",
                reasoning_effort="low",
            )

            pricing = fallback_pricing
            copy_text = ""
            visual_obs = ""
            final_name = item_name

            if llm["mode"] == "live_api":
                parsed_json = _extract_json_block(llm["content"])
                if parsed_json:
                    pricing = finalize_ai_pricing(fallback_pricing, parsed_json, orig_price, used_vision=has_image)
                    visual_obs = str(parsed_json.get("visual_observations") or "").strip()
                    if not final_name and parsed_json.get("item_name"):
                        final_name = str(parsed_json["item_name"]).strip()
                    copy_text = str(parsed_json.get("copy") or "").strip() or build_mock_copy(
                        tenant["id"], final_name or "闲置物品", category, condition, pricing
                    )
                else:
                    copy_text = llm["content"]
            elif llm["mode"] == "error":
                copy_text = llm["content"]
            else:
                copy_text = build_mock_copy(tenant["id"], final_name or "闲置物品", category, condition, pricing)

            audit = run_risk_audit(f"{final_name} {notes} {visual_obs}", tenant["id"])

            METRICS_LOG.append(
                {
                    "time": time.strftime("%H:%M:%S"),
                    "tenant_name": tenant["name"],
                    "module": "图文联合估价+风控" if has_image else "精准行情估价+风控",
                    "mode_label": f"{llm['mode']}{' / Vision' if has_image else ''}",
                    "latency_ms": llm["latency_ms"],
                    "prompt_tokens": llm["prompt_tokens"],
                    "completion_tokens": llm["completion_tokens"],
                    "cost_cny": llm["cost_cny"],
                }
            )
            self._send_json(
                {
                    "item_name": final_name,
                    "visual_observations": visual_obs,
                    "copy": copy_text,
                    "pricing": pricing,
                    "audit": audit,
                    "llm": llm,
                }
            )
            return

        # 5. 校友级 RAG 导购（单模式 & 双栏对比）
        if path == "/api/guide":
            tenant_id = str(body.get("tenant_id", "tech_u"))
            tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
            question = str(body.get("question", "")).strip()
            use_rag = bool(body.get("use_rag", True))
            self._send_json(_run_rag_query(tenant, question, use_rag, api_key))
            return

        if path == "/api/guide_compare":
            tenant_id = str(body.get("tenant_id", "tech_u"))
            tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
            question = str(body.get("question", "")).strip()
            self._send_json(
                {
                    "no_rag": _run_rag_query(tenant, question, False, api_key),
                    "with_rag": _run_rag_query(tenant, question, True, api_key),
                }
            )
            return

        self._send_json({"error": "Not Found"}, status=404)

    def log_message(self, format: str, *args: Any) -> None:
        return


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), CampusCycleHandler)
    print(f"CampusCycle AI 3.0 已启动：http://{HOST}:{PORT}")
    print(f"高校租户：{len(TENANTS)} 所 | 集市商品：{len(LISTINGS)} 件 | 模型：{DEFAULT_MODEL}（支持图片视觉识物）")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止。")
        server.server_close()


if __name__ == "__main__":
    main()
