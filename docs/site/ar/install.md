---
ar-source: start/install
ar-status: draft
---

<div dir="rtl" lang="ar">

# التثبيت

هذه الصفحة مسودة قيد المراجعة ولا يُعتمد عليها بعد.

يحتاج FlahaX إلى Python 3.11 أو أحدث، ولا يحتاج عند التشغيل إلى أي حزمة من طرف ثالث. ثبّته في
بيئة افتراضية (virtual environment)، وهي مجلد مستقل يُثبَّت فيه FlahaX مع Python الخاص به بعيدًا
عن بقية النظام:

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux and macOS: source .venv/bin/activate
python -m pip install flahax
```

السطران اللذان يبدآن بالعلامة `#` يذكران أمر تفعيل البيئة الافتراضية: الأول في Windows
PowerShell، والثاني في Linux و macOS. شغّل الأمر الذي يناسب نظامك قبل أمر التثبيت.

الإصدار المنشور هو **0.7.2** (<bdi dir="ltr">2026-12-05</bdi>)، وتثبّته بالأمر `python -m pip install flahax==0.7.2`.
أما نسخة المصدر المحلية (checkout) هذه فإصدارها **<bdi dir="ltr">0.7.3.dev0</bdi>**، وهو إصدار تطوير (development
version) لم يُنشر بعد؛ ولتثبيت نسخة مصدر محلية راجعتَها استعمل الأمر `python -m pip install .`.
تحقّق من الإصدار المثبّت بالأمر `flahax --version`، ولا تستبدل إصدارًا بآخر دون أن تذكر ذلك.

## التحقق من الإصدار المثبّت

```bash
flahax --version
```

إن لم يتعرّف النظام على الأمر `flahax`، فشغّل `python -m flahax --version`: ربما وضع pip البرنامج
`flahax` في مجلد غير مدرج في PATH، وهي قائمة المجلدات التي يبحث فيها النظام عن الأوامر. يذكر
تحذير pip اسم ذلك المجلد.

## الترقية

لتثبيت إصدار أحدث مكان الموجود (upgrade):

```bash
python -m pip install --upgrade flahax
```

في كل بيئة Python إصدار واحد فقط من FlahaX. إن أردت الاحتفاظ بإصدار أقدم للمقارنة، فثبّته في
بيئة افتراضية خاصة به.

## تجربة تغييرات لم تُنشر بعد

بين إصدار وآخر تحمل كل الإيداعات (commits) على الفرع `main` رقم إصدار التطوير نفسه، فقد يُبقي
الخيار `--upgrade` وحده الملفات الموجودة لديك كما هي. لذلك أعد التثبيت تثبيتًا قسريًا
(force-reinstall) بدلًا منه:

```bash
python -m pip install --force-reinstall --no-deps "git+https://github.com/rafatahmed/Flahax.git@main"
```

## إن حدثت مشكلة

راجع [قسم التثبيت والترقية (Installing and upgrading)](../reference/manual.md#installing-and-upgrading)
في فصل حل المشكلات من الدليل، وهو بالإنجليزية.

**التالي:** [أول دفعة لك](../start/first-batch.md) بالأمر `flahax mix` (بالإنجليزية إلى أن تُنشر
صفحتها العربية)، أو [أول وصفة لك بلغة Python](../start/first-recipe.md) (بالإنجليزية).

قبل أن تعمل دون اتصال بالإنترنت، اتبع [استعمال FlahaX دون اتصال (Use FlahaX offline)](../start/offline.md)
(بالإنجليزية) لتحتفظ بالدليل المثبّت، والموقع كاملًا، وملف المثال (example profile)، والمدخلات
المحفوظة.

</div>
