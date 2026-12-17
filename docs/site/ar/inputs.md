---
ar-source: grower/inputs
ar-status: reviewed
ar-source-sha256: b7b274f7e7476f46f6fcfd3cd521805dd22772a15e6b2eaf36a77d47f55eaa9c
---

<div dir="rtl" lang="ar">

# ما تحتاجه قبل البدء


جهّز ما يلي قبل أن تشغّل `flahax mix`. إن كنت تستعمل مياه التناضح العكسي (RO water) أو مياهًا
محلّاة وحدها، فلا تحتاج إلى تقرير مختبر.

| ما تحتاجه | من أين تحصل عليه |
|---|---|
| تحليل للمياه (water analysis) فيه **pH المقيس** و**البيكربونات** (bicarbonate) أو القلوية (alkalinity) | مختبر تحليل المياه الذي تتعامل معه. لمياه التناضح العكسي أو المياه المحلّاة وحدها لا تحتاج إلى شيء: اختر `RO water (no ions)` في `flahax mix` (والخيار `--water ro` في `flahax batch`). |
| تركيبة غذائية (crop formula) | إحدى التركيبات الجاهزة (packaged formulas)، أو أهدافك أنت بوحدة mg/L. افتراضيًا تُحسب النتيجة محققةً للهدف إذا كانت ضمن 10 % من هدف موجب، زيادةً أو نقصًا. أسئلة الخطوات الخمس في `flahax mix` لا تستطيع تغيير هذا النطاق، أما `flahax batch --range-percent` فيستطيع (انظر [نطاق FlahaX وحدوده](scope-and-limits.md)). |
| تركيز الحمض (strength) وكثافته (density)، إن كانت التغذية تحتاج إلى حمض | شهادة التحليل (certificate of analysis) من مورّد الحمض |
| أي تراكيز قصوى يجب أن تلتزم بها (مثل Na و Cl) | إرشادات محصولك أو مستشارك. أعلنها صراحةً: في الخطوة 2 من `flahax mix`، بوحدة mg/L في المحلول النهائي، مكتوبةً هكذا `Na=69 Cl=106` (والخيار `--limit Na=69` في `flahax batch`). وبمعزل عن ذلك، تفترض أسئلة الخطوات الخمس في `flahax mix` والأمر `flahax batch` كميتين صغيرتين دون حد أقصى معلن: الأمونيوم حتى 10 % من هدف النيتروجين (وبحد أعلى 1.5 mmol/L)، والصوديوم حتى 5 mg/L. تعرض الورقة كلًّا منهما بالعلامة `Assumed` (مفترَض)، ولا تغيّر أيٌّ منهما الوصفة. أما دفعة Sonneveld (`flahax mix --sonneveld-batch`) فلا تفترض أيًّا منهما. ويمكنك إلغاؤهما في `flahax batch` بالخيارين `--ammonium-allowance 0` و `--trace-sodium 0`؛ انظر [نطاق FlahaX وحدوده](scope-and-limits.md). |
| FlahaX مثبّتًا | `python -m pip install flahax`، أو `python -m pip install --upgrade flahax` إن كان لديك إصدار أقدم (انظر [التثبيت](install.md)) |

يُدخَل تقرير المختبر كما طُبع، بوحداته هو؛ انظر [حساب دفعة](run-a-batch.md). ولصيغة الملف الذي
يستعمله `flahax batch`، انظر [دفعة من ملفات (A batch from files)](../agronomist/batch-command.md)
(بالإنجليزية).

</div>
