#!/usr/bin/env python3
"""
CampusCycle AI — 校园多租户 AI 二手流转平台（升级版 MVP）
核心特性：
1. 零第三方依赖（仅使用 Python 3 标准库），直接运行即可启动。
2. 完整多租户高校管理：支持自由新增/编辑/删除高校租户，独立维护各校限电标准、文案人设与 RAG 校规知识库，自动本地 JSON 持久化。
3. 精细化多因子混合估价引擎：针对不同商品品类（手机电脑、摄影影音、数码外设、教材教辅、代步工具、乐器运动、潮玩卡带、美妆服饰、小家电、日用）建立差异化折旧曲线与品牌保值系数，结合使用时长/成色/发票在保/瑕疵标签与 DeepSeek 市场行情校准，彻底解决不同商品估值失真问题。
4. 真实多租户校园集市：支持 AI 生成文案与估价后一键上架本校集市、按分类筛选、点击商品直接发起本校校规合规检测。
5. 校友级 RAG 导购实验室：支持单模式提问与「无 RAG vs 有 RAG」同屏双栏对比，直观呈现幻觉治理效果。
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

# 兼容 Render / Railway / Zeabur / Hugging Face Spaces 动态 PORT 注入
PORT = int(os.environ.get("PORT") or os.environ.get("CAMPUSCYCLE_PORT") or "8080")
HOST = os.environ.get("CAMPUSCYCLE_HOST") or ("0.0.0.0" if os.environ.get("PORT") else "127.0.0.1")
DEFAULT_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
DEFAULT_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
DEFAULT_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
# 公开部署防刷保护：使用服务端默认密钥时的单日最大调用次数（设为 0 表示不限制）
DAILY_API_LIMIT = int(os.environ.get("CAMPUSCYCLE_DAILY_LIMIT", "200"))
_DAILY_USAGE = {"date": time.strftime("%Y-%m-%d"), "count": 0}

# DeepSeek-V3 参考单价（元/百万 tokens）
INPUT_PRICE_PER_1M_CNY = 2.0
OUTPUT_PRICE_PER_1M_CNY = 8.0

# =============================================================================
# 1. 默认多租户高校与集市种子数据（支持本地持久化与动态增删改）
# =============================================================================
DEFAULT_TENANTS: dict[str, dict[str, Any]] = {
    "tech_u": {
        "id": "tech_u",
        "name": "星河理工大学",
        "short_tag": "租户 A",
        "domain": "@xinghe.edu.cn",
        "campus_spots": "南区宿舍楼下 / 东门快递站 / 图书馆一楼",
        "style_prompt": (
            "你是星河理工大学的懂行学长/学姐，说话幽默接地气，熟悉本校黑话"
            "（如‘一战成硕’、‘早八续命’、‘南区宿舍自提’、‘不刀不墨迹’），"
            "文案简短有梗、重点突出成色和交接便利性，绝不说官话和机械客服语。"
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
            "（如‘退坑回血’、‘九成新几乎没用过’、‘东苑快递站门口面交或跑腿送到楼下’），"
            "语言真诚自然，能戳中同学性价比和省心需求。"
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
        "usage_duration": "6-12个月",
        "original_price": 8999,
        "price": 6280,
        "fast_price": 5850,
        "patient_price": 6650,
        "copy": "【95新自用回血】MacBook Air M2 16+512G，电池循环仅42次，在保且箱说发票全！写代码/做毕设丝滑不卡，南区宿舍楼下或图书馆当面验机，爽快同学送内胆包+扩展坞！",
        "tags": ["在保修期内", "发票/购买记录齐全", "原盒包装配件全"],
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
        "price": 32,
        "fast_price": 26,
        "patient_price": 38,
        "copy": "【一战成硕接力】张剑黄皮书全套无缺页，仅铅笔勾画重点，附带整理好的作文模板活页！南区自提或校园跑腿直达寝室，祝接手的学弟学妹顺利上岸！",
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
        "price": 75,
        "fast_price": 65,
        "patient_price": 88,
        "copy": "【早八续命装备】米家 1S 护眼台灯 12W 远低于本校 300W 限电标准，带 3C 认证宿管检查秒过！无频闪支持米家调色温，毕业打包出，东门快递站自提。",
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
        "original_price": 2499,
        "price": 1680,
        "fast_price": 1520,
        "patient_price": 1820,
        "copy": "【退坑回血】图书馆自习神器 XM5，戴了不到十次几乎全新，原装收纳盒、音频线和京东电子发票全在！东苑快递站门口面交试听，不墨迹直接拍～",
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
        "price": 1080,
        "fast_price": 960,
        "patient_price": 1200,
        "copy": "【校园通勤利器】捷安特 ATX 720，变速顺滑刹车灵敏，平时停在车棚保养很好。毕业带不走忍痛割爱，附送车锁+水壶架，樱花大道现场试骑过户！",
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
            if isinstance(saved.get("tenants"), dict) and saved["tenants"]:
                TENANTS = saved["tenants"]
            else:
                TENANTS = copy.deepcopy(DEFAULT_TENANTS)
            if isinstance(saved.get("listings"), list):
                LISTINGS = saved["listings"]
            else:
                LISTINGS = copy.deepcopy(DEFAULT_LISTINGS)
            # 确保基础双校存在以兼容 eval_rag_benchmark.py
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
        payload = {"tenants": TENANTS, "listings": LISTINGS}
        DATA_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


load_store()

# =============================================================================
# 2. 轻量级 RAG 混合检索引擎（保留并优化，兼容 eval_rag_benchmark.py）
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
# 3. 精细化多品类差异化智能定价引擎 + AI 风控与隐私脱敏检测
# =============================================================================
CATEGORY_PRICING_PROFILES: dict[str, dict[str, Any]] = {
    "手机/平板/电脑": {
        "base_retention": 0.72,
        "annual_decay": 0.14,
        "floor_ratio": 0.22,
        "spread_fast": 0.92,
        "spread_patient": 1.07,
        "fallback_msrp": 4500,
        "desc": "高流通硬通货，保值率高，价格区间紧凑",
    },
    "摄影/影音/耳机": {
        "base_retention": 0.66,
        "annual_decay": 0.12,
        "floor_ratio": 0.25,
        "spread_fast": 0.90,
        "spread_patient": 1.09,
        "fallback_msrp": 1800,
        "desc": "镜头/旗舰耳机保值稳定，成色与箱说影响明显",
    },
    "外设/数码配件": {
        "base_retention": 0.56,
        "annual_decay": 0.16,
        "floor_ratio": 0.18,
        "spread_fast": 0.87,
        "spread_patient": 1.12,
        "fallback_msrp": 260,
        "desc": "键盘/鼠标/显示器/移动电源等，受新品迭代影响中等",
    },
    "教材/考研/考公资料": {
        "base_retention": 0.40,
        "annual_decay": 0.15,
        "floor_ratio": 0.15,
        "spread_fast": 0.80,
        "spread_patient": 1.18,
        "fallback_msrp": 58,
        "desc": "刚需低单价，优质学霸笔记/最新真题具备溢价空间",
    },
    "台灯/宿舍小家电": {
        "base_retention": 0.46,
        "annual_decay": 0.18,
        "floor_ratio": 0.15,
        "spread_fast": 0.84,
        "spread_patient": 1.14,
        "fallback_msrp": 140,
        "desc": "毕业季供给量大，折旧较快，合规低功率款更易成交",
    },
    "自行车/电动车/滑板": {
        "base_retention": 0.58,
        "annual_decay": 0.15,
        "floor_ratio": 0.20,
        "spread_fast": 0.88,
        "spread_patient": 1.12,
        "fallback_msrp": 1200,
        "desc": "校园强刚需，品牌车保值好，电池损耗/车况为核心定价因素",
    },
    "乐器/运动/户外装备": {
        "base_retention": 0.60,
        "annual_decay": 0.10,
        "floor_ratio": 0.24,
        "spread_fast": 0.88,
        "spread_patient": 1.12,
        "fallback_msrp": 600,
        "desc": "物理寿命长、年折旧慢，成色好极易被同好接手",
    },
    "文创/潮玩/游戏卡带": {
        "base_retention": 0.76,
        "annual_decay": 0.06,
        "floor_ratio": 0.35,
        "spread_fast": 0.92,
        "spread_patient": 1.10,
        "fallback_msrp": 320,
        "desc": "Switch 卡带/乐高/热门潮玩流通极强，残值率最高",
    },
    "美妆/服饰/鞋包": {
        "base_retention": 0.42,
        "annual_decay": 0.20,
        "floor_ratio": 0.12,
        "spread_fast": 0.82,
        "spread_patient": 1.15,
        "fallback_msrp": 300,
        "desc": "贴身/非标品类，全新未拆与已拆封价差极大",
    },
    "生活日用/收纳杂物": {
        "base_retention": 0.36,
        "annual_decay": 0.22,
        "floor_ratio": 0.10,
        "spread_fast": 0.78,
        "spread_patient": 1.18,
        "fallback_msrp": 60,
        "desc": "快消日用折旧快，建议低价打包随缘出",
    },
}

# 向后兼容旧分类名映射
LEGACY_CATEGORY_MAP = {
    "教材教辅": "教材/考研/考公资料",
    "台灯小家电": "台灯/宿舍小家电",
    "数码配件": "外设/数码配件",
    "代步工具": "自行车/电动车/滑板",
    "生活日用": "生活日用/收纳杂物",
}

CONDITION_MULTIPLIER: dict[str, tuple[float, str]] = {
    "全新未拆": (1.22, "全新未拆封，接近新品市场价"),
    "99新（几乎无痕）": (1.08, "准新状态，无明显使用痕迹"),
    "95新（轻微使用）": (1.00, "成色优秀，仅轻微正常使用痕迹"),
    "九五新": (1.00, "成色优秀，仅轻微正常使用痕迹"),
    "9成新（正常痕迹）": (0.88, "正常使用痕迹，功能完好"),
    "九成新": (0.88, "正常使用痕迹，功能完好"),
    "8成新（明显磨损）": (0.72, "外观有明显磨损或划痕"),
    "八成新（有使用痕迹）": (0.72, "外观有明显磨损或划痕"),
    "战损成色（功能正常）": (0.52, "外观磨损较重，按实用功能折价"),
    "伊拉克成色（功能正常）": (0.52, "外观磨损较重，按实用功能折价"),
}

USAGE_YEARS_MAP: dict[str, float] = {
    "未拆封 / 1个月内": 0.05,
    "1-6个月": 0.35,
    "6-12个月": 0.85,
    "1-2年": 1.5,
    "2年以上": 2.6,
}

# 高保值品牌关键词识别（品牌、加权系数、说明）
BRAND_TIERS: list[tuple[str, float, str]] = [
    (r"apple|macbook|iphone|ipad|airpods|apple\s*watch|苹果", 1.13, "Apple 生态强保值品牌 (+13%)"),
    (r"富士|fujifilm|徕卡|leica|哈苏|理光|gr3", 1.18, "高溢价/紧俏影像品牌 (+18%)"),
    (r"sony|索尼|佳能|canon|尼康|nikon|大疆|dji|bose", 1.09, "一线影像/声学高保值品牌 (+9%)"),
    (r"switch|任天堂|nintendo|ps5|乐高|lego|泡泡玛特|popmart", 1.12, "高流通潮玩/游戏主机品牌 (+12%)"),
    (r"捷安特|giant|美利达|merida|崔克|trek|九号|ninebot|小牛|niu", 1.10, "高保值头部代步品牌 (+10%)"),
    (r"华为|huawei|thinkpad|rog|外星人|戴森|dyson|hhkb|罗技|logitech|尤尼克斯|yonex|雅马哈|yamaha|泰勒|马丁", 1.07, "口碑头部品牌保值加成 (+7%)"),
    (r"小米|redmi|红米|oppo|vivo|联想|拯救者|小新|雷蛇|机械革命|倍思|安克|anker", 1.02, "主流高性价比品牌 (+2%)"),
]

TAG_ADJUSTMENTS: dict[str, tuple[float, str]] = {
    "在保修期内": (0.06, "仍在官方保修期内 (+6%)"),
    "发票/购买记录齐全": (0.04, "具备正规发票/凭证，降低信任成本 (+4%)"),
    "原盒包装配件全": (0.04, "箱说配件齐全，提升转手残值 (+4%)"),
    "含高价值赠品/学霸笔记": (0.07, "附赠实用配件/稀缺学霸笔记 (+7%)"),
    "有外观划痕/磕碰": (-0.12, "存在外观划痕或磕碰 (-12%)"),
    "电池健康<85%/有小暗病": (-0.18, "存在电池损耗或功能小瑕疵 (-18%)"),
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
    """Layer 1：精细化多因子差异化定价引擎（严格按品类、品牌、时长、成色、加减项计算，绝不用无关中位数拉偏）。"""
    norm_cat = LEGACY_CATEGORY_MAP.get(category, category)
    profile = CATEGORY_PRICING_PROFILES.get(norm_cat, CATEGORY_PRICING_PROFILES["生活日用/收纳杂物"])
    cond_mult, cond_desc = CONDITION_MULTIPLIER.get(condition, (0.88, "正常使用成色"))
    years = USAGE_YEARS_MAP.get(usage_duration, 0.85)
    tags = tags or []

    # 1. 锚定新品原价（有原价绝不混入无关商品均值；未填原价时先用子类 fallback 并在后续由 AI 校准）
    has_orig = bool(original_price and original_price > 0)
    anchor_msrp = float(original_price) if has_orig else float(profile["fallback_msrp"])

    # 美妆/服饰已拆封特殊折旧规则
    base_ret = profile["base_retention"]
    if norm_cat == "美妆/服饰/鞋包" and condition == "全新未拆":
        base_ret = 0.68
    elif norm_cat == "美妆/服饰/鞋包" and condition != "全新未拆":
        base_ret = 0.36

    # 2. 时间指数衰减
    time_factor = math.pow(1.0 - profile["annual_decay"], years)
    if condition == "全新未拆":
        time_factor = max(time_factor, 0.92)

    # 3. 品牌保值识别
    combined_text = f"{item_name} {notes}"
    brand_mult = 1.0
    brand_reason = "常规品牌（按品类基准保值率计算）"
    for pattern, mult, reason in BRAND_TIERS:
        if re.search(pattern, combined_text, re.I):
            brand_mult = mult
            brand_reason = reason
            break

    # 4. 加分/减分标签调整（同时扫描 notes 中的隐性瑕疵/附赠）
    tag_delta = 0.0
    breakdown: list[dict[str, str]] = [
        {"label": f"品类基准（{norm_cat}）", "value": f"{round(base_ret * 100)}%", "note": profile["desc"]},
        {"label": f"成色系数（{condition}）", "value": f"×{cond_mult:.2f}", "note": cond_desc},
        {"label": f"时间衰减（{usage_duration}）", "value": f"×{time_factor:.2f}", "note": f"年化折旧约 {round(profile['annual_decay']*100)}%"},
        {"label": "品牌保值力", "value": f"×{brand_mult:.2f}", "note": brand_reason},
    ]
    for t in tags:
        if t in TAG_ADJUSTMENTS:
            d, desc = TAG_ADJUSTMENTS[t]
            tag_delta += d
            breakdown.append({"label": t, "value": f"{'+' if d > 0 else ''}{round(d*100)}%", "note": desc})

    if "有外观划痕/磕碰" not in tags and re.search(r"划痕|磕碰|掉漆|破损|缺页", notes):
        tag_delta -= 0.08
        breakdown.append({"label": "备注瑕疵检测", "value": "-8%", "note": "备注提及外观磨损或瑕疵"})

    # 5. 合成最终残值率并施加严格上下限护栏
    raw_ratio = base_ret * cond_mult * time_factor * brand_mult * (1.0 + tag_delta)
    max_ratio = 0.94 if condition == "全新未拆" else (0.86 if brand_mult >= 1.12 else 0.82)
    final_ratio = max(profile["floor_ratio"], min(max_ratio, raw_ratio))

    rec_raw = anchor_msrp * final_ratio
    rec_price = _round_nice_price(rec_raw)
    fast_price = _round_nice_price(rec_raw * profile["spread_fast"])
    patient_price = _round_nice_price(rec_raw * profile["spread_patient"])

    # 保证严格递增且不超过原价（当用户填了原价时）
    if has_orig:
        cap = max(1, int(anchor_msrp * 0.96)) if anchor_msrp >= 10 else max(1, int(anchor_msrp))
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
        "estimated_msrp": round(anchor_msrp),
        "has_original_price": has_orig,
        "retention_pct": round((rec_price / max(anchor_msrp, 1)) * 100, 1),
        "category_normalized": norm_cat,
        "pricing_source": "多因子品类折旧模型",
        "rationale": (
            f"基于「{norm_cat}」差异化折旧曲线，结合{condition}与{usage_duration}使用时长计算，当前预估残值率约 "
            f"{round((rec_price / max(anchor_msrp, 1)) * 100, 1)}%。"
            + ("" if has_orig else "（未填写原价，当前按品类参考新品价估算；接入 DeepSeek 后会自动识别具体型号市场价。）")
        ),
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
# 4. DeepSeek / OpenAI 兼容大模型调用封装（含 JSON 结构化估价 + 文案联合生成）
# =============================================================================
def call_deepseek(
    system_prompt: str,
    user_prompt: str,
    api_key: str = "",
    base_url: str = "",
    model: str = "",
    max_tokens: int = 650,
    temperature: float = 0.5,
) -> dict[str, Any]:
    resolved_key = (api_key or DEFAULT_API_KEY).strip()
    resolved_url = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
    resolved_model = (model or DEFAULT_MODEL).strip()
    using_server_key = (not api_key.strip()) and bool(DEFAULT_API_KEY.strip())

    t0 = time.perf_counter()
    # 公开部署防刷保护：使用服务端默认密钥超出单日上限时自动降级演示模式
    if using_server_key and DAILY_API_LIMIT > 0:
        today = time.strftime("%Y-%m-%d")
        if _DAILY_USAGE["date"] != today:
            _DAILY_USAGE["date"] = today
            _DAILY_USAGE["count"] = 0
        if _DAILY_USAGE["count"] >= DAILY_API_LIMIT:
            resolved_key = ""
        else:
            _DAILY_USAGE["count"] += 1

    if not resolved_key:
        time.sleep(0.28)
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

    endpoint = f"{resolved_url}/chat/completions"
    payload = json.dumps(
        {
            "model": resolved_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {resolved_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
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
        content = data["choices"][0]["message"]["content"].strip()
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
            "content": f"[API 调用失败：{exc}，请检查 Key/Base URL 或清空 Key 使用离线演示模式]",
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


def calibrate_price_with_llm(
    base_pricing: dict[str, Any],
    llm_json: dict[str, Any],
    original_price: float | None,
) -> dict[str, Any]:
    """用 DeepSeek 真实市场行情校准 Layer 1 估价，并施加合理性护栏防止幻觉报价。"""
    merged = copy.deepcopy(base_pricing)
    try:
        ai_rec = float(llm_json.get("recommend_price", 0))
        ai_fast = float(llm_json.get("fast_price", 0))
        ai_pat = float(llm_json.get("patient_price", 0))
        ai_msrp = float(llm_json.get("estimated_msrp", 0))
    except (TypeError, ValueError):
        return merged

    if ai_rec <= 0:
        return merged

    # 护栏：若用户填了原价，常规二手价格绝不允许超过原价（防止幻觉）
    has_orig = bool(original_price and original_price > 0)
    msrp = float(original_price) if has_orig else (ai_msrp if ai_msrp > ai_rec else base_pricing["estimated_msrp"])

    if has_orig:
        if ai_rec > original_price * 0.98:
            ai_rec = min(ai_rec, original_price * 0.94)
        # 避免 AI 估价与物理模型极端偏离超过 3 倍（除非极特殊收藏品）
        if ai_rec < original_price * 0.05:
            ai_rec = base_pricing["recommend_price"]

    if ai_fast <= 0 or ai_fast >= ai_rec:
        ai_fast = ai_rec * 0.88
    if ai_pat <= ai_rec:
        ai_pat = ai_rec * 1.10
    if has_orig:
        ai_pat = min(ai_pat, original_price * 0.97)

    rec_i = _round_nice_price(ai_rec)
    fast_i = min(rec_i - (1 if rec_i < 50 else 5), _round_nice_price(ai_fast)) if rec_i > 5 else max(1, rec_i - 1)
    pat_i = max(rec_i + (1 if rec_i < 50 else 5), _round_nice_price(ai_pat))
    if has_orig and pat_i > original_price:
        pat_i = int(original_price)

    merged["fast_price"] = max(1, fast_i)
    merged["recommend_price"] = max(1, rec_i)
    merged["patient_price"] = max(merged["recommend_price"], pat_i)
    merged["estimated_msrp"] = round(msrp)
    merged["retention_pct"] = round((merged["recommend_price"] / max(msrp, 1)) * 100, 1)
    merged["pricing_source"] = "DeepSeek 市场行情校准 + 多因子品类模型"

    if llm_json.get("rationale"):
        merged["rationale"] = str(llm_json["rationale"]).strip()
    if llm_json.get("bargain_tip"):
        merged["bargain_tip"] = str(llm_json["bargain_tip"]).strip()
    if isinstance(llm_json.get("market_factors"), list) and llm_json["market_factors"]:
        extra = []
        for item in llm_json["market_factors"][:4]:
            if isinstance(item, dict) and item.get("label"):
                extra.append(
                    {
                        "label": str(item.get("label")),
                        "value": str(item.get("impact", "参考")),
                        "note": str(item.get("detail", "")),
                    }
                )
        if extra:
            merged["breakdown"] = extra + merged["breakdown"][:2]
    return merged


def build_mock_copy(tenant_id: str, item_name: str, category: str, condition: str, price_info: dict[str, Any]) -> str:
    tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
    spots = tenant.get("campus_spots", "校内快递站或宿舍楼下")
    return (
        f"【{condition}诚心出】{item_name}！\n"
        f"自用爱惜功能正常，属于「{category}」高性价比好物。参考行情推荐价 ¥{price_info['recommend_price']}（保值率约 {price_info['retention_pct']}%），"
        f"支持在 {spots} 当面验货交易，同校同学不墨迹可小刀！"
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

    llm = call_deepseek(sys_prompt, question, api_key=api_key, max_tokens=480, temperature=0.4)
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
            self._send_json({"status": "ok", "tenants": len(TENANTS), "listings": len(LISTINGS)})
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
                    "categories": [
                        {"name": k, "desc": v["desc"]} for k, v in CATEGORY_PRICING_PROFILES.items()
                    ],
                    "conditions": [
                        "全新未拆",
                        "99新（几乎无痕）",
                        "95新（轻微使用）",
                        "9成新（正常痕迹）",
                        "8成新（明显磨损）",
                        "战损成色（功能正常）",
                    ],
                    "usage_durations": list(USAGE_YEARS_MAP.keys()),
                    "pricing_tags": list(TAG_ADJUSTMENTS.keys()),
                    "api_configured": bool(DEFAULT_API_KEY),
                    "model_name": DEFAULT_MODEL,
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

        # 1. 新增高校租户
        if path == "/api/tenants":
            name = str(body.get("name", "")).strip()
            if not name:
                self._send_json({"error": "学校名称不能为空"}, status=400)
                return
            tid = str(body.get("id", "")).strip() or f"school_{uuid.uuid4().hex[:6]}"
            tid = re.sub(r"[^a-zA-Z0-9_-]", "", tid) or f"school_{uuid.uuid4().hex[:6]}"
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
            rules: list[dict[str, str]] = []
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
                "short_tag": f"自定义高校",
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

        # 2. 更新指定高校信息或增删校规条款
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
            rule = {
                "id": f"{tid.upper()}-{uuid.uuid4().hex[:4].upper()}",
                "source": source,
                "text": text,
            }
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

        # 3. 上架商品到本校集市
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
                "image_data": str(body.get("image_data", ""))[:2_000_000],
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

        # 4. 智能发布 + 精细化混合估价 + 风控审核
        if path == "/api/publish":
            tenant_id = str(body.get("tenant_id", "tech_u"))
            tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
            item_name = str(body.get("item_name", "")).strip() or "校园闲置物品"
            category = str(body.get("category", "生活日用/收纳杂物"))
            condition = str(body.get("condition", "95新（轻微使用）"))
            usage_duration = str(body.get("usage_duration", "6-12个月"))
            orig_price_raw = body.get("original_price")
            orig_price = float(orig_price_raw) if orig_price_raw not in (None, "", 0, "0") else None
            tags = body.get("tags") if isinstance(body.get("tags"), list) else []
            notes = str(body.get("notes", ""))

            base_pricing = compute_smart_price(
                tenant_id=tenant["id"],
                category=category,
                condition=condition,
                original_price=orig_price,
                item_name=item_name,
                usage_duration=usage_duration,
                tags=tags,
                notes=notes,
            )
            audit = run_risk_audit(f"{item_name} {notes}", tenant["id"])

            system_prompt = (
                "你是精通中国高校二手市场行情的资深估价师与校园文案专家。"
                f"当前服务的高校是「{tenant['name']}」，风格要求：{tenant['style_prompt']}。\n"
                "重要估价原则：\n"
                "1. 不同品类和品牌的二手保值率差异极大（例如 Apple 电脑/手机/Switch卡带/富士相机保值率常达 60%-80%；"
                "普通小家电/教材/日用品折旧较快常在 30%-50%；已拆封美妆服饰折旧极大）。\n"
                "2. 必须严格结合商品具体品牌型号、发售价/原价、使用时长、成色、在保/配件/瑕疵综合评估，绝不能套用笼统均价。\n"
                "3. 若用户未提供原价，请先根据你对该型号真实市场新品价的认知给出 estimated_msrp，再做合理折旧。\n"
                "4. 你必须只输出严格合法的 JSON 对象，不要包含任何额外解释文字。"
            )
            user_prompt = (
                f"请评估以下校园二手商品并生成校园风格发布文案：\n"
                f"- 商品名称/型号：{item_name}\n"
                f"- 细分品类：{base_pricing['category_normalized']}\n"
                f"- 成色：{condition}\n"
                f"- 使用时长：{usage_duration}\n"
                f"- 购入原价：{f'¥{orig_price}' if orig_price else '未填写（请按真实市场新品价估算）'}\n"
                f"- 附加状态标签：{', '.join(tags) if tags else '无'}\n"
                f"- 卖家备注：{notes or '无'}\n"
                f"- 校内常见交接点：{tenant.get('campus_spots', '校内当面交易')}\n"
                f"- 物理模型初步参考价：¥{base_pricing['recommend_price']}（仅供参考，请按该商品真实二手行情独立精准校准）\n\n"
                "请严格返回如下 JSON 结构：\n"
                "{\n"
                '  "estimated_msrp": 数字(新品参考价元),\n'
                '  "fast_price": 数字(极速出低价元),\n'
                '  "recommend_price": 数字(最合理推荐价元),\n'
                '  "patient_price": 数字(佛系高价元),\n'
                '  "rationale": "一句简明专业的估价依据（点明该型号市场保值率与折旧原因）",\n'
                '  "bargain_tip": "一句实用挂价/砍价策略建议",\n'
                '  "market_factors": [\n'
                '    {"label": "维度名如品牌型号行情", "impact": "+10% 或 基准价¥xxxx", "detail": "简短说明"}\n'
                '  ],\n'
                '  "copy": "70-110字自然真诚、带有本校校园风格的二手发布文案"\n'
                "}"
            )

            llm = call_deepseek(system_prompt, user_prompt, api_key=api_key, max_tokens=750, temperature=0.45)
            pricing = base_pricing
            copy_text = ""

            if llm["mode"] == "live_api":
                parsed_json = _extract_json_block(llm["content"])
                if parsed_json:
                    pricing = calibrate_price_with_llm(base_pricing, parsed_json, orig_price)
                    copy_text = str(parsed_json.get("copy", "")).strip() or build_mock_copy(
                        tenant["id"], item_name, category, condition, pricing
                    )
                else:
                    copy_text = llm["content"]
            elif llm["mode"] == "error":
                copy_text = llm["content"]
            else:
                copy_text = build_mock_copy(tenant["id"], item_name, category, condition, pricing)

            METRICS_LOG.append(
                {
                    "time": time.strftime("%H:%M:%S"),
                    "tenant_name": tenant["name"],
                    "module": "智能估价+文案+风控",
                    "mode_label": llm["mode"],
                    "latency_ms": llm["latency_ms"],
                    "prompt_tokens": llm["prompt_tokens"],
                    "completion_tokens": llm["completion_tokens"],
                    "cost_cny": llm["cost_cny"],
                }
            )
            self._send_json({"copy": copy_text, "pricing": pricing, "audit": audit, "llm": llm})
            return

        # 5. 校友级 RAG 导购（单模式）
        if path == "/api/guide":
            tenant_id = str(body.get("tenant_id", "tech_u"))
            tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
            question = str(body.get("question", "")).strip()
            use_rag = bool(body.get("use_rag", True))
            res = _run_rag_query(tenant, question, use_rag, api_key)
            self._send_json(res)
            return

        # 6. 校友级 RAG 导购（无 RAG vs 有 RAG 同屏双栏对比）
        if path == "/api/guide_compare":
            tenant_id = str(body.get("tenant_id", "tech_u"))
            tenant = TENANTS.get(tenant_id) or next(iter(TENANTS.values()))
            question = str(body.get("question", "")).strip()
            no_rag_res = _run_rag_query(tenant, question, False, api_key)
            rag_res = _run_rag_query(tenant, question, True, api_key)
            self._send_json({"no_rag": no_rag_res, "with_rag": rag_res})
            return

        self._send_json({"error": "Not Found"}, status=404)

    def log_message(self, format: str, *args: Any) -> None:
        return


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), CampusCycleHandler)
    print(f"CampusCycle AI MVP 已启动：http://{HOST}:{PORT}")
    print(f"当前已加载高校租户：{len(TENANTS)} 所 | 集市在售商品：{len(LISTINGS)} 件")
    print(f"当前 API 配置：model={DEFAULT_MODEL}, key={'已配置' if DEFAULT_API_KEY else '未配置（离线演示模式）'}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止。")
        server.server_close()


if __name__ == "__main__":
    main()
