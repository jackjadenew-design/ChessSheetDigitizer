"""
ChessSheet Digitizer - 国际象棋手写记录纸智能识别系统
支持中文手写体识别、智能容错修正和 PGN 生成
Supports Chinese handwriting recognition, intelligent error correction, and PGN generation
"""

import os
import sys
import streamlit as st
import chess
import chess.pgn
import chess.svg
import io
import json
import base64
import hashlib
import re
import secrets
from datetime import datetime
from difflib import SequenceMatcher
from PIL import Image, ImageDraw, ImageFont, ImageOps
import requests
import streamlit.components.v1 as components

def _new_requests_session(*, use_system_proxy: bool | None = None) -> requests.Session:
    """
    Centralized requests session config.
    - Default: do NOT trust env proxies (more predictable).
    - Optional: allow system proxy if the user enables it in sidebar.
    """
    if use_system_proxy is None:
        try:
            use_system_proxy = bool(st.session_state.get("use_system_proxy", False))
        except Exception:
            use_system_proxy = False

    session = requests.Session()
    session.trust_env = bool(use_system_proxy)
    if not use_system_proxy:
        session.proxies = {"http": None, "https": None}
    return session

# ===================== 清除代理设置 =====================
# 防止 requests 库使用系统代理导致连接问题
# (proxy env vars are not modified at import time; see `_new_requests_session()`.)

# ===================== 国际化配置 =====================

TRANSLATIONS = {
    'zh': {
        'app_title': '♟️ ChessSheet Digitizer',
        'app_subtitle': '**国际象棋手写记录纸智能识别系统** | 支持中文手写体识别与智能容错',
        'sidebar_config': '⚙️ 配置',
        'api_provider': 'AI 服务提供商',
        'api_provider_gemini': 'Google Gemini',
        'api_provider_openai': 'OpenAI 兼容 API',
        'api_key': 'API Key',
        'api_key_help': '请输入您的 API Key',
        'api_base_url': 'API Base URL',
        'api_base_url_help': 'API 服务端点地址',
        'api_base_url_placeholder': '例如: https://yinli.one/v1',
        'test_connection': '🔍 测试连接并获取模型',
        'testing_connection': '正在测试连接...',
        'connection_success': '✅ 连接成功! 找到 {count} 个可用模型',
        'connection_failed': '❌ 连接失败: {error}',
        'use_system_proxy': '使用系统代理',
        'use_system_proxy_help': '如果你的网络需要代理才能访问 API,请启用此选项',
        'proxy_note': '💡 提示: 如果遇到代理错误,请尝试切换此选项',
        'select_model': '选择模型',
        'select_model_help': '请先测试连接获取可用模型',
        'no_models': '未找到可用模型',
        'language_select': '语言 / Language',
        'usage_guide': '📖 使用说明',
        'usage_content': '''
        1. 选择 API 提供商并配置
        2. 测试连接并选择模型
        3. 上传国际象棋记录纸照片
        4. 系统自动识别比赛信息和着法
        5. 智能修正识别错误
        6. 生成标准 PGN 格式
        
        **支持特性**:
        - ✅ 中文手写体识别
        - ✅ 自动容错修正
        - ✅ 背景噪点过滤
        - ✅ 潦草字迹智能匹配
        ''',
        'upload_section': '📤 上传图片',
        'upload_help': '选择国际象棋记录纸照片',
        'upload_file_help': '支持手机拍摄的未裁剪照片',
        'original_image': '原始图片',
        'start_recognition': '🚀 开始识别',
        'recognizing': '🔍 AI 正在识别中...',
        'recognition_complete': '✅ 识别完成!',
        'recognition_failed': '❌ 识别失败',
        'api_key_required': '❌ 请先配置 API Key',
        'model_required': '❌ 请先选择模型',
        'result_section': '📝 识别结果',
        'game_info': '📋 比赛信息',
        'white_player': '白方',
        'black_player': '黑方',
        'event': '赛事',
        'site': '地点',
        'date': '日期',
        'round': '轮次',
        'result': '结果',
        'original_moves': '**原始着法**: 共 {count} 步',
        'corrected_moves': '**修正后着法**: 共 {count} 步',
        'issues_found': '⚠️ 发现 {count} 个问题:',
        'move_sequence': '着法序列',
        'pgn_output': '📄 PGN 输出',
        'pgn_format': '标准 PGN 格式',
        'download_pgn': '💾 下载 PGN',
        'upload_first': '👈 请先配置 API 并上传图片',
        'auto_corrected': '🔧 第 {step} 步: \'{old}\' → 已自动修正为 \'{new}\' (相似度: {sim})',
        'cannot_correct': '❌ 第 {step} 步 \'{move}\': 无法识别,请手动修正',
        'no_legal_moves': '⚠️ 第 {step} 步 \'{move}\': 无合法着法可选 (游戏可能已结束)',
        'correction_failed': '❌ 第 {step} 步 \'{move}\': 自动修正失败,请手动检查',
        'available_moves': '   可选着法: {moves}',
    },
    'en': {
        'app_title': '♟️ ChessSheet Digitizer',
        'app_subtitle': '**Chess Scoresheet Intelligent Recognition System** | Supports Chinese Handwriting & Error Correction',
        'sidebar_config': '⚙️ Settings',
        'api_provider': 'AI Provider',
        'api_provider_gemini': 'Google Gemini',
        'api_provider_openai': 'OpenAI Compatible API',
        'api_key': 'API Key',
        'api_key_help': 'Enter your API Key',
        'api_base_url': 'API Base URL',
        'api_base_url_help': 'API service endpoint address',
        'api_base_url_placeholder': 'e.g., https://yinli.one/v1',
        'test_connection': '🔍 Test Connection & Get Models',
        'testing_connection': 'Testing connection...',
        'connection_success': '✅ Connected! Found {count} available model(s)',
        'connection_failed': '❌ Connection failed: {error}',
        'use_system_proxy': 'Use System Proxy',
        'use_system_proxy_help': 'Enable this if your network requires a proxy to access the API',
        'proxy_note': '💡 Tip: If you encounter proxy errors, try toggling this option',
        'select_model': 'Select Model',
        'select_model_help': 'Please test connection first to get available models',
        'no_models': 'No available models found',
        'language_select': 'Language / 语言',
        'usage_guide': '📖 User Guide',
        'usage_content': '''
        1. Select API provider and configure
        2. Test connection and select model
        3. Upload a chess scoresheet photo
        4. System automatically recognizes game info and moves
        5. Intelligently corrects recognition errors
        6. Generates standard PGN format
        
        **Features**:
        - ✅ Chinese handwriting recognition
        - ✅ Automatic error correction
        - ✅ Background noise filtering
        - ✅ Fuzzy handwriting matching
        ''',
        'upload_section': '📤 Upload Image',
        'upload_help': 'Select chess scoresheet photo',
        'upload_file_help': 'Supports uncropped mobile photos',
        'original_image': 'Original Image',
        'start_recognition': '🚀 Start Recognition',
        'recognizing': '🔍 AI is recognizing...',
        'recognition_complete': '✅ Recognition complete!',
        'recognition_failed': '❌ Recognition failed',
        'api_key_required': '❌ Please configure API Key first',
        'model_required': '❌ Please select a model first',
        'result_section': '📝 Recognition Result',
        'game_info': '📋 Game Information',
        'white_player': 'White',
        'black_player': 'Black',
        'event': 'Event',
        'site': 'Site',
        'date': 'Date',
        'round': 'Round',
        'result': 'Result',
        'original_moves': '**Original moves**: {count} moves',
        'corrected_moves': '**Corrected moves**: {count} moves',
        'issues_found': '⚠️ Found {count} issue(s):',
        'move_sequence': 'Move Sequence',
        'pgn_output': '📄 PGN Output',
        'pgn_format': 'Standard PGN Format',
        'download_pgn': '💾 Download PGN',
        'upload_first': '👈 Please configure API and upload an image first',
        'auto_corrected': '🔧 Move {step}: \'{old}\' → auto-corrected to \'{new}\' (similarity: {sim})',
        'cannot_correct': '❌ Move {step} \'{move}\': Cannot recognize, please correct manually',
        'no_legal_moves': '⚠️ Move {step} \'{move}\': No legal moves available (game may have ended)',
        'correction_failed': '❌ Move {step} \'{move}\': Auto-correction failed, please check manually',
        'available_moves': '   Available moves: {moves}',
    }
}

def t(key: str, lang: str = 'zh', **kwargs) -> str:
    """翻译函数 / Translation function"""
    text = TRANSLATIONS.get(lang, TRANSLATIONS['zh']).get(key, key)
    if kwargs:
        return text.format(**kwargs)
    return text

# ===================== 配置区 =====================

SYSTEM_PROMPT = """你是专业的国际象棋记录纸OCR识别专家。从图片中提取比赛信息和着法。

**识别要点**:

1. **元数据** (中文标签):
   白方/White → White, 黑方/Black → Black, 日期 → Date (YYYY.MM.DD)
   赛事/比赛 → Event, 地点 → Site, 轮次 → Round, 结果 → Result

2. **着法格式** (标准代数记谱法SAN):
   - 兵: e4, d5 (只写格子)
   - 棋子: Nf3, Bc4, Rd1, Qd4, Ke2 (棋子+格子)
   - 吃子: Bxf7, Nxe5, exd5 (用小写x)
   - 易位: O-O (短), O-O-O (长) **字母O不是数字0**
   - 将军/将杀: Qh5+, Qh7#

3. **识别规则**:
   - 按从上到下、从左到右顺序读取
   - 忽略着法编号 (1. 2. 3.)
   - 只返回着法本身: "e4" 不是 "1.e4"
   - 手写体: O和0要区分, B和R要区分
   - 模糊字迹: 优先选择合法着法
   - 兵不加P前缀, 不加横线分隔

4. **输出格式** (纯JSON):
{
  "metadata": {
    "Event": "赛事名或?",
    "Site": "地点或?",
    "Date": "YYYY.MM.DD或?",
    "Round": "轮次或?",
    "White": "白方姓名(保留中文)",
    "Black": "黑方姓名(保留中文)",
    "Result": "1-0或0-1或1/2-1/2或*"
  },
  "moves": ["e4", "e5", "Nf3", "Nc6", ...],
  "move_boxes": [
    [0.12, 0.34, 0.18, 0.36],
    null,
    [0.12, 0.40, 0.18, 0.42]
  ]
}

5. **move_boxes 规则(用于自动标注对齐)**:
   - move_boxes 与 moves 一一对应，数量相同
   - 推荐更紧凑格式(减少 token, 更稳定):
     - move_boxes 是数组，与 moves 对齐：
       move_boxes: [ [x1,y1,x2,y2], null, [x1,y1,x2,y2], ... ]
   - 兼容旧格式(也可以):
     - move_boxes: [ {"i": 1, "box": [x1,y1,x2,y2]}, {"i": 2, "box": null}, ... ]
   - box 是手写着法(该步)在图片上的矩形框，格式为 [x1,y1,x2,y2]
   - 坐标为归一化比例(0~1)，相对于整张图片宽高
   - x1<x2, y1<y2
   - 如果某步无法定位，请返回 null

**重要**:
- 只返回 JSON，无其他文字(不要 markdown 代码块)
- 识别不出用 "?"
- 保留中文人名
""" 


def test_model_availability(api_key: str, base_url: str, model: str) -> dict:
    """
    测试特定模型是否真的可用,并测试视觉能力
    发送一个包含小图片的请求来真正验证视觉支持
    
    Returns:
        {
            'available': bool,
            'error': str  # 错误信息(如果有)
        }
    """
    try:
        base_url = base_url.rstrip('/')
        url = f"{base_url}/chat/completions"

        headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        }

        # Build an OCR-like vision test image with a random code.
        # This is harder to "guess" than a solid-color image, and works better for large models that spend tokens on reasoning.
        code = secrets.token_hex(3).upper()  # 6 hex chars
        img = Image.new("RGB", (320, 120), (255, 255, 255))
        draw = ImageDraw.Draw(img)
        try:
            font = load_font(72)  # defined later in the module
        except Exception:
            font = ImageFont.load_default()
        try:
            bb = draw.textbbox((0, 0), code, font=font)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
        except Exception:
            tw, th = draw.textsize(code, font=font)
        x = int((img.size[0] - tw) / 2)
        y = int((img.size[1] - th) / 2)
        draw.text((x, y), code, fill=(0, 0, 0), font=font)

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        test_image_base64 = base64.b64encode(buf.getvalue()).decode("utf-8")

        def extract_code(text: str) -> str:
            t = (text or "").upper()
            m = re.search(r"\b[0-9A-F]{6}\b", t)
            return m.group(0) if m else ""

        debug = {
            "request": {
                "url": url,
                "model": model,
                "expected_code": code,
                "message_types": ["text", "image_url"],
                "image_url_prefix": "data:image/png;base64," + test_image_base64[:20] + "...",
            },
            "response": {},
        }

        session = _new_requests_session()

        last_error = None
        for attempt, max_tokens in enumerate([512, 1024]):
            payload = {
                'model': model,
                'messages': [
                    {
                        'role': 'user',
                        'content': [
                            {
                                'type': 'text',
                                'text': (
                                    "Read the 6-character code shown in the image and reply with ONLY that code.\n"
                                    "Rules: output exactly 6 hex characters, uppercase, no punctuation, no extra words.\n"
                                    "Example: A1B2C3"
                                ),
                            },
                            {
                                'type': 'image_url',
                                'image_url': {
                                    'url': f'data:image/png;base64,{test_image_base64}'
                                }
                            }
                        ]
                    }
                ],
                'max_tokens': max_tokens,
                'temperature': 0.0,
            }
            debug["request"]["max_tokens"] = max_tokens
            debug["request"]["attempt"] = attempt + 1

            response = session.post(
                url,
                headers=headers,
                json=payload,
                timeout=45,
            )

            debug["response"]["status_code"] = response.status_code
            try:
                debug["response"]["content_type"] = response.headers.get("Content-Type", "")
            except Exception:
                debug["response"]["content_type"] = ""
            response_text = response.text or ""
            debug["response"]["text_preview"] = response_text[:2000]

            if response.status_code != 200:
                error_msg = response.text[:300] if response.text else f"HTTP {response.status_code}"
                if response.status_code == 429:
                    txt = response.text or ""
                    hint = "Rate limited / gateway busy. Please retry later."
                    if "Redis is busy" in txt or "BUSY Redis" in txt:
                        hint = "Gateway backend is busy (Redis busy). Please retry later."
                    error_msg = f"{hint}\n{txt[:240]}"
                return {
                    'available': False,
                    'error': f"HTTP {response.status_code}\n{error_msg}",
                    "debug": debug,
                }

            try:
                data = response.json()
            except Exception:
                return {
                    'available': False,
                    'error': f"无法解析响应: {response.text[:200]}",
                    "debug": debug,
                }

            try:
                debug["response"]["json_preview"] = json.dumps(data, ensure_ascii=False)[:2000]
            except Exception:
                debug["response"]["json_preview"] = ""

            if isinstance(data, dict) and isinstance(data.get("error"), dict) and data["error"].get("message"):
                return {
                    "available": False,
                    "error": f"API error (HTTP 200): {data['error'].get('message')[:300]}",
                    "debug": debug,
                }

            if 'choices' not in data or not data['choices']:
                return {
                    'available': False,
                    'error': f"响应格式异常: {str(data)[:200]}",
                    "debug": debug,
                }

            first_choice = data['choices'][0] if isinstance(data['choices'][0], dict) else {}
            message = first_choice.get('message', {}) if isinstance(first_choice.get('message', {}), dict) else {}
            content = message.get('content', '') or ""
            reasoning_content = message.get('reasoning_content', '') or ""
            finish_reason = first_choice.get('finish_reason', 'unknown')

            debug["response"]["finish_reason"] = finish_reason
            debug["response"]["content_len"] = len(content or "")
            debug["response"]["reasoning_content_len"] = len(reasoning_content or "")
            try:
                debug["response"]["choice0_preview"] = json.dumps(first_choice, ensure_ascii=False)[:2000]
            except Exception:
                debug["response"]["choice0_preview"] = str(first_choice)[:2000]

            combined = (content.strip() + "\n" + reasoning_content.strip()).strip()
            got = extract_code(combined)
            debug["response"]["extracted_code"] = got

            if got == code:
                warn = None
                if not content.strip() and reasoning_content.strip():
                    warn = "Gateway returned output in `reasoning_content` while `content` is empty."
                return {
                    'available': True,
                    'error': None,
                    'warning': warn,
                    'debug': debug,
                }

            # Retry once if it looks truncated or empty.
            if attempt == 0 and finish_reason == "length":
                last_error = f"finish_reason=length; extracted_code={got or '<none>'}"
                continue

            last_error = f"expected {code}, got {got or '<none>'}"
            break

        return {
            "available": False,
            "error": f"Vision test failed: {last_error or 'no output'}",
            "debug": debug,
        }

    except Exception as e:
        return {
            'available': False,
            'error': str(e)[:200],
            "debug": {"exception": str(e)},
        }


