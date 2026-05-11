#!/usr/bin/env python3
"""
TON Avatar Generator — Telegram Bot
Генерирует премиальные минималистичные аватарки с .ton доменом
"""

import asyncio
import io
import os
import sys
import logging
import urllib.request

from aiogram import Bot, Dispatcher, Router, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    BufferedInputFile,
    CallbackQuery,
)
from aiogram.enums import ParseMode

from PIL import Image, ImageDraw, ImageFont, ImageFilter
from aiohttp import web

# ──────────────────────── Logging ────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("TONAvatarBot")

# ──────────────────────── Config ─────────────────────────
BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    logger.error("FATAL: BOT_TOKEN environment variable is not set!")
    sys.exit(1)

PORT = int(os.environ.get("PORT", 10000))
AVATAR_SIZE = 1024

# ──────────────────────── Color Presets ──────────────────
# (display_name, color_top, color_bottom)
PRESETS = [
    ("⚫️ Black",    "#0a0a0a", "#161616"),
    ("🌙 Midnight",  "#0c1220", "#152035"),
    ("🔵 Ocean",     "#091a2a", "#112a42"),
    ("💜 Violet",    "#170a30", "#261050"),
    ("❤️ Crimson",   "#2a0a16", "#441022"),
    ("💚 Emerald",   "#092a18", "#104428"),
    ("🟠 Ember",     "#2a1608", "#442410"),
    ("🤍 Snow",      "#e2e6ea", "#cdd3da"),
]

# ──────────────────────── Font Cache ─────────────────────
_font_path: str | None = None


def _download_font(target: str) -> bool:
    """Download Inter font from Google Fonts."""
    urls = [
        "https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bslnt%2Cwght%5D.ttf",
        "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSans/NotoSans-Bold.ttf",
    ]
    for url in urls:
        try:
            logger.info("Downloading font from %s ...", url[:60])
            urllib.request.urlretrieve(url, target)
            if os.path.getsize(target) > 100_000:
                logger.info("Font downloaded: %s", target)
                return True
            os.remove(target)
        except Exception as e:
            logger.warning("Font download failed (%s): %s", url[:40], e)
    return False


def _get_font_path() -> str | None:
    global _font_path
    if _font_path is not None:
        return _font_path or None

    # 1. Check system fonts
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            _font_path = p
            logger.info("Using system font: %s", p)
            return p

    # 2. Download
    target = "/tmp/ton_avatar_font.ttf"
    if _download_font(target):
        _font_path = target
        return target

    _font_path = ""
    logger.warning("No font available, using PIL default")
    return None


def get_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = _get_font_path()
    if path:
        try:
            font = ImageFont.truetype(path, size)
            # Try to set bold weight for variable fonts
            try:
                font.set_variation_by_axes([800])  # wght=800
            except Exception:
                pass
            return font
        except Exception:
            pass
    return ImageFont.load_default(size=size)


# ──────────────────────── Color Utils ────────────────────
def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def luminance(hex_color: str) -> float:
    r, g, b = hex_to_rgb(hex_color)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def text_colors(bg_hex: str) -> tuple[tuple, tuple, tuple]:
    """Return (main_color, ton_color, shadow_color) based on bg brightness."""
    if luminance(bg_hex) > 0.5:
        return (20, 20, 25, 245), (20, 20, 25, 170), (0, 0, 0, 25)
    else:
        return (255, 255, 255, 245), (255, 255, 255, 170), (0, 0, 0, 50)


# ──────────────────────── Avatar Generation ──────────────
def _gradient_bg(size: int, c1: str, c2: str) -> Image.Image:
    """Create vertical gradient background with smoothstep easing."""
    img = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(img)
    r1, g1, b1 = hex_to_rgb(c1)
    r2, g2, b2 = hex_to_rgb(c2)

    for y in range(size):
        t = y / size
        t_e = t * t * (3 - 2 * t)  # smoothstep
        r = int(r1 + (r2 - r1) * t_e)
        g = int(g1 + (g2 - g1) * t_e)
        b = int(b1 + (b2 - b1) * t_e)
        draw.line([(0, y), (size - 1, y)], fill=(r, g, b, 255))

    return img


