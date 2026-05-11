# 🎨 TON Avatar Generator Bot

Telegram-бот для генерации премиальных минималистичных аватарок с `.ton` доменом.

## ✨ Возможности

- Квадратные аватарки 1024×1024 (адаптированы под круглую обрезку)
- Минималистичный фон: один цвет или лёгкий градиент
- 8 пресетов цветов + свой HEX-цвет
- Эффект **Liquid Glass** (visionOS-style, опционально)
- Домен `.ton` по центру с разделением стилей (домен + `.ton`)

## 🚀 Деплой на Render

### Шаг 1. Создайте Telegram бота

1. Откройте [@BotFather](https://t.me/BotFather) в Telegram
2. Отправьте `/newbot`
3. Придумайте имя и username
4. Скопируйте **BOT_TOKEN** (вида `123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11`)

### Шаг 2. Подготовьте репозиторий

Создайте GitHub/GitLab репозиторий с тремя файлами:
```
├── bot.py
├── requirements.txt
└── README.md
```

Запушьте код.

### Шаг 3. Создайте сервис на Render

1. Зарегистрируйтесь на [render.com](https://render.com)
2. Нажмите **New → Web Service**
3. Подключите ваш GitHub/GitLab аккаунт и выберите репозиторий
4. Настройте:
   - **Name**: `ton-avatar-bot` (или любой)
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `python bot.py`
   - **Instance Type**: `Free`

### Шаг 4. Добавьте переменные окружения

В настройках сервиса (раздел **Environment**) добавьте:

| Key | Value |
|-----|-------|
| `BOT_TOKEN` | Ваш токен от BotFather |

Нажмите **Save Changes** — сервис пересоберётся и запустится.

### Шаг 5. Проверка

- Откройте `https://ваш-сервис.onrender.com/` — должно вернуть `OK`
- Напишите боту `/start` в Telegram

## 🛠 Альтернатива: Background Worker

Если вы не хотите держать веб-сервер:

1. Создайте **New → Background Worker** вместо Web Service
2. Остальные настройки те же
3. Start Command: `python bot.py`
4. Health-check сервер всё равно запустится, но не будет доступен извне

> ⚠️ **Важно для Free Tier**: Web Service засыпает через 15 минут неактивности. Для постоянной работы бота используйте [UptimeRobot](https://uptimerobot.com) (бесплатно) — настройте HTTP ping на `https://ваш-сервис.onrender.com/health` каждые 5 минут.

## 💻 Локальный запуск

```bash
# Установите зависимости
pip install -r requirements.txt

# Установите токен
export BOT_TOKEN="ваш_токен"

# Запустите
python bot.py
```

## 📱 Использование

1. `/start` — приветствие
2. `/new` — начать создание аватарки
3. Введите домен (без `.ton`)
4. Выберите цвет фона
5. Включите/выключите Liquid Glass
6. Получите готовую аватарку!
