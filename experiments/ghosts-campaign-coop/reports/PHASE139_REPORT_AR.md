# تقرير Phase 139 — بوابة تحليل مستقلة لإدخال اليدين

## الهدف
إكمال تسلسل الاختبار على مستوى Campaign بحيث يمكن اعتماد سجل DualShock Input Probe v1 لكل وضع على حدة، دون انتظار سجل Multiplayer للمقارنة.

## ما تم تطويره
- إضافة `tools/analyze_pad_input_probe_log.py` لتحليل سجل واحد مع وضع متوقع صريح: CAMPAIGN أو MULTIPLAYER.
- لا يمرر التحليل إلا إذا كانت جميع العينات الثلاثين سليمة، والمنفذان متصلين في الوقت نفسه، ولكل منفذ نشاط أزرار، وظهرت حالة أزرار مستقلة بين المنفذين في عينة متزامنة.
- يعتمد على المدقق الموجود الذي يتحقق من تطابق raw digital bits مع mapped button mask، وصحة pressed/released edges، وحدود المحاور، وتطابق المحاور المطبّعة مع القيم الخام، واتساق connected/read-error masks.
- يرفض اختلاف mode label أو نقص العينات أو أخطاء القراءة أو أي تناقض في سجل المنفذين.
- يخرج برمز 0 فقط عند `INDEPENDENT_PORT_INPUT_OBSERVED`، وبرمز 1 في أي حالة غير مثبتة.
- أضيفت الأداة إلى الحزمة، ودليل Phase 137، وخطة الالتقاط، ومدقق الحزمة، واختبارات CI.

## أدلة التحقق
- GitHub Actions run 1852: **7/7 jobs ناجحة**.
- اختبارات Python: **794 ناجحة**.
- بناء PS3 CEX bootstrap وPad Probe v4 وDualShock Input Probe v1 وPRX importer: نجاح.
- Artifact 15894544155: تم تنزيله وفك ضغطه وتشغيل مدققه؛ **160/160 ملفاً** اجتازت SHA-256 والحجم.
- اختبار اصطناعي محلي: سجل Input Probe صحيح أعاد `INDEPENDENT_PORT_INPUT_OBSERVED` ورمز خروج 0؛ نفس السجل مع وضع متوقع خاطئ أعاد `INCONCLUSIVE_MODE_LABEL_MISMATCH` ورمز خروج 1.
- مدقق الحزمة أكد تضمين محللي Pad وInput Probe ودليلَي التشغيل العربيين.

## ما لم يثبت بعد
لم يتم تنفيذ أي Probe على جهاز PS3 حقيقي ضمن هذه المرحلة. لم نستلم سجلات Campaign أو Multiplayer أو SEG0/SEG1 أو PPU inventories.
- Native Campaign Player 2 = `NOT_PROVEN`.
- التفاعلات المشتركة الجاهزة = `0/4`.
- لا يوجد PKG قابل للعب.
- اختبارات CI والسجلات الاصطناعية لا تثبت استقرار `cellPadGetData` داخل اللعبة؛ ذلك يحتاج اختباراً Offline على الجهاز.

## الخطوة التالية
تنفيذ Campaign Pad Probe v4 أولاً وتحليل سجله. بعد نجاحه فقط، تشغيل Campaign Input Probe v1 وتحليل سجله. ثم تكرار المرحلتين في Multiplayer Offline. لا تشغّل وحدتي Probe معاً.