def _liquid_glass(img: Image.Image) -> Image.Image:
    """Apply liquid glass (visionOS-style) circular overlay."""
    size = img.size[0]
    cx, cy = size // 2, size // 2
    radius = int(size * 0.40)

    # ── Shadow (behind glass) ──
    shadow_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    for off in range(18, 0, -1):
        alpha = int(14 * (1 - off / 18))
        sd.ellipse(
            [cx - radius + off - 2, cy - radius + off + 5,
             cx + radius + off - 2, cy + radius + off + 5],
            fill=(0, 0, 0, alpha),
        )
    with_shadow = Image.alpha_composite(img, shadow_layer)

    # ── Blurred background for glass ──
    blurred = img.filter(ImageFilter.GaussianBlur(radius=22))

    # ── Circular mask ──
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse(
        [cx - radius, cy - radius, cx + radius, cy + radius], fill=255
    )
    glass_bg = Image.composite(blurred, with_shadow, mask)

    # ── Glass overlay layer ──
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    # Main frosted tint
    d.ellipse(
        [cx - radius, cy - radius, cx + radius, cy + radius],
        fill=(255, 255, 255, 26),
    )

    # Inner lighter ring
    inner = int(radius * 0.92)
    d.ellipse(
        [cx - inner, cy - inner, cx + inner, cy + inner],
        fill=(255, 255, 255, 8),
    )

    # Edge highlights (outer ring glow)
    for i in range(8):
        a = max(0, 110 - i * 16)
        d.ellipse(
            [cx - radius + i, cy - radius + i,
             cx + radius - i, cy + radius - i],
            outline=(255, 255, 255, a),
            width=1,
        )

    # Specular highlight — top area
    for f in range(25, 0, -1):
        frac = f / 25
        sr = int(radius * 0.55 * frac)
        sa = int(18 * (1 - frac ** 1.5))
        if sr > 0 and sa > 0:
            d.ellipse(
                [cx - sr,
                 cy - int(radius * 0.36) - int(sr * 0.28),
                 cx + sr,
                 cy - int(radius * 0.36) + int(sr * 0.28)],
                fill=(255, 255, 255, sa),
            )

    # Bottom subtle dark gradient (depth)
    for f in range(20, 0, -1):
        frac = f / 20
        sr = int(radius * 0.9 * frac)
        sa = int(8 * (1 - frac ** 2))
        if sr > 0 and sa > 0:
            d.ellipse(
                [cx - sr,
                 cy + int(radius * 0.15) - int(sr * 0.25),
                 cx + sr,
                 cy + int(radius * 0.15) + int(sr * 0.25)],
                fill=(0, 0, 0, sa),
            )

    result = Image.alpha_composite(glass_bg, overlay)
    return result


def _safe_font_size(
    draw: ImageDraw.Draw, text: str, max_width: int, start_size: int
) -> int:
    """Find the largest font size that fits within max_width."""
    size = start_size
    while size > 16:
        font = get_font(size)
        bbox = draw.textbbox((0, 0), text, font=font)
        w = bbox[2] - bbox[0]
        if w <= max_width:
            return size
        size -= 2
    return size


