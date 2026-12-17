---
ar-source: start/choose-workflow
ar-status: reviewed
ar-source-sha256: 1920feafd6aa98a5ea3a7d19755f3ab11df730520239c6293554351abcd392c5
---

<div dir="rtl" lang="ar">

# اختيار طريقة العمل


ابدأ من المدخلات التي لديك ومن المهمة التي تريد إنجازها. المزارع (grower) في العادة يراجع ويحضّر،
والمهندس الزراعي (agronomist) يختار أهداف المحصول وسجلات المياه والمنتجات، والمطوّر (developer)
يدمج الحساب في برامجه أو يعيد إنتاجه. ويمكن لأي منهم أن يسلك أكثر من طريق.

```{mermaid}
---
caption: اختر نقطة البدء التي تناسب مدخلاتك
---
flowchart TB
    accTitle: اختيار نقطة البدء في FlahaX
    accDescr: المدخلات التي تُكتب تفاعليًا تقود إلى معالج الخلط المعتاد، وملف Sonneveld المعدّ يقود إلى المراجعة والموافقة، وملفات الأهداف والمياه المنفصلة تقود إلى أمر الدفعة، ومدخلات Python تقود إلى سير عمل الأسمدة. التعليمات مع روابطها في الجدول بعد المخطط.
    START[ماذا لديك؟] --> W[مياه وأهداف للمحصول ومنتجات<br/>تُدخلها تفاعليًا]
    START --> S[ملف Sonneveld معدّ<br/>للمراجعة والموافقة]
    START --> B[ملفات أهداف ومياه<br/>لأمر قابل للتكرار]
    START --> P[مدخلات Python<br/>للتكامل أو البحث]
    W --> MIX[المعالج المعتاد<br/>flahax mix]
    S --> REVIEW[مراجعة الملف<br/>flahax mix --sonneveld-batch]
    B --> BATCH[أمر الدفعة<br/>flahax batch]
    P --> PY[سير عمل Python<br/>plan_fertilizer_workflow]
```

الطرق الأربع في المخطط مرتبطة بصفحاتها في الجدول التالي. ويقدّم الجدول التعليمات نفسها حين لا
تظهر المخططات أو حين تُطبع الصفحة.

| نقطة البدء | التعليمات | ما تراجعه بعد ذلك |
|---|---|---|
| المعالج المعتاد (wizard): تُدخل الإجابات بنفسك | [أول دفعة بمياه التناضح العكسي](first-batch.md)، ثم [حساب دفعة](run-a-batch.md) بمدخلاتك أنت | كميات الخزانات، والعناصر الغذائية، والملاحظات؛ [قراءة ورقة الدفعة](batch-sheet.md) |
| ملف Sonneveld معدّ | [جولة المراجعة للمزارع (Grower review walkthrough)](../grower/sonneveld-walkthrough.md) (بالإنجليزية)؛ ويبدأ المهندس الزراعي من [الملحق I (Appendix I)](../agronomist/sonneveld-appendix-i.md) (بالإنجليزية) | الموافقة على العينة والتغذية، والوصفة البديلة المختارة، والكميات المقرَّبة، و[ملاحظات عدم اليقين](../agronomist/sonneveld-appendix-i.md#interpret-the-checks) (بالإنجليزية) |
| ملفات منفصلة للأهداف والمياه والمنتجات | [دفعة من ملفات (A batch from files)](../agronomist/batch-command.md) و [صيغ ملفات الإدخال (input formats)](../reference/file-formats.md) (الصفحتان بالإنجليزية) | الأهداف، وما تحتسبه المياه من عناصر، ومادة ضبط pH، والعناصر المتحققة، وتحفّظات التحضير |
| التكامل مع Python | [أول وصفة لك بلغة Python](../start/first-recipe.md)، ثم [سير العمل من المياه إلى الحقن (water-to-delivery workflow)](../developer/water-to-delivery.md) و [مرجع الواجهة البرمجية (API reference)](../reference/api.md) (كلها بالإنجليزية) | حالات المراحل المُعادة، والفوارق المتبقية، والكيمياء، وأدلة الحقن |

## اتبع المسار الذي يناسبك

- **المزارع:** [ما تحتاجه قبل البدء](inputs.md) ← اختر المعالج المعتاد أو مراجعة الملف المذكورين
  أعلاه ← راجع [ورقة الخزانات المعتادة](batch-sheet.md) أو
  [الكميات المقرَّبة في الملف (rounded profile quantities)](../grower/sonneveld-walkthrough.md#review-the-rounded-preparation)
  (بالإنجليزية) ← [فحوص الخلط والقياسات](mix-safely.md).
- **المهندس الزراعي:** [سجلات المياه والمنتجات](../agronomist/batch-command.md) ←
  [تصميم أهداف Sonneveld والتحقق منها](../agronomist/sonneveld-appendix-i.md) أو أهداف مقدَّمة ←
  [تفسير التقرير](../agronomist/reading-results.md) ← تسليم ملف تمت مراجعته إلى المزارع. (صفحات
  هذا المسار بالإنجليزية.)
- **المطوّر:** [نقاط الدخول في Python](../developer/python-api.md) ←
  [عقود الملفات والجلسات](../reference/file-formats.md#sonneveld-import-profile) ←
  [مراحل الحساب](../explanation/how-a-recipe-is-calculated.md) ←
  [التحقق (verification)](../developer/verification.md). (صفحات هذا المسار بالإنجليزية.)

## إعادة استعمال نتيجة موجودة أو تغييرها

لجلسة محفوظة لم يتغيّر فيها شيء، اتبع
[تعليمات إعادة الحساب من الجلسة](../grower/sonneveld-walkthrough.md#save-export-and-repeat)
(بالإنجليزية) الخاصة بطريقة عملها. إن تغيّرت عينة Sonneveld أو التصميم أو منتج أو حد من حدود
المعدات، [فحدّث الملف وأعد استيراده](../grower/sonneveld-walkthrough.md#when-an-input-changes)
(بالإنجليزية). ولطرق العمل المحفوظة الأخرى استعمل [إرشادات الترحيل](../start/migration.md)
(بالإنجليزية). احتفظ بالسجل الأصلي، وراجع النتيجة المحسوبة من جديد.

كل الطرق تُنتج أدلة حسابية. انظر [نطاق FlahaX وحدوده](scope-and-limits.md) لتعرف أين تنتهي هذه
الأدلة، وأين يبدأ الإثبات الفيزيائي والقياسات.

</div>
