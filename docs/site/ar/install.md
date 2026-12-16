---
ar-source: start/install
ar-status: draft
---

<div dir="rtl" lang="ar">

# التثبيت

هذه الصفحة مسودة قيد المراجعة ولا يُعتمد عليها بعد.

يحتاج FlahaX إلى Python 3.11 أو أحدث، ولا يعتمد عند التشغيل على أي حزمة من طرف ثالث. ثبّته في
بيئة افتراضية (virtual environment)، وهي مجلد مستقل يُثبَّت فيه FlahaX مع Python الخاص به بعيدًا
عن بقية النظام:

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux and macOS: source .venv/bin/activate
python -m pip install flahax
```

السطران اللذان يبدآن بالعلامة `#` تعليقان لا يُنفَّذان، وفي كلٍّ منهما بعد النقطتين أمرُ تفعيل
(activate) البيئة الافتراضية: الأول لـ Windows PowerShell، والثاني لـ Linux و macOS. بعد إنشاء
البيئة شغّل الأمر الذي يناسب نظامك، دون العلامة `#` واسم النظام، ثم شغّل أمر التثبيت.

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

للترقية (upgrade)، أي تثبيت إصدار أحدث مكان الإصدار الموجود:

```bash
python -m pip install --upgrade flahax
```

في كل بيئة Python إصدار واحد فقط من FlahaX. إن أردت الاحتفاظ بإصدار أقدم للمقارنة، فثبّته في
بيئة افتراضية خاصة به.

## تجربة تغييرات لم تُنشر بعد

بين إصدار وآخر تحمل كل الإيداعات (commits) على الفرع (branch) `main` رقم إصدار التطوير نفسه،
فقد يُبقي الخيار `--upgrade` وحده الملفات الموجودة لديك كما هي. لذلك استعمل بدلًا منه إعادة
التثبيت القسري (force-reinstall):

```bash
python -m pip install --force-reinstall --no-deps "git+https://github.com/rafatahmed/Flahax.git@main"
```

## إن حدثت مشكلة

راجع [قسم التثبيت والترقية (Installing and upgrading)](../reference/manual.md#installing-and-upgrading)
في فصل حل المشكلات من دليل الاستخدام (manual)، وهو بالإنجليزية.

**التالي:** [أول دفعة لك](../start/first-batch.md) بالأمر `flahax mix` (بالإنجليزية إلى أن تُنشر
صفحتها العربية)، أو [أول وصفة لك بلغة Python](../start/first-recipe.md) (بالإنجليزية).

قبل أن تعمل دون اتصال بالإنترنت، اتبع [استعمال FlahaX دون اتصال (Use FlahaX offline)](../start/offline.md)
(بالإنجليزية) لتحتفظ بالدليل المثبّت، والموقع كاملًا، وملف Sonneveld المرفق مثالًا (example profile)، والمدخلات
المحفوظة.

</div>