def generate_avatar(
    domain: str,
    color1: str,
    color2: str,
    liquid_glass: bool = False,
) -> bytes:
    """Generate a premium avatar and return PNG bytes."""
    size = AVATAR_SIZE
    cx, cy = size // 2, size // 2

    # ── 1. Background ──
    img = _gradient_bg(size, color1, color2)

    # ── 2. Liquid glass effect ──
    if liquid_glass:
        img = _liquid_glass(img)

    draw = ImageDraw.Draw(img)

    # ── 3. Prepare text ──
    full_text = f"{domain}.ton"
    main_col, ton_col, shadow_col = text_colors(color1)

    # Calculate safe font size (62% of canvas for circle-crop safety)
    max_text_w = int(size * 0.62)
    font_size = _safe_font_size(draw, full_text, max_text_w, int(size * 0.14))
    font = get_font(font_size)

    # ── 4. Measure parts ──
    gap = int(font_size * 0.04)

    d_bbox = draw.textbbox((0, 0), domain, font=font)
    t_bbox = draw.textbbox((0, 0), ".ton", font=font)
    d_w = d_bbox[2] - d_bbox[0]
    t_w = t_bbox[2] - t_bbox[0]
    total_w = d_w + gap + t_w

    # ── 5. Draw text (two-part: domain + .ton) ──
    domain_cx = cx - total_w / 2 + d_w / 2
    ton_cx = cx + total_w / 2 - t_w / 2

    so = max(1, size // 400)  # shadow offset

    # Domain shadow + text
    draw.text(
        (domain_cx + so, cy + so), domain,
        font=font, fill=shadow_col, anchor="mm",
    )
    draw.text(
        (domain_cx, cy), domain,
        font=font, fill=main_col, anchor="mm",
    )

    # .ton shadow + text (slightly transparent)
    draw.text(
        (ton_cx + so, cy + so), ".ton",
        font=font, fill=shadow_col, anchor="mm",
    )
    draw.text(
        (ton_cx, cy), ".ton",
        font=font, fill=ton_col, anchor="mm",
    )

    # ── 6. Decorative thin line under text ──
    line_w = total_w * 0.5
    line_y = cy + font_size * 0.55
    line_x1 = cx - line_w / 2
    line_x2 = cx + line_w / 2
    line_col = (0, 0, 0, 35) if luminance(color1) > 0.5 else (255, 255, 255, 35)

    for i in range(2):
        draw.line(
            [(line_x1, line_y + i), (line_x2, line_y + i)],
            fill=line_col, width=1,
        )

    # ── 7. Subtle vignette ──
    vignette = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vignette)
    for i in range(60):
        alpha = int(18 * (1 - i / 60))
        vd.rectangle(
            [i, i, size - 1 - i, size - 1 - i],
            outline=(0, 0, 0, alpha),
        )
    img = Image.alpha_composite(img, vignette)

    # ── 8. Export ──
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    buf.seek(0)
    return buf.read()


# ──────────────────────── FSM States ─────────────────────
class AvatarFlow(StatesGroup):
    domain = State()
    color = State()
    custom_color = State()
    glass = State()


# ──────────────────────── Router ─────────────────────────
router = Router()


def _color_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    for i in range(0, len(PRESETS), 2):
        row = []
        for j in range(2):
            if i + j < len(PRESETS):
                name, c1, c2 = PRESETS[i + j]
                row.append(
                    InlineKeyboardButton(
                        text=name,
                        callback_data=f"c:{c1}:{c2}",
                    )
                )
        buttons.append(row)
    buttons.append(
        [InlineKeyboardButton(text="🎨 Свой цвет (HEX)", callback_data="custom_color")]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def _glass_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Включить", callback_data="g:1"),
                InlineKeyboardButton(text="⬜ Без стекла", callback_data="g:0"),
            ]
        ]
    )


def _esc(text: str) -> str:
    """Escape text for MarkdownV2."""
    escape_chars = "_*[]()~`>#+-=|{}.!"
    for ch in escape_chars:
        text = text.replace(ch, f"\\{ch}")
    return text


# ── /start ──
@router.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🎨 *Привет\\! Я — генератор TON\\-аватарок*\n\n"
        "Создаю минималистичные премиум\\-аватарки с вашим "
        "\\.ton доменом\\.\n\n"
        "✦ Квадратный формат 1024×1024\n"
        "✦ Минималистичный фон с лёгким градиентом\n"
        "✦ Эффект Liquid Glass \\(по желанию\\)\n"
        "✦ Адаптация под круг\n\n"
        "Нажмите /new чтобы создать аватарку\\!",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ── /new ──
