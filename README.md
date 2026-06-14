# 🎮 Gaming Price Scout

ابزار خط فرمان Python برای مقایسه سریع قیمت قطعات گیمینگ از **Digikala** و **eTechShop**.

---

## ویژگی‌ها

| ویژگی | توضیح |
|---|---|
| 🔍 واکشی هوشمند | تشخیص خودکار فروشگاه بر اساس URL |
| 🏷️ دسته‌بندی قطعات | شناسایی GPU، CPU، RAM، SSD و ۱۰ نوع دیگر |
| 💰 بهترین قیمت | نمایش ارزان‌ترین گزینه برای هر قطعه |
| 🐢 Scraping مؤدبانه | تأخیر قابل تنظیم بین درخواست‌ها |
| 🛡️ مقاوم در برابر خطا | مدیریت timeout، HTTP error، تغییرات HTML |

---

## نصب

```bash
# ۱. کلون یا دانلود repo
git clone https://github.com/YOUR_USERNAME/gaming-price-scout.git
cd gaming-price-scout

# ۲. (پیشنهادی) محیط مجازی
python -m venv .venv
source .venv/bin/activate      # Linux / macOS
.venv\Scripts\activate         # Windows

# ۳. نصب وابستگی‌ها
pip install -r requirements.txt
```

---

## نحوه استفاده

```bash
# یک محصول
python cli.py https://www.digikala.com/product/dkp-12345678/

# چند محصول از هر دو فروشگاه
python cli.py \
  https://www.digikala.com/product/dkp-12345678/ \
  https://etechshop.ir/product/rtx-4070-super/ \
  https://etechshop.ir/product/ryzen-5-7600x/

# خواندن URLها از فایل متنی (یک URL در هر خط)
xargs python cli.py < urls.txt
```

### نمونه خروجی

```
  ╔═══════════════════════════════════════╗
  ║   🎮  Gaming Price Scout  🎮          ║
  ╚═══════════════════════════════════════╝

  در حال بررسی 3 محصول …

  → [1/3] Fetching: https://www.digikala.com/product/dkp-12345678/
  → [2/3] Fetching: https://etechshop.ir/product/rtx-4070-super/
  → [3/3] Fetching: https://etechshop.ir/product/ryzen-5-7600x/

  ┌──────────────────────────────────────────────────────────────────────┐
  │                         نتایج محصولات                               │
  └──────────────────────────────────────────────────────────────────────┘

  1.  [Digikala]  GPU
      نام محصول: ASUS Dual GeForce RTX 4070 SUPER OC 12GB
      قیمت:     48,500,000 تومان
      وضعیت:    ✓ موجود
  ...

  ╔══════════════════════════════════════════════════╗
  ║         بهترین قیمت برای هر قطعه            ║
  ╚══════════════════════════════════════════════════╝

  ▸ GPU
      بهترین قیمت: 46,200,000 تومان
      محصول:       RTX 4070 Super – eTechShop
      فروشگاه:     etechshop
      گزینه‌های دیگر:
        • 48,500,000 تومان  (+4.8%)  ASUS Dual RTX 4070 SUPER OC
```

---

## پیکربندی

تنظیمات در [`scraper/config.py`](scraper/config.py) قرار دارند:

| متغیر | پیش‌فرض | توضیح |
|---|---|---|
| `REQUEST_TIMEOUT` | `15` | ثانیه انتظار پاسخ سرور |
| `DELAY_BETWEEN_REQUESTS` | `2.0` | فاصله بین درخواست‌ها (ثانیه) |
| `USER_AGENT` | Chrome 124 | رشته User-Agent |
| `COMPONENT_KEYWORDS` | دیکشنری | کلمات کلیدی دسته‌بندی قطعات |

---

## ساختار پروژه

```
gaming-price-scout/
├── cli.py                    # نقطه ورود CLI
├── requirements.txt
├── README.md
└── scraper/
    ├── __init__.py
    ├── config.py             # تنظیمات مرکزی
    ├── digikala_scraper.py   # scraper دیجیکالا
    └── etechshop_scraper.py  # scraper eTechShop
```

---

## نکات فنی و فرضیات HTML

### Digikala
Digikala از Next.js با SSR استفاده می‌کند. اطلاعات قیمت در بلوک
`<script id="__NEXT_DATA__">` به صورت JSON تعبیه شده‌اند. scraper اول این
مسیر را می‌پیماید:

```
props → pageProps → data → product → default_variant → price → rrp_price
```

در صورت شکست، به selector‌های HTML مانند `[data-testid="price-final"]` برمی‌گردد.

**اگر قیمت‌ها خالی بودند:** Digikala ساختار JSON خود را تغییر داده است.
کلید مسیر را در `_price_from_next_data()` به‌روز کنید.

### eTechShop
eTechShop بر پایه WooCommerce اجرا می‌شود. Selector‌های استاندارد:

| فیلد | Selector |
|---|---|
| عنوان | `h1.product_title` |
| قیمت | `p.price .woocommerce-Price-amount bdi` |
| موجودی | `p.stock.in-stock` / `p.stock.out-of-stock` |

---

## محدودیت‌های قانونی و اخلاقی

> **⚠️ این ابزار صرفاً برای استفاده شخصی، آموزشی و غیرتجاری طراحی شده است.**

- **فقط** URLهایی را scrape می‌کند که کاربر به‌صراحت وارد کرده است.
- پیش از هر استفاده، `robots.txt` و شرایط خدمات سایت هدف را بررسی کنید.
- تأخیر بین درخواست‌ها (پیش‌فرض ۲ ثانیه) حفظ کنید تا بار سرورها را کاهش دهید.
- از هیچ API خصوصی یا reverse-engineered endpoint استفاده نمی‌شود.
- داده‌های جمع‌آوری‌شده را در سیستم‌های تجاری توزیع نکنید.
- اگر یک سایت درخواست صریح داشت که scraping نشود، آن را محترم بشمارید.

---

## افزودن فروشگاه جدید

۱. فایل جدید `scraper/newsite_scraper.py` بسازید.
۲. تابع `fetch_product_info(url, session) -> dict` با همان ساختار خروجی پیاده‌سازی کنید.
۳. hostname جدید را در تابع `_detect_scraper()` در `cli.py` اضافه کنید.

---

## مجوز

MIT License – برای استفاده شخصی و آموزشی آزاد است.