def _extract_openai_compatible_message_text(message: dict) -> str:
    """
    Some OpenAI-compatible gateways return output in non-standard fields like `reasoning_content`.
    Prefer `content`, fallback to `reasoning_content`.
    """
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, str) and content.strip():
        return content
    reasoning = message.get("reasoning_content")
    if isinstance(reasoning, str) and reasoning.strip():
        return reasoning
    return ""


def apply_edits_to_moves(base_moves: list, edits: list) -> tuple[list, list]:
    """
    Apply edit patches without changing the move count.

    Returns (updated_moves, applied_details).
    applied_details: list of dicts {idx, round, side, old, new, applied(bool)}
    """
    updated = list(base_moves or [])
    details = []
    for e in (edits or []):
        if not isinstance(e, dict):
            continue
        move = str(e.get("move", "")).strip()
        if not move:
            continue

        ply = e.get("ply")
        rnd = e.get("round")
        side = str(e.get("side", "")).strip()

        idx = None
        if ply is not None:
            try:
                idx = int(ply) - 1
            except Exception:
                idx = None
        elif rnd is not None and side:
            try:
                r = int(rnd)
                side_norm = side.strip().lower()
                if side_norm in ("w", "white", "white-side", "white_move", "wh", "白", "白方"):
                    idx = 2 * (r - 1)
                elif side_norm in ("b", "black", "black-side", "black_move", "bl", "黑", "黑方"):
                    idx = 2 * (r - 1) + 1
            except Exception:
                idx = None

        applied = False
        old = ""
        new = normalize_move(move)
        if idx is not None and 0 <= idx < len(updated):
            old = str(updated[idx])
            if old != new:
                updated[idx] = new
            applied = True

        details.append(
            {
                "idx": idx,
                "round": rnd,
                "side": side,
                "old": old,
                "new": new,
                "applied": applied,
            }
        )

    return updated, details


# ===================== 工具函数 =====================

def compress_image(image_bytes: bytes, max_size: int = 1024, quality: int = 85) -> bytes:
    """
    压缩图片以减小文件大小
    
    Args:
        image_bytes: 原始图片字节
        max_size: 最大边长 (像素)
        quality: JPEG 质量 (1-100)
    
    Returns:
        压缩后的图片字节
    """
    try:
        # 打开图片
        img = Image.open(io.BytesIO(image_bytes))
        
        # 转换为 RGB (如果是 RGBA 或其他格式)
        if img.mode in ('RGBA', 'LA', 'P'):
            background = Image.new('RGB', img.size, (255, 255, 255))
            if img.mode == 'P':
                img = img.convert('RGBA')
            background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
            img = background
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        
        # 计算新尺寸
        width, height = img.size
        if max(width, height) > max_size:
            ratio = max_size / max(width, height)
            new_width = int(width * ratio)
            new_height = int(height * ratio)
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # 保存为 JPEG
        output = io.BytesIO()
        img.save(output, format='JPEG', quality=quality, optimize=True)
        compressed_bytes = output.getvalue()
        
        # 如果压缩后反而更大,返回原图
        if len(compressed_bytes) > len(image_bytes):
            return image_bytes
        
        return compressed_bytes
        
    except Exception as e:
        # 压缩失败,返回原图
        return image_bytes


def normalize_image_bytes(image_bytes: bytes) -> bytes:
    """
    Normalize image bytes so that the model and the UI see the same orientation/geometry.
    This reduces move_boxes misalignment caused by EXIF orientation in photos.

    - Applies EXIF transpose
    - Re-encodes to remove EXIF orientation metadata
    - Preserves PNG vs JPEG when possible
    """
    if not image_bytes:
        return b""
    try:
        img = Image.open(io.BytesIO(image_bytes))
        fmt = (img.format or "").upper()

        # Avoid re-encoding unless we must fix EXIF orientation, to preserve sharpness.
        try:
            exif = img.getexif()
            orientation = int(exif.get(274, 1)) if exif else 1  # 274 = Orientation
        except Exception:
            orientation = 1

        if fmt != "PNG" and orientation == 1:
            return image_bytes

        img = ImageOps.exif_transpose(img)

        if fmt == "PNG":
            out_fmt = "PNG"
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")
        else:
            out_fmt = "JPEG"
            if img.mode != "RGB":
                img = img.convert("RGB")

        buf = io.BytesIO()
        if out_fmt == "JPEG":
            img.save(buf, format="JPEG", quality=98, optimize=True)
        else:
            img.save(buf, format="PNG", optimize=True)
        return buf.getvalue()
    except Exception:
        return image_bytes


def load_font(size: int) -> ImageFont.ImageFont:
    """
    Try to load a readable font on both Windows/Linux. Falls back to PIL default.
    """
    candidates = []
    if os.name == "nt":
        win_dir = os.environ.get("WINDIR", r"C:\Windows")
        candidates.extend([
            os.path.join(win_dir, "Fonts", "msyh.ttc"),      # Microsoft YaHei
            os.path.join(win_dir, "Fonts", "msyhbd.ttc"),
            os.path.join(win_dir, "Fonts", "simsun.ttc"),
            os.path.join(win_dir, "Fonts", "simhei.ttf"),
            os.path.join(win_dir, "Fonts", "arial.ttf"),
        ])
    candidates.extend([
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ])

    for path in candidates:
        try:
            if path and os.path.exists(path):
                return ImageFont.truetype(path, size)
        except Exception:
            continue

    try:
        return ImageFont.truetype("arial.ttf", size)
    except Exception:
        return ImageFont.load_default()


def _infer_box_denoms(raw_boxes: list, img_w: int | None, img_h: int | None) -> tuple[float, float]:
    """
    Infer coordinate units for model-returned boxes.
    Supports:
      - normalized 0..1
      - percent 0..100
      - pixel in original image space
      - pixel in a resized square space (e.g. 1024x1024)
    Returns (denom_x, denom_y) where normalized = value/denom.
    """
    xs: list[float] = []
    ys: list[float] = []

    def add_box(b):
        if not isinstance(b, (list, tuple)) or len(b) != 4:
            return
        try:
            xs.extend([float(b[0]), float(b[2])])
            ys.extend([float(b[1]), float(b[3])])
        except Exception:
            return

    for item in raw_boxes or []:
        if item is None:
            continue
        if isinstance(item, (list, tuple)):
            add_box(item)
        elif isinstance(item, dict):
            add_box(item.get("box"))

    if not xs or not ys:
        return 1.0, 1.0

    max_x = max(xs)
    max_y = max(ys)

    # Normalized already.
    if max_x <= 1.5 and max_y <= 1.5:
        return 1.0, 1.0

    # Percent.
    if max_x <= 110 and max_y <= 110:
        return 100.0, 100.0

    iw = int(img_w or 0)
    ih = int(img_h or 0)

    # Common resized-square spaces used by gateways (heuristic).
    if iw > 0 and ih > 0:
        # If the image is significantly larger than the reported max coords, it's likely
        # that the model returned pixel coords in a resized space (often ~1024).
        if (max_x <= 1100 and max_y <= 1100) and (iw >= int(max_x * 1.35) or ih >= int(max_y * 1.35)):
            return 1024.0, 1024.0
        if (max_x <= 2200 and max_y <= 2200) and (iw >= int(max_x * 1.35) or ih >= int(max_y * 1.35)):
            return 2048.0, 2048.0

        # Pixel in original image space.
        if max_x <= iw * 1.05 and max_y <= ih * 1.05:
            return float(iw), float(ih)

    # Fallback: treat as percent-like if it looks smallish, else treat as normalized.
    if max_x <= 200 and max_y <= 200:
        return 100.0, 100.0
    return max(max_x, 1.0), max(max_y, 1.0)


def _normalize_box_value(v, denom: float) -> float | None:
    try:
        fv = float(v)
    except Exception:
        return None
    if denom <= 0:
        return None
    nv = fv / float(denom)
    return max(0.0, min(1.0, nv))


def _parse_move_boxes(result: dict, moves: list, image_bytes: bytes | None = None) -> list:
    """
    Parse model-returned move boxes. Returns list aligned to moves with either
    [x1,y1,x2,y2] (0..1) or None.
    """
    if not isinstance(result, dict):
        return []
    raw = result.get("move_boxes")
    if not isinstance(raw, list) or not moves:
        return []

    img_w = None
    img_h = None
    if image_bytes:
        try:
            im = Image.open(io.BytesIO(image_bytes))
            img_w, img_h = im.size
        except Exception:
            img_w, img_h = None, None

    denom_x, denom_y = _infer_box_denoms(raw, img_w, img_h)

    # New compact format: move_boxes is aligned array: [ [x1,y1,x2,y2] | null, ... ]
    if raw and (raw[0] is None or isinstance(raw[0], (list, tuple))):
        boxes = []
        for j in range(len(moves)):
            item = raw[j] if j < len(raw) else None
            if not item:
                boxes.append(None)
                continue
            if isinstance(item, (list, tuple)) and len(item) == 4:
                x1 = _normalize_box_value(item[0], denom_x)
                y1 = _normalize_box_value(item[1], denom_y)
                x2 = _normalize_box_value(item[2], denom_x)
                y2 = _normalize_box_value(item[3], denom_y)
                if None in (x1, y1, x2, y2) or x2 <= x1 or y2 <= y1:
                    boxes.append(None)
                else:
                    boxes.append([x1, y1, x2, y2])
            else:
                boxes.append(None)
        return boxes

    # Legacy format: list of {"i": 1, "box": [x1,y1,x2,y2]}
    by_i = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        i = item.get("i")
        box = item.get("box")
        try:
            idx = int(i)
        except Exception:
            continue
        if not box:
            by_i[idx] = None
            continue
        if isinstance(box, (list, tuple)) and len(box) == 4:
            x1 = _normalize_box_value(box[0], denom_x)
            y1 = _normalize_box_value(box[1], denom_y)
            x2 = _normalize_box_value(box[2], denom_x)
            y2 = _normalize_box_value(box[3], denom_y)
            if None in (x1, y1, x2, y2) or x2 <= x1 or y2 <= y1:
                continue
            by_i[idx] = [x1, y1, x2, y2]

    return [by_i.get(j) for j in range(1, len(moves) + 1)]


def render_moves_overlay_boxes_png(image_bytes: bytes, moves: list, boxes: list) -> bytes:
    """
    Render moves next to the detected handwritten boxes (avoid covering ink).
    boxes: list aligned to moves, each is [x1,y1,x2,y2] normalized or None.
    """
    if not image_bytes:
        return b""
    if not moves or not boxes or len(boxes) != len(moves):
        return b""

    base = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
    w, h = base.size
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    def draw_tag(x, y, text, font, is_white_move):
        color = (220, 0, 0) if is_white_move else (0, 102, 255)
        draw.text((x, y), text, fill=(*color, 255), font=font)

    for i, move in enumerate(moves):
        b = boxes[i]
        if not b:
            continue
        x1n, y1n, x2n, y2n = b
        x1 = x1n * w
        y1 = y1n * h
        x2 = x2n * w
        y2 = y2n * h

        box_h = max(10.0, y2 - y1)
        font_size = int(max(10, min(16, box_h * 0.45)))
        font = load_font(font_size)

        # Place on the right side of the handwritten box (outside) with fallback to keep inside bounds.
        is_white_move = (i + 1) % 2 == 1
        text = str(move)

        # Measure once using a tentative position
        tb = draw.textbbox((0, 0), text, font=font)
        tw = tb[2] - tb[0]
        th = tb[3] - tb[1]
        pad = max(4, int(font_size * 0.6))

        # Right-side anchor (vertically centered)
        cx = int(x2 + pad)
        cy = int(y1 + (box_h - th) / 2)

        # If out of bounds, keep outside box as much as possible
        if cx + tw > w - 2:
            cx = int(x1 - pad - tw)

        cx = max(2, min(w - tw - 2, cx))
        cy = max(2, min(h - th - 2, cy))

        draw_tag(cx, cy, text, font, is_white_move)

    composed = Image.alpha_composite(base, overlay).convert("RGB")
    buf = io.BytesIO()
    composed.save(buf, format="PNG")
    return buf.getvalue()


_COMPONENT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "components", "move_overlay_editor")
_move_overlay_editor = components.declare_component("move_overlay_editor", path=_COMPONENT_DIR)


def move_overlay_editor(image_bytes: bytes, moves: list, boxes: list, key: str = "move_overlay_editor"):
    """
    Interactive overlay editor: show tags near detected handwritten move boxes.
    Returns dict like {"moves": [...]} when edited.
    """
    if not image_bytes:
        return None
    try:
        img = Image.open(io.BytesIO(image_bytes))
        fmt = (img.format or "").upper()
    except Exception:
        fmt = ""

    mime = "image/png" if fmt == "PNG" else "image/jpeg"
    data_url = f"data:{mime};base64,{base64.b64encode(image_bytes).decode('ascii')}"
    return _move_overlay_editor(image=data_url, moves=moves, boxes=boxes, key=key, default={"moves": moves})


def reset_recognition_state(*, increment_run: bool = False):
    """
    Clear previous recognition outputs (moves/boxes/analysis/overlays) from session_state.
    Keeps provider/model/API settings and overlay preferences.
    """
    if increment_run:
        st.session_state["recognition_run"] = int(st.session_state.get("recognition_run", 0)) + 1

    keys_to_clear = {
        "ocr_result",
        "processing_done",
        "moves_original",
        "moves_corrections",
        "move_boxes",
        "valid_moves",
        "annotated_png_bytes",
        "pending_recognition",
        "ai_chat_history",
        "ai_pending_proposal",
        "ai_chat_input",
        "user_confirmed_full_game",
        "user_confirmed_sig",
        "user_accepted_unverified",
        "user_accepted_sig",
    }

    for k in list(st.session_state.keys()):
        if (
            k in keys_to_clear
            or k.startswith("move_edit_")
            or k.startswith("move_overlay_editor")
            or k == "bulk_edit_moves"
        ):
            try:
                del st.session_state[k]
            except Exception:
                pass