@router.message(Command("new"))
async def cmd_new(message: types.Message, state: FSMContext):
    await state.set_state(AvatarFlow.domain)
    await message.answer(
        "📝 Введите ваш домен \\(без \\.ton\\):\n\n"
        "_Например: alice_",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ── Domain input ──
@router.message(AvatarFlow.domain)
async def step_domain(message: types.Message, state: FSMContext):
    raw = message.text.strip().lower()
    domain = raw.replace(".ton", "").strip()

    if not domain or len(domain) > 64 or not all(
        c.isalnum() or c in "-_" for c in domain
    ):
        await message.answer(
            "❌ Некорректный домен\\. Используйте буквы, цифры, \\- и \\_\\:"
        )
        return

    await state.update_data(domain=domain)
    await state.set_state(AvatarFlow.color)
    await message.answer("🎨 Выберите цвет фона:", reply_markup=_color_keyboard())


# ── Custom color button ──
@router.callback_query(F.data == "custom_color")
async def step_custom_color(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AvatarFlow.custom_color)
    await callback.message.edit_text(
        "🎨 Отправьте цвет в формате HEX:\n\n"
        "_Например: \\#1a1a2e или \\#ff5500_",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    await callback.answer()


@router.message(AvatarFlow.custom_color)
async def step_custom_color_text(message: types.Message, state: FSMContext):
    color = message.text.strip()
    if not color.startswith("#"):
        color = "#" + color
    try:
        if len(color) != 7:
            raise ValueError
        r, g, b = hex_to_rgb(color)
    except (ValueError, IndexError):
        await message.answer("❌ Неверный формат\\. Введите как \\#RRGGBB:")
        return

    # Generate secondary gradient color
    color2 = "#{:02x}{:02x}{:02x}".format(
        min(255, r + 18), min(255, g + 18), min(255, b + 18)
    )

    await state.update_data(color1=color, color2=color2)
    await state.set_state(AvatarFlow.glass)
    await message.answer(
        "🪟 Включить эффект Liquid Glass?", reply_markup=_glass_keyboard()
    )


# ── Color preset callback ──
@router.callback_query(F.data.startswith("c:"))
async def step_color(callback: CallbackQuery, state: FSMContext):
    _, c1, c2 = callback.data.split(":")
    await state.update_data(color1=c1, color2=c2)
    await state.set_state(AvatarFlow.glass)
    await callback.message.edit_text(
        "🪟 Включить эффект Liquid Glass?",
        reply_markup=_glass_keyboard(),
    )
    await callback.answer()


# ── Glass toggle → Generate ──
@router.callback_query(F.data.startswith("g:"))
async def step_glass(callback: CallbackQuery, state: FSMContext):
    liquid_glass = callback.data == "g:1"

    data = await state.get_data()
    domain = data.get("domain", "user")
    color1 = data.get("color1", "#0c1220")
    color2 = data.get("color2", "#152035")

    await callback.message.edit_text("⏳ Генерирую аватарку…")
    await callback.answer()

    try:
        loop = asyncio.get_running_loop()
        png_bytes = await loop.run_in_executor(
            None, generate_avatar, domain, color1, color2, liquid_glass
        )

        glass_status = "🪟 Liquid Glass: ВКЛ" if liquid_glass else "⬜ Liquid Glass: ВЫКЛ"
        safe_domain = _esc(domain)

        await callback.message.reply_photo(
            photo=BufferedInputFile(png_bytes, filename=f"{domain}.ton.png"),
            caption=(
                f"✅ *Аватарка для {safe_domain}\\.ton готова\\!*\n\n"
                f"{glass_status}\n\n"
                "📐 1024×1024 • квадрат \\+ круг\n\n"
                "Нажмите /new чтобы создать новую\\."
            ),
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        await callback.message.delete()

    except Exception as e:
        logger.error("Avatar generation failed: %s", e, exc_info=True)
        await callback.message.edit_text(
            "❌ Ошибка при генерации\\. Попробуйте снова: /new"
        )

    await state.clear()


# ── /help ──
@router.message(Command("help"))
async def cmd_help(message: types.Message):
    await message.answer(
        "📖 *Помощь*\n\n"
        "/new — создать аватарку\n"
        "/start — приветствие\n"
        "/help — эта команда\n\n"
        "Аватарка генерируется 1024×1024\\. "
        "Вся важная информация в центре — "
        "при обрезке в круг всё видно\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ──────────────────────── Health‑check server ────────────
async def _health(request: web.Request) -> web.Response:
    return web.Response(text="OK")


async def _start_web_server():
    app = web.Application()
    app.router.add_get("/", _health)
    app.router.add_get("/health", _health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logger.info("Health-check server on port %d", PORT)


# ──────────────────────── Main ───────────────────────────
async def main():
    # Preload font
    _get_font_path()

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)

    # Start web server for Render health checks
    await _start_web_server()

    logger.info("Bot starting polling…")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
