# env-guard

> 🌐 [English](README.md) | **O'zbekcha**

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](#ornatish)

`.env` fayllarini `.env.example` bilan solishtirish, tasodifan sizib chiqqan maxfiy kalitlarni aniqlash va `.env.example` shablonini doimo tartibli saqlash uchun **tashqi kutubxonalarsiz (zero-dependency) Python CLI vositasi**.

## Imkoniyatlari

- **`env-guard check`** — `.env` faylini `.env.example` bilan solishtirib quyidagilarni aniqlaydi:
  - Yetishmayotgan majburiy kalitlar (missing keys)
  - `.env.example` da ko'rsatilmagan ortiqcha kalitlar (extra keys)
  - Bo'sh qiymatlar va to'ldirilmagan shablon qiymatlar (`your_api_key_here`, `CHANGEME`, `<secret>`, `{{VAR}}`)
  - Takrorlangan kalitlar va sintaksis xatolari
- **`env-guard scan`** — `.env.example` (yoki boshqa fayllar) ichidan sizib chiqqan haqiqiy maxfiy kalitlarni (AWS, GitHub, Stripe, Slack, Google, OpenAI, Telegram, JWT, Private Key va yuqori entropiyali secret'lar) qidiradi hamda `.env` fayli `.gitignore` ga qo'shilganini tekshiradi.
- **`env-guard sync`** — `.env` faylidan maxfiy qiymatlarni olib tashlab, izohlar va tuzilishni saqlagan holda `.env.example` faylini yaratadi yoki yangilaydi.
- **`env-guard init`** — `.env.example` asosida yangi lokal `.env` faylini xavfsiz yaratadi.
- **CI/CD uchun tayyor** — `--strict`, `--json`, `--no-color`, `NO_COLOR` va aniq exit kodlar (`0` = muvaffaqiyatli, `1` = xato).

## O'rnatish

Manbadan o'rnatish (hech qanday qo'shimcha paket talab qilmaydi):

```bash
git clone https://github.com/xolmirov/env-guard.git
cd env-guard
pip install -e .
```

O'rnatilganini tekshirish:

```bash
env-guard --version
```

## Tezkor foydalanish

### 1. `.env` faylini `.env.example` bilan tekshirish

```bash
env-guard check
```

CI/CD uchun qat'iy rejim (ogohlantirishlarni ham xato sifatida hisoblaydi) yoki JSON format:

```bash
env-guard check --strict
env-guard check --json
```

### 2. Sizib chiqqan kalitlar va `.gitignore` ni tekshirish

```bash
env-guard scan
env-guard scan .env.example .env.production.example
```

Aniqlangan maxfiy qiymatlar avtomatik yashiriladi (masalan, `AKIA****MPLE`), shuning uchun CI loglarida to'liq kalitlar ko'rinib qolmaydi.

### 3. `.env` → `.env.example` sinxronizatsiya

```bash
# Faylga yozmasdan oldindan ko'rish
env-guard sync --dry-run

# Barcha qiymatlarni tozalab .env.example yozish
env-guard sync

# Maxfiy bo'lmagan standart qiymatlarni (PORT, HOST, DEBUG, NODE_ENV) saqlab qolish
env-guard sync --keep-safe
```

### 4. Yangi dasturchilar uchun `.env` yaratish

```bash
env-guard init
```

## GitHub Actions bilan ishlatish

CI workflow'ingizga quyidagi qadamni qo'shishingiz mumkin:

```yaml
- name: Check for leaked secrets in .env.example
  run: env-guard scan .env.example
```

## Dasturlash va testlar

Barcha testlarni ishga tushirish (Python'ning standart `unittest` moduli bilan):

```bash
python -m unittest discover -s tests -v
```

## Litsenziya

MIT © [LICENSE](LICENSE)