def render_moves_overlay_png(image_bytes: bytes, moves: list, layout: dict) -> bytes:
    """
    Render recognized moves onto the original image and return PNG bytes.

    layout keys (all optional):
      mode: 'scoresheet' | 'sequential'
      x_white_pct, x_black_pct, x_white2_pct, x_black2_pct: 0-100
      y_start_pct: 0-100
      row_height_pct: 0-20
      wrap_rows: int (0 disables)
      font_size: int
      box_alpha: 0-255
      max_rows: int
      show_numbers: bool
    """
    if not image_bytes:
        return b""

    image = Image.open(io.BytesIO(image_bytes))
    base = image.convert("RGBA")
    w, h = base.size

    mode = layout.get("mode", "scoresheet")
    x_white = int(w * (layout.get("x_white_pct", 55) / 100.0))
    x_black = int(w * (layout.get("x_black_pct", 72) / 100.0))
    x_white2 = int(w * (layout.get("x_white2_pct", 55) / 100.0))
    x_black2 = int(w * (layout.get("x_black2_pct", 72) / 100.0))
    y_start = int(h * (layout.get("y_start_pct", 12) / 100.0))
    row_height = max(14, int(h * (layout.get("row_height_pct", 3.0) / 100.0)))
    wrap_rows = int(layout.get("wrap_rows", 0) or 0)

    font_size = int(layout.get("font_size", max(14, int(h * 0.018))))
    font_size = max(10, min(16, font_size))
    font = load_font(font_size)

    max_rows = int(layout.get("max_rows", 40))
    show_numbers = bool(layout.get("show_numbers", False))

    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    def draw_tagged_text(x: int, y: int, text: str, color_rgb):
        if not text:
            return
        draw.text((x, y), text, fill=(*color_rgb, 255), font=font)

    # Colors: white move = red, black move = blue
    c_white = (220, 0, 0)
    c_black = (0, 102, 255)

    if mode == "sequential":
        x = x_white
        for i, move in enumerate(moves[: max_rows * 2]):
            move_num = i + 1
            y = y_start + i * row_height
            if y > h - row_height:
                break
            color = c_white if move_num % 2 == 1 else c_black
            text = f"{move_num}. {move}" if show_numbers else str(move)
            draw_tagged_text(x, y, text, color)
    else:
        # Scoresheet mode: 1 row = (white, black)
        rows = min(max_rows, (len(moves) + 1) // 2)
        for row_idx in range(rows):
            ply_white = row_idx * 2
            ply_black = row_idx * 2 + 1

            row_number = row_idx + 1
            in_second_block = wrap_rows > 0 and row_number > wrap_rows
            block_row = row_number if not in_second_block else (row_number - wrap_rows)

            y = y_start + (block_row - 1) * row_height
            if y > h - row_height:
                break

            wx = x_white2 if in_second_block else x_white
            bx = x_black2 if in_second_block else x_black

            white_move = moves[ply_white] if ply_white < len(moves) else ""
            black_move = moves[ply_black] if ply_black < len(moves) else ""

            if show_numbers:
                num_text = f"{row_number}."
                draw_tagged_text(max(0, wx - int(font_size * 1.8)), y, num_text, (80, 80, 80))

            draw_tagged_text(wx, y, str(white_move), c_white)
            draw_tagged_text(bx, y, str(black_move), c_black)

    composed = Image.alpha_composite(base, overlay).convert("RGB")
    buf = io.BytesIO()
    composed.save(buf, format="PNG")
    return buf.getvalue()


def calculate_similarity(str1: str, str2: str) -> float:
    """计算两个字符串的相似度 (0-1)"""
    return SequenceMatcher(None, str1.lower(), str2.lower()).ratio()


def normalize_move(move_str: str) -> str:
    """
    标准化着法字符串:
    - 数字 0 → 字母 O (王车易位)
    - 移除多余空格
    """
    move_str = (move_str or "").strip()
    # Remove internal whitespace (OCR sometimes inserts spaces)
    move_str = re.sub(r"\s+", "", move_str)
    # Normalize common symbols
    move_str = move_str.replace("×", "x").replace("–", "-").replace("—", "-").replace("−", "-")
    # 处理王车易位: 0-0 → O-O
    if '0-0-0' in move_str:
        move_str = move_str.replace('0-0-0', 'O-O-O')
    elif '0-0' in move_str:
        move_str = move_str.replace('0-0', 'O-O')
    return move_str


def _simplify_san(s: str) -> str:
    """Simplify SAN/UCI-like strings to improve fuzzy matching."""
    if not s:
        return ""
    s = s.strip()
    # Common OCR confusions
    s = s.replace("0-0-0", "O-O-O").replace("0-0", "O-O")
    s = s.replace("×", "x").replace("–", "-").replace("—", "-").replace("−", "-")
    # Remove check/mate markers and annotations
    for ch in ["+", "#", "!", "?"]:
        s = s.replace(ch, "")
    return s.strip()


def _remove_disambiguation_from_san(s: str) -> str:
    """
    Remove SAN disambiguation (file/rank) for piece moves to help match
    ambiguous inputs like "Ra8" against legal SAN like "Raa8"/"R1a8".
    """
    s = (s or "").strip()
    m = re.match(r"^([KQRBN])([a-h1-8]{0,2})(x?)([a-h][1-8])(.*)$", s)
    if m and m.group(2):
        return f"{m.group(1)}{m.group(3)}{m.group(4)}{m.group(5)}"
    return s


def pawn_capture_shorthand_candidates(token: str, board: chess.Board) -> list[str]:
    """
    For handwritten pawn-capture shorthand like "cd" / "cd5", return all legal SAN candidates
    in the current position.

    Example:
      - "cd"  -> ["cxd4", "cxd5"] (if both are legal)
      - "cd5" -> ["cxd5"] (if legal)
    """
    tok = (token or "").strip()
    tok = _simplify_san(normalize_move(tok)).lower()
    m2 = re.fullmatch(r"([a-h])([a-h])", tok)
    m3 = re.fullmatch(r"([a-h])([a-h])([1-8])", tok)
    if not (m2 or m3):
        return []
    ff = m2.group(1) if m2 else m3.group(1)
    tf = m2.group(2) if m2 else m3.group(2)
    if ff == tf:
        return []
    to_rank = int(m3.group(3)) if m3 else None

    from_file = ord(ff) - ord("a")
    to_file = ord(tf) - ord("a")

    out: list[str] = []
    for mv in list(board.legal_moves):
        try:
            piece = board.piece_at(mv.from_square)
            if not piece or piece.piece_type != chess.PAWN:
                continue
            if not board.is_capture(mv):
                continue
            if chess.square_file(mv.from_square) != from_file:
                continue
            if chess.square_file(mv.to_square) != to_file:
                continue
            if to_rank is not None and chess.square_rank(mv.to_square) != (to_rank - 1):
                continue
            out.append(board.san(mv))
        except Exception:
            continue

    return sorted(set(out))


def find_best_match(ocr_move: str, board: chess.Board) -> tuple:
    """
    在合法着法列表中寻找与 OCR 结果最相似的着法
    
    Returns:
        (best_move, similarity_score)
    """
    ocr_move = _simplify_san(normalize_move(ocr_move))
    legal_moves = list(board.legal_moves)

    # Support pawn-capture shorthand seen in handwritten scoresheets.
    # Example: "cxd4" is sometimes written as "cd" (from c-file to d-file capture).
    m2 = re.fullmatch(r"([a-h])([a-h])", (ocr_move or "").lower())
    m3 = re.fullmatch(r"([a-h])([a-h])([1-8])", (ocr_move or "").lower())
    if (m2 or m3) and (m2.group(1) != m2.group(2) if m2 else m3.group(1) != m3.group(2)):
        from_file_ch = m2.group(1) if m2 else m3.group(1)
        to_file_ch = m2.group(2) if m2 else m3.group(2)
        to_rank = int(m3.group(3)) if m3 else None

        from_file = ord(from_file_ch) - ord("a")
        to_file = ord(to_file_ch) - ord("a")
        candidates = []
        for mv in legal_moves:
            try:
                piece = board.piece_at(mv.from_square)
                if not piece or piece.piece_type != chess.PAWN:
                    continue
                if not board.is_capture(mv):
                    continue
                if chess.square_file(mv.from_square) != from_file:
                    continue
                if chess.square_file(mv.to_square) != to_file:
                    continue
                if to_rank is not None and chess.square_rank(mv.to_square) != (to_rank - 1):
                    continue
                candidates.append(mv)
            except Exception:
                continue
        if len(candidates) == 1:
            try:
                return board.san(candidates[0]), 0.99
            except Exception:
                pass
    
    best_move = None
    best_score = 0.0
    
    # 优先匹配 SAN
    for move in legal_moves:
        try:
            san = board.san(move)
            san_s = _simplify_san(san)
            score = calculate_similarity(ocr_move, san_s)

            # Also compare against shorthand forms for pawn captures (e.g., "bc" for "bxc3").
            try:
                piece = board.piece_at(move.from_square)
                if piece and piece.piece_type == chess.PAWN and board.is_capture(move):
                    ff = chr(ord("a") + chess.square_file(move.from_square))
                    tf = chr(ord("a") + chess.square_file(move.to_square))
                    tr = str(chess.square_rank(move.to_square) + 1)
                    score = max(score, calculate_similarity(ocr_move, ff + tf))
                    score = max(score, calculate_similarity(ocr_move, ff + tf + tr))
            except Exception:
                pass
            if score > best_score:
                best_score = score
                best_move = move
        except:
            pass
    
    # 如果没有好的匹配,尝试 UCI
    if best_score < 0.6:
        for move in legal_moves:
            uci = move.uci()
            score = calculate_similarity(ocr_move, _simplify_san(uci))
            if score > best_score:
                best_score = score
                best_move = move
    
    if best_move is None:
        return None, best_score
    try:
        return board.san(best_move), best_score
    except Exception:
        return None, best_score


def validate_and_fix_moves(moves: list, lang: str = 'zh') -> dict:
    """
    验证和修正着法序列
    
    Returns:
        {
            'valid_moves': [...],      # 修正后的合法着法
            'warnings': [...]           # 警告信息列表
        }
    """
    board = chess.Board()
    input_moves = list(moves or [])
    corrected_moves = [normalize_move(m) for m in input_moves]
    valid_moves = []
    warnings = []
    stopped_at = None  # {"ply": int, "round": int, "side": "W/B/白/黑", "move": str, "reason": str}
    
    for idx, move_str in enumerate(corrected_moves):
        move_number = idx + 1
        round_number = (idx // 2) + 1
        side = ('白' if idx % 2 == 0 else '黑') if lang == 'zh' else ('W' if idx % 2 == 0 else 'B')
        
        try:
            # 尝试直接推入
            board.push_san(move_str)
            valid_moves.append(move_str)
            
        except chess.InvalidMoveError:
            err_kind = "invalid"
        except chess.AmbiguousMoveError:
            err_kind = "ambiguous"
        except chess.IllegalMoveError:
            err_kind = "illegal"
        except Exception:
            err_kind = "other"

        if "err_kind" in locals():
            # 着法无法推入,触发自动修正/人工检查
            legal_moves = list(board.legal_moves)
            
            if not legal_moves:
                if lang == 'zh':
                    warning = f"\u26a0\ufe0f \u7b2c {round_number} \u56de\u5408{side} '{move_str}': \u65e0\u5408\u6cd5\u7740\u6cd5\u53ef\u9009 (\u6e38\u620f\u53ef\u80fd\u5df2\u7ed3\u675f)"
                else:
                    warning = f"\u26a0\ufe0f Round {round_number}{side} '{move_str}': No legal moves available (game may have ended)"
                warnings.append(warning)
                stopped_at = {
                    "ply": move_number,
                    "round": round_number,
                    "side": side,
                    "move": move_str,
                    "reason": "no_legal_moves",
                }
                break

            # Ambiguous SAN: don't \"auto-correct\" to a different move; provide disambiguated options.
            if err_kind == "ambiguous":
                target = _simplify_san(normalize_move(move_str))
                candidates = []
                for mv in legal_moves:
                    try:
                        san = board.san(mv)
                        if _simplify_san(_remove_disambiguation_from_san(san)) == target:
                            candidates.append(san)
                    except Exception:
                        continue
                options = candidates[:10] if candidates else [board.san(m) for m in legal_moves[:10]]
                available = ", ".join(options)
                if lang == "zh":
                    warning = (
                        f"\u274c \u7b2c {round_number} \u56de\u5408{side} '{move_str}': \u7740\u6cd5\u6709\u6b67\u4e49(\u9700\u8981\u6d88\u6b67\uff0c\u4f8b\u5982 Raa8)\uff0c\u8bf7\u624b\u52a8\u9009\u62e9/\u4fee\u6b63"
                        + "\n"
                        + f"   \u53ef\u9009\u7740\u6cd5: {available}"
                    )
                else:
                    warning = (
                        f"\u274c Round {round_number}{side} '{move_str}': Ambiguous SAN (needs disambiguation), please choose/correct manually"
                        + "\n"
                        + f"   Available moves: {available}"
                    )
                warnings.append(warning)
                stopped_at = {
                    "ply": move_number,
                    "round": round_number,
                    "side": side,
                    "move": move_str,
                    "reason": "ambiguous_san",
                }
                break
             
            # Pawn-capture shorthand (e.g., "cd"/"cd5") can be ambiguous if multiple pawns can capture
            # from the same file to the same target file (e.g., cxd4 vs cxd5). In that case, don't guess.
            best_match = None
            similarity = 0.0
            if err_kind == "invalid":
                sh_opts = pawn_capture_shorthand_candidates(move_str, board)
                if sh_opts:
                    if len(sh_opts) == 1:
                        best_match, similarity = sh_opts[0], 0.99
                    else:
                        available = ", ".join(sh_opts)
                        if lang == "zh":
                            warning = f"❌ 第 {round_number} 回合{side} '{move_str}': 兵斜吃简写无法唯一确定，请选择/补全（例如：cxd4 或 cxd5）"
                            warning += "\n" + f"   可选着法: {available}"
                        else:
                            warning = f"❌ Round {round_number}{side} '{move_str}': Pawn-capture shorthand is ambiguous, please choose/disambiguate"
                            warning += "\n" + f"   Available moves: {available}"
                        warnings.append(warning)
                        stopped_at = {
                            "ply": move_number,
                            "round": round_number,
                            "side": side,
                            "move": move_str,
                            "reason": "shorthand_ambiguous",
                        }
                        break

            # 寻找最佳匹配
            if not best_match:
                best_match, similarity = find_best_match(move_str, board)
             
            threshold = 0.85 if err_kind == "illegal" else 0.5
            if best_match and similarity > threshold:  # 相似度阈值
                try:
                    board.push_san(best_match)
                    valid_moves.append(best_match)
                    corrected_moves[idx] = best_match
                    sim_txt = f"{similarity:.2%}"
                    if lang == 'zh':
                        prefix = "\u2705 " if err_kind == "invalid" else "\u26a0\ufe0f "
                        hint = "" if err_kind == "invalid" else "\uff08\u539f\u7740\u6cd5\u5728\u5f53\u524d\u5c40\u9762\u4e2d\u4e0d\u5408\u6cd5\uff0c\u8f83\u9ad8\u76f8\u4f3c\u5ea6\u65f6\u624d\u4f1a\u5c1d\u8bd5\u81ea\u52a8\u4fee\u6b63\uff09"
                        warning = f"\U0001f527 \u7b2c {round_number} \u56de\u5408{side}: '{move_str}' \u2192 \u5df2\u81ea\u52a8\u4fee\u6b63\u4e3a '{best_match}' (\u76f8\u4f3c\u5ea6: {sim_txt}){hint}"
                    else:
                        hint = "" if err_kind == "invalid" else " (original move is illegal in current position; only auto-corrected when very similar)"
                        warning = f"\U0001f527 Round {round_number}{side}: '{move_str}' \u2192 auto-corrected to '{best_match}' (similarity: {sim_txt}){hint}"
                    warnings.append(warning)
                except:
                    if lang == 'zh':
                        warning = f"\u274c \u7b2c {round_number} \u56de\u5408{side} '{move_str}': \u81ea\u52a8\u4fee\u6b63\u5931\u8d25,\u8bf7\u624b\u52a8\u68c0\u67e5"
                    else:
                        warning = f"\u274c Round {round_number}{side} '{move_str}': Auto-correction failed, please check manually"
                    warnings.append(warning)
                    stopped_at = {
                        "ply": move_number,
                        "round": round_number,
                        "side": side,
                        "move": move_str,
                        "reason": "auto_correct_failed",
                    }
                    break
            else:
                # 相似度太低/不适合自动修正: 提示人工检查
                available = ', '.join([board.san(m) for m in legal_moves[:10]])
                if lang == 'zh':
                    if err_kind == "illegal":
                        warning = (
                            f"\u274c \u7b2c {round_number} \u56de\u5408{side} '{move_str}': \u5728\u5f53\u524d\u63a8\u6f14\u5c40\u9762\u4e2d\u4e0d\u5408\u6cd5\uff08\u5f88\u53ef\u80fd\u662f\u4e4b\u524d\u67d0\u6b65\u8bc6\u522b\u9519\u8bef\u5bfc\u81f4\u5c40\u9762\u504f\u79fb\uff09\uff0c\u8bf7\u624b\u52a8\u4fee\u6b63/\u56de\u6eaf\u66f4\u65e9\u56de\u5408"
                        )
                    else:
                        warning = f"\u274c \u7b2c {round_number} \u56de\u5408{side} '{move_str}': \u65e0\u6cd5\u89e3\u6790/\u8bc6\u522b,\u8bf7\u624b\u52a8\u4fee\u6b63"
                    warning += "\n" + f"   \u53ef\u9009\u7740\u6cd5: {available}"
                else:
                    if err_kind == "illegal":
                        warning = f"\u274c Round {round_number}{side} '{move_str}': Illegal in current reconstructed position (earlier divergence likely), please correct/backtrack"
                    else:
                        warning = f"\u274c Round {round_number}{side} '{move_str}': Cannot parse/recognize, please correct manually"
                    warning += "\n" + f"   Available moves: {available}"
                warnings.append(warning)
                stopped_at = {
                    "ply": move_number,
                    "round": round_number,
                    "side": side,
                    "move": move_str,
                    "reason": "illegal_in_position" if err_kind == "illegal" else "cannot_recognize",
                }
                break
            try:
                del err_kind
            except Exception:
                pass
    
    return {
        'valid_moves': valid_moves,
        'warnings': warnings,
        "stopped_at": stopped_at,
        "corrected_moves": corrected_moves,
    }


def check_moves_legality(moves: list, lang: str = "zh") -> dict:
    """
    Strict legality check for the full move list (no auto-fix, no early break on warnings).
    Returns {"ok": bool, "failed_at": {...} or None}
    """
    board = chess.Board()
    for idx, move_str in enumerate(moves or []):
        round_number = (idx // 2) + 1
        side = ('白' if idx % 2 == 0 else '黑') if lang == 'zh' else ('W' if idx % 2 == 0 else 'B')
        move_str = normalize_move(move_str)
        try:
            board.push_san(move_str)
        except chess.InvalidMoveError as e:
            reason = "invalid_san"
            err = str(e)
        except chess.AmbiguousMoveError as e:
            reason = "ambiguous_san"
            err = str(e)
        except chess.IllegalMoveError as e:
            reason = "illegal_in_position"
            err = str(e)
        except Exception as e:
            reason = "error"
            err = str(e)
            return {
                "ok": False,
                "failed_at": {
                    "round": round_number,
                    "side": side,
                    "move": move_str,
                    "reason": reason,
                    "error": (err or "")[:200],
                },
            }
    return {"ok": True, "failed_at": None}


def analyze_failure(moves: list, ply: int, lang: str = "zh") -> dict:
    """
    Analyze why a move at a given ply fails under chess rules.
    Returns a dict with board snapshot + parsed reason + disambiguation candidates.
    """
    mv_list = list(moves or [])
    ply = int(ply or 0)
    if ply <= 0 or ply > len(mv_list):
        return {}

    board = chess.Board()
    for i in range(ply - 1):
        try:
            board.push_san(normalize_move(mv_list[i]))
        except Exception:
            break

    move_str = normalize_move(mv_list[ply - 1])
    info = {
        "ply": ply,
        "round": (ply - 1) // 2 + 1,
        "side": ("白" if (ply - 1) % 2 == 0 else "黑") if lang == "zh" else ("W" if (ply - 1) % 2 == 0 else "B"),
        "move": move_str,
        "fen": board.fen(),
        "board_unicode": board.unicode(borders=True),
        "reason": "unknown",
        "error": "",
        "candidates": [],
        "legal_moves_preview": [],
    }

    legal_sans = []
    for m in list(board.legal_moves)[:80]:
        try:
            legal_sans.append(board.san(m))
        except Exception:
            continue
    info["legal_moves_preview"] = legal_sans[:20]

    try:
        # parse_san succeeds only when the SAN is legal and unambiguous in this position.
        m = board.parse_san(move_str)
        info["reason"] = "ok"
        info["uci"] = m.uci()
        return info
    except chess.AmbiguousMoveError as e:
        info["reason"] = "ambiguous_san"
        info["error"] = str(e)[:200]
    except chess.IllegalMoveError as e:
        info["reason"] = "illegal_in_position"
        info["error"] = str(e)[:200]
    except chess.InvalidMoveError as e:
        info["reason"] = "invalid_san"
        info["error"] = str(e)[:200]
    except Exception as e:
        info["reason"] = "error"
        info["error"] = str(e)[:200]

    # Suggest disambiguation candidates for piece moves like "Ra8" -> ["Raa8", "R1a8", ...]
    target = _simplify_san(_remove_disambiguation_from_san(move_str))
    candidates = []
    for san in legal_sans:
        if _simplify_san(_remove_disambiguation_from_san(san)) == target:
            candidates.append(san)
    info["candidates"] = candidates[:10]
    return info


def parse_manual_review_warning(warning: str) -> dict | None:
    """
    Parse a warning that contains suggested legal moves.
    Supports both zh/en message formats produced by validate_and_fix_moves().

    Returns:
      {"round": int, "side": "W"/"B", "move": str, "options": [str, ...]}
    """
    if not isinstance(warning, str):
        return None

    w = warning.strip()

    m_zh = re.search(r"第\s*(\d+)\s*回合(白|黑)\s*'([^']*)'", w)
    if m_zh:
        rnd = int(m_zh.group(1))
        side = "W" if m_zh.group(2) == "白" else "B"
        mv = m_zh.group(3)
        opts = []
        if "可选着法:" in w:
            tail = w.split("可选着法:", 1)[1]
            opts = [x.strip() for x in tail.split(",") if x.strip()]
        return {"round": rnd, "side": side, "move": mv, "options": opts}

    m_en = re.search(r"Round\s*(\d+)\s*([WB])\s*'([^']*)'", w)
    if m_en:
        rnd = int(m_en.group(1))
        side = m_en.group(2)
        mv = m_en.group(3)
        opts = []
        if "Available moves:" in w:
            tail = w.split("Available moves:", 1)[1]
            opts = [x.strip() for x in tail.split(",") if x.strip()]
        return {"round": rnd, "side": side, "move": mv, "options": opts}

    return None


def render_manual_fix_controls(cannot_correct_warnings: list, moves: list, result: dict):
    """
    Render one-click fix controls for "Requires Manual Review" warnings that include suggested moves.
    Updates session_state moves and triggers a rerun on apply.
    """
    if not isinstance(cannot_correct_warnings, list) or not cannot_correct_warnings:
        return
    if not isinstance(moves, list) or not moves:
        return
    if not isinstance(result, dict):
        return

    parsed = []
    for w in cannot_correct_warnings:
        p = parse_manual_review_warning(w)
        if p and p.get("options"):
            parsed.append(p)

    if not parsed:
        return

    with st.expander("Quick Fix (choose suggested legal move)", expanded=False):
        for p in parsed:
            rnd = int(p.get("round", 0) or 0)
            side = str(p.get("side", "W")).upper()
            if rnd <= 0 or side not in ("W", "B"):
                continue
            idx = 2 * (rnd - 1) + (0 if side == "W" else 1)
            if idx < 0 or idx >= len(moves):
                continue

            options = [normalize_move(o) for o in (p.get("options") or []) if str(o).strip()]
            if not options:
                continue

            label = f"Round {rnd} {side} (current: {moves[idx]})"
            sel_key = f"manual_fix_sel_{rnd}_{side}"
            choice = st.selectbox(label, options=options, key=sel_key)
            apply_key = f"manual_fix_apply_{rnd}_{side}"
            if st.button(f"Apply Round {rnd} {side}", use_container_width=True, key=apply_key):
                patched = list(moves)
                patched[idx] = normalize_move(choice)
                st.session_state["moves_corrections"] = patched
                result["moves"] = patched
                if isinstance(st.session_state.get("ocr_result"), dict):
                    st.session_state["ocr_result"]["moves"] = patched
                # Any manual edit invalidates prior "confirm unverified rounds".
                st.session_state["user_confirmed_full_game"] = False
                st.session_state["user_confirmed_sig"] = None
                st.session_state["user_accepted_unverified"] = False
                st.session_state["user_accepted_sig"] = None
                st.rerun()


def generate_pgn(metadata: dict, moves: list) -> str:
    """生成标准 PGN 格式文本（会在遇到无法推入的着法处停止）。"""
    game = chess.pgn.Game()
    
    # 设置元数据
    game.headers["Event"] = metadata.get("Event", "?")
    game.headers["Site"] = metadata.get("Site", "?")
    game.headers["Date"] = metadata.get("Date", datetime.now().strftime("%Y.%m.%d"))
    game.headers["Round"] = metadata.get("Round", "?")
    game.headers["White"] = metadata.get("White", "?")
    game.headers["Black"] = metadata.get("Black", "?")
    game.headers["Result"] = metadata.get("Result", "*")
    
    # 添加着法
    node = game
    board = chess.Board()
    for move_str in moves:
        try:
            move = board.push_san(move_str)
            node = node.add_variation(move)
        except:
            break
    
    # 转换为 PGN 字符串
    exporter = chess.pgn.StringExporter(headers=True, variations=True, comments=True)
    pgn_string = game.accept(exporter)
    
    return pgn_string


def generate_raw_pgn(metadata: dict, moves: list) -> str:
    """
    Generate a PGN-like text without chess-rule validation.
    Useful when OCR results include unverified/illegal moves and the user still wants a full export.
    """
    headers = [
        f"[Event \"{metadata.get('Event', '?')}\"]",
        f"[Site \"{metadata.get('Site', '?')}\"]",
        f"[Date \"{metadata.get('Date', datetime.now().strftime('%Y.%m.%d'))}\"]",
        f"[Round \"{metadata.get('Round', '?')}\"]",
        f"[White \"{metadata.get('White', '?')}\"]",
        f"[Black \"{metadata.get('Black', '?')}\"]",
        f"[Result \"{metadata.get('Result', '*')}\"]",
    ]

    tokens = []
    mv = list(moves or [])
    for i in range(0, len(mv), 2):
        rnd = (i // 2) + 1
        w = (mv[i] or "").strip()
        b = (mv[i + 1] or "").strip() if (i + 1) < len(mv) else ""
        if w or b:
            if b:
                tokens.append(f"{rnd}. {w} {b}".strip())
            else:
                tokens.append(f"{rnd}. {w}".strip())

    result_token = (metadata.get("Result") or "*").strip() or "*"
    movetext = " ".join(tokens).strip()
    if movetext:
        movetext = f"{movetext} {result_token}"
    else:
        movetext = result_token

    return "\n".join(headers) + "\n\n" + movetext + "\n"


# ===================== API 相关函数 =====================

def test_openai_compatible_connection(api_key: str, base_url: str) -> dict:
    """
    测试 OpenAI 兼容 API 连接并获取可用模型
    
    Returns:
        {
            'success': bool,
            'models': list,  # 模型列表
            'error': str     # 错误信息(如果有)
        }
    """
    try:
        # 确保 base_url 格式正确
        base_url = base_url.rstrip('/')
        
        # 调用 models 端点
        headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        }
        
        # 使用 Session 禁用代理
        session = _new_requests_session()
        
        response = session.get(
            f"{base_url}/models",
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            models = []
            
            # 直接获取所有模型,不做视觉判断
            if 'data' in data:
                for model in data['data']:
                    model_id = model.get('id', '')
                    if model_id:
                        models.append(model_id)
            
            return {
                'success': True,
                'models': models,
                'error': None
            }
        else:
            txt = (response.text or "")[:400]
            if response.status_code == 429:
                # Common gateway overload error (e.g., Redis busy).
                hint = "Rate limited / gateway busy. Please retry later."
                if "Redis is busy" in txt or "BUSY Redis" in txt:
                    hint = "Gateway backend is busy (Redis busy). Please retry later."
                return {
                    'success': False,
                    'models': [],
                    'error': f"HTTP 429: {hint}\n{txt[:200]}",
                }
            return {
                'success': False,
                'models': [],
                'error': f"HTTP {response.status_code}: {response.text[:200]}"
            }
            
    except requests.exceptions.Timeout:
        return {
            'success': False,
            'models': [],
            'error': 'Connection timeout / 连接超时'
        }
    except requests.exceptions.ConnectionError as e:
        error_msg = str(e)
        if 'ProxyError' in error_msg:
            return {
                'success': False,
                'models': [],
                'error': 'Proxy error detected / 检测到代理错误。请尝试禁用系统代理或在应用中启用"使用系统代理"选项'
            }
        return {
            'success': False,
            'models': [],
            'error': 'Cannot connect to server / 无法连接到服务器'
        }
    except Exception as e:
        return {
            'success': False,
            'models': [],
            'error': str(e)
        }


def recognize_with_openai_compatible(image_bytes: bytes, api_key: str, base_url: str, model: str) -> dict:
    """使用 OpenAI 兼容 API 识别棋谱"""
    try:
        # 将图片转换为 base64
        import base64
        image_base64 = base64.b64encode(image_bytes).decode('utf-8')

        mime = "image/jpeg"
        try:
            img = Image.open(io.BytesIO(image_bytes))
            fmt = (img.format or "").upper()
            if fmt == "PNG":
                mime = "image/png"
        except Exception:
            mime = "image/jpeg"
        
        # 打印调试信息
        print(f"[INFO] Image size: {len(image_bytes)/1024:.1f} KB")
        print(f"[INFO] Base URL: {base_url}")
        print(f"[INFO] Model: {model}")
        
        # 确保 base_url 格式正确
        base_url = base_url.rstrip('/')
        
        # 构建请求
        headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'model': model,
            'messages': [
                {
                    'role': 'user',
                    'content': [
                        {
                            'type': 'text',
                            'text': SYSTEM_PROMPT
                        },
                        {
                            'type': 'image_url',
                            'image_url': {
                                'url': f'data:{mime};base64,{image_base64}'
                            }
                        }
                    ]
                }
            ],
            'max_tokens': st.session_state.get('max_tokens', 8000) if 'streamlit' in sys.modules else 8000,
            'temperature': st.session_state.get('temperature', 0.2) if 'streamlit' in sys.modules else 0.2
        }
        
        # 使用 Session 并彻底禁用代理
        session = _new_requests_session()
        
        print("[INFO] Sending request (proxy disabled)...")
        
        response = session.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json=payload,
            timeout=120,  # 增加到 120 秒
        )
        
        print(f"[INFO] Response status: {response.status_code}")
        
        # 获取完整响应文本用于诊断
        response_text = response.text
        print(f"[INFO] Response length: {len(response_text)} chars")
        if response_text:
            print(f"[INFO] Response preview: {response_text[:500]}")
        else:
            print("[WARNING] Response is empty!")
        
        if response.status_code != 200:
            error_detail = response_text[:500] if response_text else "No error message"
            raise Exception(f"❌ API返回错误\n\nHTTP状态码: {response.status_code}\n错误信息:\n{error_detail}\n\n可能原因:\n1. API Key无效或过期\n2. 账户余额不足\n3. 模型名称错误: {model}\n4. Base URL错误: {base_url}\n5. 请求被限流")
        
        # 尝试解析JSON
        try:
            data = response.json()
        except json.JSONDecodeError as json_err:
            raise Exception(f"❌ 服务器返回了非JSON格式数据\n\nHTTP状态码: {response.status_code}\n响应内容:\n{response_text[:1000]}\n\nJSON错误: {str(json_err)}\n\n可能原因:\n1. 服务器内部错误\n2. 返回了HTML错误页面\n3. 网络中断")
        
        # 提取响应内容
        if 'choices' not in data or len(data['choices']) == 0:
            raise Exception(f"❌ API响应格式异常\n\n完整响应:\n{json.dumps(data, indent=2, ensure_ascii=False)[:1000]}\n\n可能原因:\n1. 模型 '{model}' 不支持图片输入\n2. 请求格式不正确\n3. API接口变更")
        
        if 'message' not in data['choices'][0]:
            raise Exception(f"❌ 响应缺少message字段\n\n完整响应:\n{json.dumps(data, indent=2, ensure_ascii=False)[:1000]}")
        
        message = data['choices'][0].get('message', {}) if isinstance(data.get('choices', [{}])[0], dict) else {}
        content = ""
        if isinstance(message, dict):
            content = message.get('content', '') or ""
            if not content:
                # Some gateways return output in a non-standard field.
                content = message.get('reasoning_content', '') or ""
        
        if not content:
            # 检查是否有错误信息
            finish_reason = data['choices'][0].get('finish_reason', 'unknown')
            
            if finish_reason == 'length':
                raise Exception(f"""❌ Token配额不足 - 输出被截断!

当前设置: max_tokens = {payload.get('max_tokens', 'unknown')}
实际使用: {data.get('usage', {}).get('completion_tokens', 'unknown')} tokens

问题: 模型输出超过了max_tokens限制,内容被截断

解决方法:
1. 🔧 在左侧"高级设置"中增加 Max Tokens 到 6000-8000
2. 🔄 或换一个更高效的模型:
   - gpt-4o (推荐)
   - gemini-1.5-pro
   - claude-3-opus

注意: '{model}' 似乎效率较低,建议换模型""")
            
            raise Exception(f"❌ API返回空内容\n\nfinish_reason: {finish_reason}\n完整响应:\n{json.dumps(data, indent=2, ensure_ascii=False)[:1000]}\n\n可能原因:\n1. 模型拒绝处理该图片\n2. 内容被安全过滤\n3. Token配额不足\n4. 模型 '{model}' 不支持视觉")
        
        print(f"[INFO] Received content, length: {len(content)} chars")
        
        # 清理 JSON 格式
        content = content.strip()
        if content.startswith('```json'):
            content = content[7:]
        if content.startswith('```'):
            content = content[3:]
        if content.endswith('```'):
            content = content[:-3]
        content = content.strip()
        
        # 解析 JSON
        try:
            result = json.loads(content)
        except json.JSONDecodeError as json_err:
            raise Exception(f"❌ 模型返回的内容无法解析为JSON\n\n模型: {model}\n\n模型实际输出:\n{content[:1000]}\n\nJSON错误: {str(json_err)}\n\n可能原因:\n1. 模型 '{model}' 不支持视觉/图片输入\n2. 模型返回了解释性文字而不是JSON\n3. Prompt指令不够明确\n4. 模型理解错误\n\n建议:\n✅ 尝试这些支持视觉的模型:\n   - gpt-4o\n   - gpt-4-vision-preview  \n   - claude-3-opus/sonnet/haiku\n   - gemini-1.5-pro/flash\n\n❌ 避免纯文本模型:\n   - gpt-3.5-turbo\n   - gpt-4 (不带vision后缀)")
        
        print("[INFO] JSON parsed successfully")
        return result
        
    except requests.exceptions.Timeout:
        raise Exception("⏱️ 请求超时(120秒)。请检查:\n1. 网络连接是否稳定\n2. API服务器是否正常\n3. 尝试重新上传图片\n\nTimeout (120s). Check: 1) Network 2) API server 3) Try again")
    except requests.exceptions.ProxyError as e:
        raise Exception(f"🚫 代理错误。请:\n1. 完全关闭 Clash/V2Ray/SS 等代理软件\n2. 重启应用\n3. 查看 PROXY_FIX.md 文档\n\nProxy error. Close all proxy software and restart. See PROXY_FIX.md\n\n详情: {str(e)[:100]}")
    except requests.exceptions.ConnectionError as e:
        error_msg = str(e)
        if 'ProxyError' in error_msg:
            raise Exception(f"🚫 检测到代理问题。\n\n解决方法:\n1. 打开新的 CMD/PowerShell\n2. 运行: set HTTP_PROXY=\n3. 运行: set HTTPS_PROXY=\n4. 运行: streamlit run app.py\n\n或查看 PROXY_FIX.md 文档")
        raise Exception(f"🌐 连接失败。请检查:\n1. Base URL 是否正确: {base_url}\n2. 网络是否可用\n3. 防火墙设置\n\nConnection failed. Check: 1) Base URL 2) Network 3) Firewall\n\n详情: {str(e)[:100]}")
    except json.JSONDecodeError as e:
        # 这个不应该被触发了,因为前面已经处理
        raise Exception(f"❌ JSON解析错误: {str(e)}")
    except KeyError as e:
        raise Exception(f"⚠️ API响应缺少必要字段: {str(e)}")
    except Exception as e:
        # 如果错误消息已经是格式化的,直接传递
        if str(e).startswith('❌') or str(e).startswith('⏱️') or str(e).startswith('🚫') or str(e).startswith('🌐'):
            raise
        raise Exception(f"❌ 识别失败: {str(e)}")


def apply_corrections_with_openai_compatible(
    api_key: str,
    base_url: str,
    model: str,
    moves: list,
    instruction: str,
) -> dict:
    """
    Apply user feedback to the move list using an OpenAI-compatible chat API.
    Returns {"moves": [...]} with the same length as input.
    """
    base_url = (base_url or "").rstrip("/")
    if not base_url:
        raise Exception("Base URL is required")

    prompt_base = (
        "You are a chess SAN editor.\n"
        "Task: apply the user's correction instruction to the given move list.\n"
        "Rules:\n"
        "- Input moves are SAN (e.g., e4, Nf3, O-O, exd5, Qh5+)\n"
        "- DO NOT add/remove/reorder moves.\n"
        "- The user may reference *round numbers* like on a scoresheet.\n"
        "  Mapping: Round n White = ply (2*(n-1)+1), Round n Black = ply (2*(n-1)+2).\n"
        "- They may also say 'move/step k' meaning ply index starting from 1.\n"
        "- Output JSON only, no markdown.\n"
        "- Preferred output (edits only, minimal):\n"
        '  {"edits":[{"round":10,"side":"W","move":"Nf3"},{"ply":17,"move":"Nf3"}]}\n'
        "- Alternative output (full list) is allowed ONLY if it has exactly the same length.\n\n"
        f"User instruction:\n{instruction}\n\n"
        f"Move count: {len(moves)}\n"
        "Current moves (JSON array):\n"
        f"{json.dumps(moves, ensure_ascii=False)}\n"
    )

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    session = _new_requests_session()

    last_error = None
    for attempt in range(2):
        prompt = prompt_base
        if attempt == 1:
            prompt = (
                prompt_base
                + "\nIMPORTANT: Do NOT output a different-length moves list. Prefer edits-only output.\n"
            )

        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 2000,
        }

        resp = session.post(f"{base_url}/chat/completions", headers=headers, json=payload, timeout=60)
        if resp.status_code != 200:
            raise Exception(f"AI correction failed: HTTP {resp.status_code} {resp.text[:300]}")

        data = resp.json()
        msg = (data.get("choices") or [{}])[0].get("message", {})
        content = _extract_openai_compatible_message_text(msg)
        if not content:
            last_error = "AI correction returned empty content"
            continue

        content = content.strip()
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()

        try:
            out = json.loads(content)
        except Exception as e:
            last_error = f"AI correction returned non-JSON: {str(e)}"
            continue

        edits = out.get("edits")
        if isinstance(edits, list):
            new_moves, _details = apply_edits_to_moves(moves, edits)
            return {"moves": new_moves}

        new_moves = out.get("moves")
        if isinstance(new_moves, list) and len(new_moves) == len(moves):
            return {"moves": [normalize_move(str(m).strip()) for m in new_moves]}

        if isinstance(new_moves, list) and len(new_moves) != len(moves):
            last_error = f"AI returned a different move count ({len(moves)} -> {len(new_moves)})"
            continue

        last_error = "AI output missing 'edits' or same-length 'moves'"

    raise Exception(
        (last_error or "AI correction failed")
        + ". Please specify exact rounds/sides (e.g., 'Round 10 White = Nf3')."
    )


def propose_corrections_with_openai_compatible(
    api_key: str,
    base_url: str,
    model: str,
    moves: list,
    user_message: str,
) -> dict:
    """
    Chat-style correction helper: interpret natural language, decide whether a change is needed,
    and propose edits for user confirmation (does NOT apply changes).

    Returns JSON-like dict:
      {
        "assistant_message": str,
        "edits": list,                 # optional
        "needs_confirmation": bool,
        "warnings": list[str]          # optional
      }
    """
    base_url = (base_url or "").rstrip("/")
    if not base_url:
        raise Exception("Base URL is required")

    user_message = (user_message or "").strip()
    if not user_message:
        return {"assistant_message": "请先输入你的问题或修改意见。", "needs_confirmation": False, "edits": []}

    # Fast-path: parse simple, explicit correction instructions without calling an LLM.
    # Example: "第9回合，白棋的cd是cxd5"
    def _try_parse_simple_edits(msg: str) -> tuple[str | None, list | None]:
        text = (msg or "").strip()
        if not text:
            return None, None

        # Normalize punctuation
        t2 = text.replace("，", ",").replace("。", ".").replace("：", ":").replace("；", ";")

        # Collect edits like: 第9回合 白/黑 ... (old) 是/改为/-> (new)
        edits_out = []
        patterns = [
            r"第\s*(\d+)\s*回合\s*(白|黑|白棋|黑棋|白方|黑方)[^a-hA-H0-9O\-]*([a-zA-Z0-9O\-xX=+#]+)?\s*(?:是|改为|改成|->|=>|→)\s*([a-zA-Z0-9O\-xX=+#]+)",
            r"(\d+)\s*\.\s*(白|黑|白棋|黑棋|白方|黑方)\s*([a-zA-Z0-9O\-xX=+#]+)\s*(?:是|改为|改成|->|=>|→)\s*([a-zA-Z0-9O\-xX=+#]+)",
        ]

        for pat in patterns:
            for m in re.finditer(pat, t2):
                try:
                    rnd = int(m.group(1))
                except Exception:
                    continue
                side_raw = (m.group(2) or "").strip()
                side = "W" if "白" in side_raw else "B"
                new_move = normalize_move(m.group(4) or "")
                if not new_move:
                    continue
                edits_out.append({"round": rnd, "side": side, "move": new_move})

        if not edits_out:
            return None, None

        # Deduplicate by (round, side), keep last occurrence
        by_key = {}
        for e in edits_out:
            by_key[(e["round"], e["side"])] = e
        edits_out = [by_key[k] for k in sorted(by_key.keys())]

        lines = []
        for e in edits_out:
            side_cn = "白" if e["side"] == "W" else "黑"
            lines.append(f"- 第 {e['round']} 回合{side_cn}: 改为 `{e['move']}`")
        assistant = "我理解你的修改为：\n" + "\n".join(lines) + "\n\n是否确认应用这些修改？"
        return assistant, edits_out

    assistant_fast, edits_fast = _try_parse_simple_edits(user_message)
    if assistant_fast and edits_fast:
        _updated, details = apply_edits_to_moves(moves, edits_fast)
        invalid = [d for d in details if not d.get("applied")]
        warnings = []
        if invalid:
            warnings.append("部分修改无法定位到有效回合/方（可能超出当前回合数），将被忽略。")
        return {
            "assistant_message": assistant_fast,
            "needs_confirmation": True,
            "edits": edits_fast,
            "warnings": warnings,
            "preview": details,
        }

    prompt = (
        "You are a helpful chess assistant for a scoresheet digitizer app.\n"
        "The user may ask ANY questions (about chess, SAN notation, the app, or the recognition result), "
        "or may ask to modify the move list.\n"
        "\n"
        "Your job:\n"
        "1) Always reply with an `assistant_message` answering the user.\n"
        "2) If (and only if) the user is requesting a change to the move list, propose an edit patch in `edits` "
        "and set `needs_confirmation` true.\n"
        "3) If the request is ambiguous, ask a clarifying question and propose no edits.\n"
        "\n"
        "Hard rules for edits:\n"
        "- DO NOT add/remove/reorder moves.\n"
        "- Only replacements via edits are allowed.\n"
        "- The user refers to scoresheet round numbers.\n"
        "  Mapping: Round n White = index 2*(n-1), Round n Black = index 2*(n-1)+1.\n"
        "- If the user gives a fragment like \"38 Ra8 a4 39. Kd5\", interpret as:\n"
        "  Round 38 White=Ra8, Round 38 Black=a4, Round 39 White=Kd5.\n"
        "\n"
        "Output JSON only (no markdown):\n"
        "- No change / Q&A:\n"
        "  {\"assistant_message\":\"...\",\"needs_confirmation\":false,\"edits\":[]}\n"
        "- Propose change:\n"
        "  {\"assistant_message\":\"...\",\"needs_confirmation\":true,\"edits\":[{\"round\":10,\"side\":\"W\",\"move\":\"Nf3\"}]}\n"
        "\n"
        f"User message:\n{user_message}\n\n"
        f"Move count: {len(moves)}\n"
        "Moves (JSON array):\n"
        f"{json.dumps(moves, ensure_ascii=False)}\n"
    )

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    session = _new_requests_session()

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
        "max_tokens": 2000,
    }

    resp = session.post(f"{base_url}/chat/completions", headers=headers, json=payload, timeout=60)
    if resp.status_code != 200:
        raise Exception(f"AI proposal failed: HTTP {resp.status_code} {resp.text[:300]}")

    data = resp.json()
    msg = (data.get("choices") or [{}])[0].get("message", {})
    content = _extract_openai_compatible_message_text(msg).strip()
    if not content:
        raise Exception("AI proposal returned empty content")

    if content.startswith("```json"):
        content = content[7:]
    if content.startswith("```"):
        content = content[3:]
    if content.endswith("```"):
        content = content[:-3]
    content = content.strip()

    out = json.loads(content)
    assistant_message = str(out.get("assistant_message", "")).strip() or "已收到。"
    needs_confirmation = bool(out.get("needs_confirmation", False))
    edits = out.get("edits")
    if not isinstance(edits, list):
        edits = []

    # Lightweight sanitation: ensure proposed edits don't change count (they won't, but validate indices).
    _updated, details = apply_edits_to_moves(moves, edits)
    invalid = [d for d in details if not d.get("applied")]
    warnings = []
    if invalid and edits:
        warnings.append("部分修改无法定位到有效回合/方（可能超出当前回合数），将被忽略。")

    return {
        "assistant_message": assistant_message,
        "needs_confirmation": bool(needs_confirmation and len(edits) > 0),
        "edits": edits,
        "warnings": warnings,
        "preview": details,
    }


# ===================== AI 识别函数 =====================


# ===================== Streamlit UI =====================

def main():
    st.set_page_config(
        page_title="ChessSheet Digitizer",
        page_icon="♟️",
        layout="wide"
    )
    
    # 添加自定义CSS优化模型选择框
    st.markdown("""
    <style>
    /* 优化模型选择框的下拉菜单 */
    [data-baseweb="select"] > div {
        max-height: 300px;
    }
    
    /* 优化下拉列表的滚动 */
    div[role="listbox"] {
        max-height: 400px !important;
        overflow-y: auto !important;
    }
    
    /* 美化滚动条 */
    div[role="listbox"]::-webkit-scrollbar {
        width: 8px;
    }
    
    div[role="listbox"]::-webkit-scrollbar-track {
        background: #f1f1f1;
        border-radius: 4px;
    }
    
    div[role="listbox"]::-webkit-scrollbar-thumb {
        background: #888;
        border-radius: 4px;
    }
    
    div[role="listbox"]::-webkit-scrollbar-thumb:hover {
        background: #555;
    }
    </style>
    """, unsafe_allow_html=True)
    
    # 初始化 session state
    if 'language' not in st.session_state:
        st.session_state['language'] = 'zh'
    if 'available_models' not in st.session_state:
        st.session_state['available_models'] = []
    if 'selected_model' not in st.session_state:
        st.session_state['selected_model'] = None
    if "recognition_run" not in st.session_state:
        st.session_state["recognition_run"] = 0
    if "last_uploaded_image_hash" not in st.session_state:
        st.session_state["last_uploaded_image_hash"] = ""
    if "pending_recognition" not in st.session_state:
        st.session_state["pending_recognition"] = False

    # 标注(在原图旁边显示识别着法)的默认参数
    if 'overlay_enabled' not in st.session_state:
        st.session_state['overlay_enabled'] = True
    if 'overlay_mode' not in st.session_state:
        st.session_state['overlay_mode'] = 'scoresheet'  # scoresheet | sequential
    if 'overlay_font_size' not in st.session_state:
        st.session_state['overlay_font_size'] = 26
    if 'overlay_box_alpha' not in st.session_state:
        st.session_state['overlay_box_alpha'] = 165
    if 'overlay_show_numbers' not in st.session_state:
        st.session_state['overlay_show_numbers'] = False
    if 'overlay_max_rows' not in st.session_state:
        st.session_state['overlay_max_rows'] = 40
    if 'overlay_y_start_pct' not in st.session_state:
        st.session_state['overlay_y_start_pct'] = 12.0
    if 'overlay_row_height_pct' not in st.session_state:
        st.session_state['overlay_row_height_pct'] = 3.0
    if 'overlay_x_white_pct' not in st.session_state:
        st.session_state['overlay_x_white_pct'] = 55.0
    if 'overlay_x_black_pct' not in st.session_state:
        st.session_state['overlay_x_black_pct'] = 72.0
    if 'overlay_wrap_rows' not in st.session_state:
        st.session_state['overlay_wrap_rows'] = 0
    if 'overlay_x_white2_pct' not in st.session_state:
        st.session_state['overlay_x_white2_pct'] = 55.0
    if 'overlay_x_black2_pct' not in st.session_state:
        st.session_state['overlay_x_black2_pct'] = 72.0
    
    lang = st.session_state['language']
    
    # 标题行 - 添加语言切换按钮
    col_title, col_lang = st.columns([5, 1])
    with col_title:
        st.title("♟️ ChessSheet Digitizer")
        st.markdown("**国际象棋手写记录纸智能识别系统** | 支持中文手写体识别与智能容错")
    with col_lang:
        st.markdown("")  # 空行对齐
        if st.button("🌐 中/EN", key="lang_toggle", help="Switch Language / 切换语言"):
            st.session_state['language'] = 'en' if lang == 'zh' else 'zh'
            st.rerun()
    
    st.markdown("---")
    
    # 使用说明
    with st.expander("📖 使用说明 / Instructions", expanded=False):
        if lang == 'zh':
            st.markdown("""
            **操作流程**:
            1. 在左侧配置 API (输入密钥和URL,测试连接,选择模型)
            2. 上传国际象棋记录纸图片
            3. 点击"开始识别"按钮
            4. 查看识别结果,必要时手动修正
            5. 下载生成的 PGN 文件
            
            **提示**: 
            - 图片越清晰,识别越准确
            - 可在高级设置中调整 Temperature 参数
            """)
        else:
            st.markdown("""
            **Workflow**:
            1. Configure API on the left (enter key & URL, test connection, select model)
            2. Upload chess scoresheet image
            3. Click "Start Recognition" button
            4. Review results and manually correct if needed
            5. Download generated PGN file
            
            **Tips**: 
            - Clearer images = better recognition
            - Adjust Temperature in Advanced Settings
            """)
    
    st.markdown("---")
    
    # 侧边栏配置
    with st.sidebar:
        st.header(t('sidebar_config', lang))
        st.markdown("---")
        
        # 步骤 1: 配置并测试连接
        st.markdown("### 📍 步骤 1: 配置 API 并测试连接" if lang == 'zh' else "### 📍 Step 1: Configure API & Test Connection")
        
        # 默认使用 OpenAI 兼容 API（已移除“选择服务商”）
        # OpenAI-compatible API only.
        
        # API Key 配置
        api_key = st.text_input(
            "API Key",
            type="password",
            help=t('api_key_help', lang),
        )

        st.checkbox(
            t('use_system_proxy', lang),
            key="use_system_proxy",
            help=t('use_system_proxy_help', lang),
        )

        api_base_url = ""
        
        # Base URL
        # 预设的 Base URL 选项
        base_url_options = [
            "https://api.openai.com/v1",
            "https://yinli.one/v1",
            "https://router.shengsuanyun.com/api/v1",
            "自定义 / Custom"
        ]
        
        selected_base_url = st.selectbox(
            "Base URL",
            options=base_url_options,
            index=1,  # 默认选择 yinli.one
            help="选择API服务端点,或选择'自定义'输入其他地址"
        )
        
        # 如果选择自定义,显示输入框
        if selected_base_url == "自定义 / Custom":
            api_base_url = st.text_input(
                "自定义 Base URL",
                value="",
                placeholder="https://your-api.com/v1",
                help="输入自定义的API端点地址"
            )
        else:
            api_base_url = selected_base_url
        
        # 显示当前使用的 URL
        if api_base_url:
            st.caption(f"📌 当前端点: {api_base_url}")
        
        
        # 测试连接按钮
        if st.button("🔍 测试连接", type="secondary", help="测试API连接并获取可用模型列表", use_container_width=True):
            if not api_key or not api_base_url:
                st.error("请先输入 API Key 和 Base URL" if lang == 'zh' else "Please enter API Key and Base URL")
            else:
                with st.spinner(t('testing_connection', lang)):
                    result = test_openai_compatible_connection(api_key, api_base_url)
                    
                    if result['success']:
                        st.session_state['available_models'] = result['models']
                        st.session_state['connection_tested'] = True
                        st.success(f"✅ 步骤 1 完成! 找到 {len(result['models'])} 个模型" if lang == 'zh' 
                                 else f"✅ Step 1 completed! Found {len(result['models'])} models")
                        st.rerun()
                    else:
                        st.error(f"❌ {result['error']}")
                        st.session_state['connection_tested'] = False
        
        # 显示步骤1状态
        if st.session_state.get('connection_tested'):
            st.success("✅ 步骤 1 完成" if lang == 'zh' else "✅ Step 1 completed")
        else:
            st.info("⏳ 请测试连接" if lang == 'zh' else "⏳ Please test connection")
        
        st.markdown("---")
        
        # 步骤 2: 选择模型
        st.markdown("### 📍 步骤 2: 选择模型" if lang == 'zh' else "### 📍 Step 2: Select Model")
        
        if st.session_state['available_models']:
            # 直接显示模型列表(无图标)
            selected_model = st.selectbox(
                "选择模型" if lang == 'zh' else "Select Model",
                options=st.session_state['available_models'],
                key='model_selector',
            )
            
            st.session_state['selected_model'] = selected_model
            
            # 显示选择
            st.info(f"📌 已选择: **{selected_model}**")
            
            # 测试模型可用性按钮
            if st.button("🧪 测试模型可用性", key="test_model_btn", help="测试此模型是否可用", use_container_width=True):
                with st.spinner("测试中..." if lang == 'zh' else "Testing..."):
                    test_result = test_model_availability(api_key, api_base_url, selected_model)
                    if test_result['available']:
                        st.success("✅ 模型可用!" if lang == 'zh' else "✅ Model available!")
                        if test_result.get("warning"):
                            st.warning(test_result["warning"])
                        st.session_state['model_tested'] = True
                    else:
                        st.error(f"❌ 模型不可用:\n{test_result.get('error','')[:200]}")
                        dbg = test_result.get("debug")
                        if dbg:
                            with st.expander("详细诊断 / Debug", expanded=False):
                                try:
                                    st.code(json.dumps(dbg, ensure_ascii=False, indent=2))
                                except Exception:
                                    st.write(dbg)
                        st.session_state['model_tested'] = False
            
            # 显示步骤2状态
            if st.session_state.get('model_tested'):
                st.success("✅ 步骤 2 完成" if lang == 'zh' else "✅ Step 2 completed")
            else:
                st.info("💡 可选: 测试模型可用性" if lang == 'zh' else "💡 Optional: Test model availability")
        else:
            st.warning("⏳ 请先完成步骤 1" if lang == 'zh' else "⏳ Please complete Step 1 first")
        
        st.markdown("---")
        
        # 高级设置
        with st.expander("🔧 高级设置 / Advanced Settings"):
            stable_mode = st.checkbox(
                "稳定识别（更一致，推荐）" if lang == "zh" else "Stable recognition (more consistent, recommended)",
                value=True,
                key="stable_recognition",
                help="开启后将温度限制在更稳定的范围，仍可手动调节以保留一定灵活性。",
            )

            st.markdown("**Temperature** (创造性)")
            if stable_mode:
                temperature = st.slider(
                    "值越高AI越灵活,越低越严格",
                    min_value=0.0,
                    max_value=0.3,
                    value=float(st.session_state.get("temperature_stable", 0.1)),
                    step=0.05,
                    key="temperature_stable",
                    help="推荐: 0.05-0.15（更稳定）；必要时可提高到 0.2-0.3 增加容错。",
                )
            else:
                temperature = st.slider(
                    "值越高AI越灵活,越低越严格",
                    min_value=0.0,
                    max_value=1.0,
                    value=float(st.session_state.get("temperature_free", 0.2)),
                    step=0.1,
                    key="temperature_free",
                    help="推荐: 0.0-0.2 (更稳定)；0.2-0.3 (更灵活)",
                )
            st.session_state['temperature'] = float(temperature)
            
            st.markdown("**Max Tokens** (最大输出)")
            max_tokens = st.slider(
                "最大输出token数",
                min_value=2000,
                max_value=16000,
                value=8000,  # 默认提高到 8000
                step=500,
                help="如果棋谱很长或识别失败(例如JSON被截断),增加此值。推荐: 8000-12000"
            )
            st.session_state['max_tokens'] = max_tokens
            
            st.info("💡 **建议设置**:\n- 稳定识别: 建议开启（Temperature 0.05-0.15）\n- Max Tokens: 8000-12000 (更不容易截断JSON)")
        
        st.markdown("---")
    
    # 主界面 - 使用容器和对齐标题
    col1, col2 = st.columns([1, 1])
    
    with col1:
        with st.container(border=True):
            st.subheader(t('upload_section', lang))
            uploaded_file = st.file_uploader(
                t('upload_help', lang),
                type=["jpg", "jpeg", "png"],
                help=t('upload_file_help', lang),
                label_visibility="collapsed"
            )
            
            if uploaded_file:
                # 显示原图
                uploaded_file.seek(0)
                uploaded_image_bytes = uploaded_file.read()
                display_image_bytes = normalize_image_bytes(uploaded_image_bytes)
                st.session_state["current_image_bytes"] = display_image_bytes

                # If user uploads a different image, clear previous results/overlays to avoid mismatched markers.
                try:
                    uploaded_image_hash = hashlib.sha1(display_image_bytes).hexdigest()
                except Exception:
                    uploaded_image_hash = ""
                prev_hash = st.session_state.get("last_uploaded_image_hash", "")
                if prev_hash and uploaded_image_hash and uploaded_image_hash != prev_hash:
                    reset_recognition_state(increment_run=False)
                if uploaded_image_hash:
                    st.session_state["last_uploaded_image_hash"] = uploaded_image_hash

                # Prefer showing a single image: original + overlayed moves (if available)
                show_overlay = bool(st.session_state.get('overlay_enabled', True)) and bool(st.session_state.get('processing_done')) and bool(st.session_state.get('ocr_result'))
                if show_overlay:
                    result = st.session_state.get('ocr_result') or {}
                    result_moves = result.get('moves', []) or []
                    if 'moves_corrections' not in st.session_state or len(st.session_state.get('moves_corrections', [])) != len(result_moves):
                        st.session_state['moves_corrections'] = result_moves.copy()

                    move_boxes = st.session_state.get('move_boxes', []) or []
                    moves_for_overlay = st.session_state.get('moves_corrections', result_moves) or []

                    overlay_layout = {
                        'mode': st.session_state.get('overlay_mode', 'scoresheet'),
                        'x_white_pct': st.session_state.get('overlay_x_white_pct', 55.0),
                        'x_black_pct': st.session_state.get('overlay_x_black_pct', 72.0),
                        'x_white2_pct': st.session_state.get('overlay_x_white2_pct', 55.0),
                        'x_black2_pct': st.session_state.get('overlay_x_black2_pct', 72.0),
                        'y_start_pct': st.session_state.get('overlay_y_start_pct', 12.0),
                        'row_height_pct': st.session_state.get('overlay_row_height_pct', 3.0),
                        'wrap_rows': st.session_state.get('overlay_wrap_rows', 0),
                        'font_size': st.session_state.get('overlay_font_size', 26),
                        'box_alpha': st.session_state.get('overlay_box_alpha', 165),
                        'max_rows': st.session_state.get('overlay_max_rows', 40),
                        'show_numbers': st.session_state.get('overlay_show_numbers', False),
                    }

                    try:
                        if move_boxes and len(move_boxes) == len(result_moves) and len(moves_for_overlay) == len(result_moves) and sum(1 for b in move_boxes if b) > 0:
                            editor_key = f"move_overlay_editor_{int(st.session_state.get('recognition_run', 0))}"
                            editor_value = move_overlay_editor(display_image_bytes, moves_for_overlay, move_boxes, key=editor_key)
                            if isinstance(editor_value, dict) and isinstance(editor_value.get("moves"), list):
                                new_moves = editor_value["moves"]
                                if new_moves != st.session_state.get('moves_corrections'):
                                    st.session_state['moves_corrections'] = new_moves
                                    st.session_state['ocr_result']['moves'] = new_moves
                                    moves_for_overlay = new_moves
                                    # Any edit invalidates prior confirmations/acceptance.
                                    st.session_state["user_confirmed_full_game"] = False
                                    st.session_state["user_confirmed_sig"] = None
                                    st.session_state["user_accepted_unverified"] = False
                                    st.session_state["user_accepted_sig"] = None

                            # Generate PNG bytes for download (not for display)
                            st.session_state['annotated_png_bytes'] = render_moves_overlay_boxes_png(display_image_bytes, moves_for_overlay, move_boxes)
                        else:
                            annotated_png = render_moves_overlay_png(display_image_bytes, moves_for_overlay, overlay_layout)
                            if annotated_png:
                                st.session_state['annotated_png_bytes'] = annotated_png
                                st.image(Image.open(io.BytesIO(annotated_png)), caption="Annotated / 标注图", use_column_width=True)
                            else:
                                st.image(Image.open(io.BytesIO(display_image_bytes)), caption=t('original_image', lang), use_column_width=True)
                    except Exception:
                        st.image(Image.open(io.BytesIO(display_image_bytes)), caption=t('original_image', lang), use_column_width=True)
                else:
                    st.image(Image.open(io.BytesIO(display_image_bytes)), caption=t('original_image', lang), use_column_width=True)

                annotated_png_bytes = st.session_state.get("annotated_png_bytes", b"")
                if annotated_png_bytes:
                    st.download_button(
                        label="💾 下载标注 PNG",
                        data=annotated_png_bytes,
                        file_name=f"annotated_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png",
                        mime="image/png",
                        use_container_width=True,
                    )
                
                # 处理按钮
                if st.button("🚀 开始识别", type="primary", help="使用AI识别棋谱内容", use_container_width=True):
                    # 验证配置
                    if not api_key:
                        st.error(t('api_key_required', lang))
                        return
                    
                    if not api_base_url:
                        st.error(t('api_key_required', lang))
                        return
                    if not st.session_state.get('selected_model'):
                        st.error(t('model_required', lang))
                        return

                    # Clear previous results immediately so old markers don't linger on the new run.
                    reset_recognition_state(increment_run=True)
                    st.session_state["pending_recognition"] = True
                    st.rerun()

                # Run recognition in a separate rerun so UI clears before the long call.
                if st.session_state.get("pending_recognition"):
                    st.session_state["pending_recognition"] = False
                    with st.spinner(t('recognizing', lang)):
                        try:
                            # 读取图片字节
                            image_bytes = st.session_state.get("current_image_bytes")
                            if not image_bytes:
                                uploaded_file.seek(0)
                                image_bytes = uploaded_file.read()
                                image_bytes = normalize_image_bytes(image_bytes)
                                st.session_state["current_image_bytes"] = image_bytes

                            # 根据 API 提供商调用不同的识别函数
                            result = recognize_with_openai_compatible(
                                image_bytes,
                                api_key,
                                api_base_url,
                                st.session_state['selected_model']
                            )

                            # 保存到 session state
                            st.session_state['ocr_result'] = result
                            st.session_state['processing_done'] = True

                            # Reset edit widgets/state to avoid leaking values across runs
                            st.session_state['moves_original'] = (result.get('moves', []) or []).copy()
                            st.session_state['moves_corrections'] = st.session_state['moves_original'].copy()
                            st.session_state['move_boxes'] = _parse_move_boxes(
                                result,
                                st.session_state['moves_corrections'],
                                st.session_state.get("current_image_bytes"),
                            )
                            for k in list(st.session_state.keys()):
                                if k.startswith("move_edit_") or k in {"bulk_edit_moves", "annotated_png_bytes"}:
                                    try:
                                        del st.session_state[k]
                                    except Exception:
                                        pass

                            st.success(t('recognition_complete', lang))
                            st.rerun()

                        except Exception as e:
                            st.error(f"{t('recognition_failed', lang)}: {str(e)}")
    
    with col2:
        with st.container(border=True):
            st.subheader(t('result_section', lang))
            
            if 'processing_done' in st.session_state and st.session_state['processing_done']:
                result = st.session_state['ocr_result']

                
                # 显示元数据
                with st.expander(t('game_info', lang), expanded=True):
                    metadata = result.get('metadata', {})
                    cols = st.columns(2)
                    with cols[0]:
                        st.text_input(t('white_player', lang), value=metadata.get('White', '?'), key="white")
                        st.text_input(t('event', lang), value=metadata.get('Event', '?'), key="event")
                        st.text_input(t('date', lang), value=metadata.get('Date', '?'), key="date")
                    with cols[1]:
                        st.text_input(t('black_player', lang), value=metadata.get('Black', '?'), key="black")
                        st.text_input(t('site', lang), value=metadata.get('Site', '?'), key="site")
                        st.text_input(t('result', lang), value=metadata.get('Result', '*'), key="result")
                
                # 验证和修正着法
                moves = st.session_state.get('moves_corrections', result.get('moves', [])) or []
                result['moves'] = moves
                original_rounds = (len(moves) + 1) // 2
                if lang == 'zh':
                    st.markdown(f"**\u539f\u59cb\u7740\u6cd5**: \u5171 {original_rounds} \u56de\u5408")
                else:
                    st.markdown(f"**Original moves**: {original_rounds} rounds")
                
                validation_result = validate_and_fix_moves(moves, lang)
                legal_prefix_moves = validation_result['valid_moves']
                legal_prefix_len = len(legal_prefix_moves)
                valid_moves = legal_prefix_moves
                warnings = validation_result['warnings']
                st.session_state['valid_moves'] = valid_moves

                # Apply auto-corrections back into the editable move list so later checks/confirmation
                # don't fail on shorthand like "bc" that was already auto-corrected to SAN.
                corrected_moves = validation_result.get("corrected_moves")
                if isinstance(corrected_moves, list) and len(corrected_moves) == len(moves):
                    # Only apply for the verified prefix (legal prefix length) to avoid overwriting unverified tail.
                    prefix = legal_prefix_len
                    patched = list(moves)
                    changed = 0
                    for i in range(min(prefix, len(patched))):
                        if patched[i] != corrected_moves[i]:
                            patched[i] = corrected_moves[i]
                            changed += 1
                    if changed:
                        st.session_state["moves_corrections"] = patched
                        result["moves"] = patched
                        st.session_state["ocr_result"]["moves"] = patched
                        moves = patched

                # Compute a stable signature for "confirm/accept unverified rounds" states.
                try:
                    current_sig = hashlib.sha1("\n".join(moves or []).encode("utf-8")).hexdigest()
                except Exception:
                    current_sig = ""

                # If the user previously confirmed/accepted the remaining (unverified) rounds, honor that choice
                # as long as the move list hasn't changed.
                if st.session_state.get("user_confirmed_full_game") and st.session_state.get("user_confirmed_sig") != current_sig:
                    st.session_state["user_confirmed_full_game"] = False
                    st.session_state["user_confirmed_sig"] = None
                if st.session_state.get("user_accepted_unverified") and st.session_state.get("user_accepted_sig") != current_sig:
                    st.session_state["user_accepted_unverified"] = False
                    st.session_state["user_accepted_sig"] = None

                stopped_at = validation_result.get("stopped_at")
                if not st.session_state.get("user_confirmed_full_game"):
                    if isinstance(stopped_at, dict) and stopped_at.get("round"):
                        if lang == "zh":
                            st.info(f"ℹ️ 合法性验证在第 {stopped_at.get('round')} 回合{stopped_at.get('side')} 处停止；后续回合仍会显示，但属于“未验证/可能不合法”。")
                        else:
                            st.info(f"ℹ️ Legality validation stopped at Round {stopped_at.get('round')}{stopped_at.get('side')}; later rounds are shown but unverified.")
                if isinstance(stopped_at, dict) and stopped_at.get("ply"):
                    with st.expander("🧩 不合法原因分析 / Why it failed", expanded=False):
                        a = analyze_failure(moves, stopped_at.get("ply"), lang)
                        if not a:
                            st.write("无法生成分析信息。")
                        else:
                            reason = a.get("reason")
                            if lang == "zh":
                                if reason == "ambiguous_san":
                                    st.markdown("该步 **可走但存在歧义**：需要在棋谱中写出消歧信息（例如 `Raa8` / `R1a8`）。")
                                elif reason == "illegal_in_position":
                                    st.markdown("该步 **在当前推演出来的局面中不合法**。这通常意味着：更早的某一步识别/修正有误，导致局面偏移；也可能是纸质记录本身有误。")
                                elif reason == "invalid_san":
                                    st.markdown("该步 **SAN 格式无法解析**（可能是 OCR 产生了不完整/非标准的记号）。")
                                else:
                                    st.markdown("该步无法被棋规验证通过。")
                            else:
                                if reason == "ambiguous_san":
                                    st.markdown("This move is **ambiguous** and needs SAN disambiguation (e.g. `Raa8` / `R1a8`).")
                                elif reason == "illegal_in_position":
                                    st.markdown("This move is **illegal in the reconstructed position** (earlier divergence likely).")
                                elif reason == "invalid_san":
                                    st.markdown("This move has **invalid/unparseable SAN**.")
                                else:
                                    st.markdown("This move failed legality validation.")

                            if a.get("error"):
                                st.caption(f"Parser: {a.get('error')}")
                            try:
                                b = chess.Board(a.get("fen", ""))
                                board_svg = chess.svg.board(b, size=380, coordinates=True)
                                st.image(board_svg, use_column_width=False)
                            except Exception:
                                pass
                            if a.get("candidates"):
                                st.markdown("**可能的消歧版本 / Disambiguation candidates:**")
                                st.write(", ".join(a.get("candidates")))
                            if a.get("legal_moves_preview"):
                                st.markdown("**该局面下部分合法着法预览 / Legal moves preview:**")
                                st.write(", ".join(a.get("legal_moves_preview")))
                 
                # 显示警告
                if warnings:
                    st.warning(t('issues_found', lang, count=len(warnings)))
                    
                    # 分类显示警告
                    auto_corrected = [w for w in warnings if '🔧' in w or 'auto-corrected' in w.lower()]
                    cannot_correct = [w for w in warnings if '❌' in w]
                    
                    if auto_corrected:
                        st.markdown("**✅ 已自动修正 / Auto-corrected:**")
                        for warning in auto_corrected:
                            st.markdown(f"- {warning}")
                    
                    if cannot_correct:
                        st.markdown("**⚠️ 需要人工检查 / Requires Manual Review:**")
                        for warning in cannot_correct:
                            st.error(warning)
                        render_manual_fix_controls(cannot_correct, moves, result)
                             
                    st.info("💡 **建议 / Suggestions:**\n"
                           "1. 在下方\"逐步查看\"中对照原图检查\n"
                           "2. 在图片标注旁点 \u270e 直接修改\n"
                           "3. 或在\"用AI纠错\"中用自然语言描述修改")
                else:
                    st.success("✅ 所有着法都通过验证!")
                
                # 显示修正后的着法
                corrected_rounds = (len(valid_moves) + 1) // 2
                if lang == 'zh':
                    st.markdown(f"**\u4fee\u6b63\u540e\u7740\u6cd5**: \u5171 {corrected_rounds} \u56de\u5408")
                else:
                    st.markdown(f"**Corrected moves**: {corrected_rounds} rounds")
                
                # AI-assisted correction (chat -> propose -> confirm -> apply)
                with st.expander("💬 用AI纠错 / AI-assisted correction", expanded=False):
                    st.caption("你可以像聊天一样输入自然语言，AI 会先提出建议修改，等待你确认后才会真正改动棋谱。")

                    if "ai_chat_history" not in st.session_state:
                        st.session_state["ai_chat_history"] = []
                    if "ai_pending_proposal" not in st.session_state:
                        st.session_state["ai_pending_proposal"] = None
                    if "ai_chat_input_should_clear" not in st.session_state:
                        st.session_state["ai_chat_input_should_clear"] = False

                    # Streamlit widgets cannot be modified after instantiation in the same run.
                    # Use a flag to clear the input on the next rerun.
                    if st.session_state.get("ai_chat_input_should_clear"):
                        st.session_state["ai_chat_input"] = ""
                        st.session_state["ai_chat_input_should_clear"] = False

                    for m in st.session_state["ai_chat_history"]:
                        role = m.get("role", "assistant")
                        content = m.get("content", "")
                        with st.chat_message(role):
                            st.markdown(content)

                    ai_input = st.text_area(
                        "对话输入",
                        key="ai_chat_input",
                        height=90,
                        placeholder="例如：第38回合白方是 Ra8，黑方是 a4；第39回合白方是 Kd5。或者直接粘贴：38 Ra8 a4 39. Kd5",
                    )

                    col_ai1, col_ai2, col_ai3 = st.columns([1, 1, 1])
                    with col_ai1:
                        if st.button("💬 发送", use_container_width=True, key="ai_chat_send"):
                            if not ai_input.strip():
                                st.error("请输入内容")
                            elif not api_key:
                                st.error("请先配置 API Key")
                            elif not api_base_url or not st.session_state.get("selected_model"):
                                st.error("请先配置 Base URL 并选择模型")
                            else:
                                st.session_state["ai_chat_history"].append({"role": "user", "content": ai_input.strip()})
                                with st.spinner("AI 正在理解并生成建议..."):
                                    try:
                                        proposal = propose_corrections_with_openai_compatible(
                                            api_key=api_key,
                                            base_url=api_base_url,
                                            model=st.session_state["selected_model"],
                                            moves=moves,
                                            user_message=ai_input.strip(),
                                        )
                                        assistant_msg = proposal.get("assistant_message", "").strip() or "已收到。"
                                        st.session_state["ai_chat_history"].append({"role": "assistant", "content": assistant_msg})
                                        if proposal.get("needs_confirmation"):
                                            st.session_state["ai_pending_proposal"] = proposal
                                        st.session_state["ai_chat_input_should_clear"] = True
                                        st.rerun()
                                    except Exception as e:
                                        st.error(f"❌ AI 生成建议失败: {str(e)}")
                    with col_ai2:
                        if st.button("🧹 清空对话", use_container_width=True, key="ai_chat_clear"):
                            st.session_state["ai_chat_history"] = []
                            st.session_state["ai_pending_proposal"] = None
                            st.session_state["ai_chat_input_should_clear"] = True
                            st.rerun()
                    with col_ai3:
                        if st.button("🧾 显示待确认修改", use_container_width=True, key="ai_show_pending"):
                            st.session_state["ai_pending_proposal"] = st.session_state.get("ai_pending_proposal")

                    proposal = st.session_state.get("ai_pending_proposal")
                    if isinstance(proposal, dict) and proposal.get("needs_confirmation"):
                        st.markdown("### 待确认的修改建议")
                        warnings = proposal.get("warnings") or []
                        for w in warnings:
                            st.warning(w)

                        preview = proposal.get("preview") or []
                        # Show only applied-range edits as preview lines.
                        lines = []
                        for d in preview:
                            idx = d.get("idx")
                            rnd = d.get("round")
                            side = d.get("side")
                            old = d.get("old", "")
                            new = d.get("new", "")
                            if idx is None:
                                continue
                            if rnd is None:
                                # derive round/side from idx if missing
                                try:
                                    r = (int(idx) // 2) + 1
                                    s = "W" if int(idx) % 2 == 0 else "B"
                                except Exception:
                                    r, s = "?", "?"
                            else:
                                try:
                                    r = int(rnd)
                                except Exception:
                                    r = rnd
                                s = str(side or "").strip() or ("W" if int(idx) % 2 == 0 else "B")
                            lines.append(f"- 回合 {r} {s}: `{old}` → `{new}`")

                        if lines:
                            st.markdown("\n".join(lines))
                        else:
                            st.info("（没有可应用的修改项）")

                        col_p1, col_p2 = st.columns([1, 1])
                        with col_p1:
                            if st.button("✅ 确认并应用修改", use_container_width=True, key="ai_apply_pending"):
                                edits = proposal.get("edits") or []
                                new_moves, details = apply_edits_to_moves(moves, edits)
                                applied = [d for d in details if d.get("applied")]
                                st.session_state["moves_corrections"] = new_moves
                                result["moves"] = new_moves
                                st.session_state["ocr_result"]["moves"] = new_moves
                                st.session_state["user_confirmed_full_game"] = False
                                st.session_state["user_confirmed_sig"] = None
                                st.session_state["user_accepted_unverified"] = False
                                st.session_state["user_accepted_sig"] = None
                                st.session_state["ai_pending_proposal"] = None
                                st.session_state["ai_chat_history"].append(
                                    {"role": "assistant", "content": f"✅ 已应用修改：{len(applied)} 处。"})
                                st.rerun()
                        with col_p2:
                            if st.button("❌ 不修改", use_container_width=True, key="ai_cancel_pending"):
                                st.session_state["ai_pending_proposal"] = None
                                st.session_state["ai_chat_history"].append(
                                    {"role": "assistant", "content": "好的，我不会修改棋谱。你可以继续描述需要怎么改。"})
                                st.rerun()
                
                # 显示步数统计
                col_a, col_b, col_c = st.columns(3)
                with col_a:
                    st.metric("\u8bc6\u522b\u56de\u5408", (len(moves) + 1) // 2)
                with col_b:
                    st.metric("\u6709\u6548\u56de\u5408(\u5408\u6cd5\u524d\u7f00)", (len(valid_moves) + 1) // 2)
                with col_c:
                    export_rounds = (len(moves) + 1) // 2 if (st.session_state.get("user_confirmed_full_game") or st.session_state.get("user_accepted_unverified")) else (len(valid_moves) + 1) // 2
                    st.metric("\u5bfc\u51fa\u56de\u5408", export_rounds)
                if st.session_state.get("user_confirmed_full_game"):
                    st.caption("\u2705 \u5df2\u786e\u8ba4\uff1a\u5168\u90e8\u56de\u5408\u5747\u53ef\u88ab\u68cb\u89c4\u9a8c\u8bc1\uff0c\u53ef\u5bfc\u51fa\u6807\u51c6 PGN/\u5f15\u64ce\u5206\u6790\u3002")
                elif st.session_state.get("user_accepted_unverified"):
                    st.caption("\u26a0\ufe0f \u5df2\u786e\u8ba4\uff1a\u5c06\u5bfc\u51fa\u5b8c\u6574\u68cb\u8c31\uff08\u672a\u901a\u8fc7\u68cb\u89c4\u9a8c\u8bc1\u7684\u90e8\u5206\u4ecd\u53ef\u80fd\u4e0d\u5408\u6cd5\uff09\u3002")
                 
                # 逐步查看模式
                with st.expander("🔍 逐步查看与确认 / Step-by-Step Review"):
                    st.markdown("**Review by round (one round = White + Black). 10 rounds per column, left to right.**")

                    # Confirming/accepting "unverified" rounds: confirmation requires full chess-rule legality.
                    sig = current_sig
                    is_confirmed = bool(st.session_state.get("user_confirmed_full_game") and st.session_state.get("user_confirmed_sig") == sig)
                    is_accepted = bool(st.session_state.get("user_accepted_unverified") and st.session_state.get("user_accepted_sig") == sig)

                    unverified_exists = len(moves) > len(valid_moves)
                    if unverified_exists and (not is_confirmed) and (not is_accepted):
                        st.info(
                            "\u63d0\u793a\uff1a\u5e26\u201c(\u672a\u9a8c\u8bc1)\u201d\u7684\u56de\u5408\u672a\u901a\u8fc7\u5408\u6cd5\u6027\u9a8c\u8bc1\uff08\u901a\u5e38\u56e0\u4e3a\u4e2d\u9014\u67d0\u6b65\u65e0\u6cd5\u89e3\u6790/\u4e0d\u5408\u6cd5\u5bfc\u81f4\u9a8c\u8bc1\u63d0\u524d\u505c\u6b62\uff09\u3002\u8bf7\u4f18\u5148\u6838\u5bf9\u8fd9\u4e9b\u56de\u5408\u3002"
                        )
                        col_v1, col_v2 = st.columns(2)
                        with col_v1:
                            if st.button("\u2705 \u6211\u786e\u8ba4\u8fd9\u4e9b\u672a\u9a8c\u8bc1\u56de\u5408\u4e5f\u65e0\u8bef\uff08\u8981\u6c42\u68cb\u89c4\u9a8c\u8bc1\u901a\u8fc7\uff09", use_container_width=True, key="confirm_unverified_rounds"):
                                check = check_moves_legality(moves, lang)
                                if check.get("ok"):
                                    st.session_state["user_confirmed_full_game"] = True
                                    st.session_state["user_confirmed_sig"] = sig
                                    st.session_state["user_accepted_unverified"] = False
                                    st.session_state["user_accepted_sig"] = None
                                    st.success("\u2705 \u5df2\u786e\u8ba4\uff1a\u5168\u90e8\u56de\u5408\u90fd\u80fd\u901a\u8fc7\u68cb\u89c4\u9a8c\u8bc1\u3002")
                                    st.rerun()
                                else:
                                    fa = check.get("failed_at") or {}
                                    reason = fa.get("reason") or "unknown"
                                    st.error(
                                        f"\u274c \u65e0\u6cd5\u786e\u8ba4\uff1a\u7b2c {fa.get('round')} \u56de\u5408{fa.get('side')} '{fa.get('move')}' \u4ecd\u65e0\u6cd5\u901a\u8fc7\u68cb\u89c4\u9a8c\u8bc1 ({reason})\u3002"
                                    )
                        with col_v2:
                            if st.button("\u26a0\ufe0f \u6211\u786e\u8ba4\u7eb8\u8d28\u8bb0\u5f55\u65e0\u8bef\uff08\u8df3\u8fc7\u68cb\u89c4\u9a8c\u8bc1\uff0c\u4ecd\u5bfc\u51fa\u5b8c\u6574\u68cb\u8c31\uff09", use_container_width=True, key="accept_unverified_rounds"):
                                st.session_state["user_accepted_unverified"] = True
                                st.session_state["user_accepted_sig"] = sig
                                st.session_state["user_confirmed_full_game"] = False
                                st.session_state["user_confirmed_sig"] = None
                                st.rerun()
                    elif is_confirmed:
                        st.success("\u2705 \u4f60\u5df2\u786e\u8ba4\u6240\u6709\u56de\u5408\u65e0\u8bef\uff08\u5e76\u4e14\u5168\u90e8\u80fd\u901a\u8fc7\u68cb\u89c4\u9a8c\u8bc1\uff09\u3002")
                        if st.button("↩️ \u64a4\u9500\u786e\u8ba4", use_container_width=True, key="revoke_confirm_unverified"):
                            st.session_state["user_confirmed_full_game"] = False
                            st.session_state["user_confirmed_sig"] = None
                            st.session_state["user_accepted_unverified"] = False
                            st.session_state["user_accepted_sig"] = None
                            st.rerun()
                    elif is_accepted:
                        st.warning("\u26a0\ufe0f \u4f60\u5df2\u9009\u62e9\u8df3\u8fc7\u68cb\u89c4\u9a8c\u8bc1\u5bfc\u51fa\u5b8c\u6574\u68cb\u8c31\uff08\u672a\u9a8c\u8bc1\u90e8\u5206\u53ef\u80fd\u4e0d\u5408\u6cd5\uff09\u3002")
                        if st.button("↩️ \u64a4\u9500\uff08\u6062\u590d\u53ea\u5bfc\u51fa\u5408\u6cd5\u524d\u7f00\uff09", use_container_width=True, key="revoke_accept_unverified"):
                            st.session_state["user_accepted_unverified"] = False
                            st.session_state["user_accepted_sig"] = None
                            st.rerun()

                    rounds = []
                    cutoff = len(valid_moves)
                    for idx in range(0, len(moves), 2):
                        round_no = (idx // 2) + 1
                        white_move = moves[idx] if idx < len(moves) else ""
                        black_move = moves[idx + 1] if (idx + 1) < len(moves) else ""
                        if is_confirmed:
                            status = "verified"
                        elif (idx + 2) <= cutoff:
                            status = "verified"
                        elif is_accepted:
                            status = "accepted"
                        else:
                            status = "unverified"
                        rounds.append((round_no, white_move, black_move, status))

                    rounds_per_col = 10
                    col_count = max(1, (len(rounds) + rounds_per_col - 1) // rounds_per_col)
                    cols = st.columns(col_count)

                    for c in range(col_count):
                        start = c * rounds_per_col
                        end = min(start + rounds_per_col, len(rounds))
                        with cols[c]:
                            for round_no, white_move, black_move, status in rounds[start:end]:
                                if status == "unverified":
                                    dim = "opacity:0.55;"
                                    badge = " <span style='color:#999'>(\u672a\u9a8c\u8bc1)</span>"
                                elif status == "accepted":
                                    dim = "opacity:0.85;"
                                    badge = " <span style='color:#999'>(\u5df2\u786e\u8ba4,\u672a\u9a8c\u8bc1)</span>"
                                else:
                                    dim = ""
                                    badge = ""
                                st.markdown(
                                    (
                                        "<div style='font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; "
                                        f"font-size: 14px; line-height: 1.5; {dim}'>"
                                        f"<span style='color:#666'>{round_no}.</span> "
                                        f"<span style='color:#d00000'>{white_move}</span> "
                                        f"<span style='color:#0066ff'>{black_move}</span>{badge}"
                                        "</div>"
                                    ),
                                    unsafe_allow_html=True,
                                )
                
                # 生成 PGN
                st.markdown("---")
                st.subheader(t('pgn_output', lang))
                
                # 更新元数据(从用户输入)
                updated_metadata = {
                    'White': st.session_state.get('white', '?'),
                    'Black': st.session_state.get('black', '?'),
                    'Event': st.session_state.get('event', '?'),
                    'Site': st.session_state.get('site', '?'),
                    'Date': st.session_state.get('date', '?'),
                    'Round': metadata.get('Round', '?'),
                    'Result': st.session_state.get('result', '*')
                }
                
                pgn_validated = generate_pgn(updated_metadata, valid_moves)
                pgn_full = generate_raw_pgn(updated_metadata, moves)

                tab_valid, tab_full = st.tabs(
                    [
                        "\u6807\u51c6 PGN (\u4ec5\u5408\u6cd5\u524d\u7f00)",
                        "\u5b8c\u6574\u68cb\u8c31 (\u672a\u9a8c\u8bc1)",
                    ]
                )

                with tab_valid:
                    if len(moves) > len(valid_moves):
                        st.info(
                            f"\u63d0\u793a\uff1a\u6807\u51c6 PGN \u53ea\u80fd\u5bfc\u51fa\u5230\u7b2c {(len(valid_moves) + 1) // 2} \u56de\u5408\uff0c"
                            "\u56e0\u4e3a\u540e\u7eed\u5b58\u5728\u4e0d\u5408\u6cd5/\u672a\u80fd\u9a8c\u8bc1\u7684\u7740\u6cd5\u3002"
                        )
                    st.text_area(
                        t('pgn_format', lang),
                        value=pgn_validated,
                        height=260,
                        key="pgn_output_validated",
                    )
                    st.download_button(
                        label=t('download_pgn', lang),
                        data=pgn_validated,
                        file_name=f"chess_game_validated_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pgn",
                        mime="application/x-chess-pgn",
                        use_container_width=True,
                    )

                with tab_full:
                    if not st.session_state.get("user_accepted_unverified") and len(moves) > len(valid_moves):
                        st.warning(
                            "\u8be5\u68cb\u8c31\u5305\u542b\u672a\u901a\u8fc7\u68cb\u89c4\u9a8c\u8bc1\u7684\u56de\u5408\uff0c"
                            "\u4ec5\u7528\u4e8e\u4fdd\u5b58/\u624b\u5de5\u7ee7\u7eed\u4fee\u6b63\uff0c\u4e0d\u4fdd\u8bc1\u53ef\u5728 PGN \u5de5\u5177\u4e2d\u6b63\u5e38\u89e3\u6790\u3002"
                        )
                    st.text_area(
                        "\u5b8c\u6574\u68cb\u8c31 (raw)",
                        value=pgn_full,
                        height=260,
                        key="pgn_output_full",
                    )
                    st.download_button(
                        label=t('download_pgn', lang),
                        data=pgn_full,
                        file_name=f"chess_game_full_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pgn",
                        mime="application/x-chess-pgn",
                        use_container_width=True,
                    )
            
            else:
                st.info(t('upload_first', lang))

if __name__ == "__main__":
    main()
