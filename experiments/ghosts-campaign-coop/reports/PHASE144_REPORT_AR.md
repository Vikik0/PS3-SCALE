# تقرير Phase 144 — تقوية محولات trigger وplayer command

## ما اكتشفه التدقيق
المشروع كان يحتوي بالفعل على محول entity-trigger ومحول player-command داخل جسر Campaign. التدقيق كشف أن محول trigger لم يكن يعيد فحص وجود trigger entity بعد الانتظار، وأن محول player-command كان يعتمد على المستدعي لتسجيل `notifyonplayercommand` بالطريقة الصحيحة قبل استدعائه. كما أن release wrapper كان يعتمد بالكامل على التحقق داخل Event Lock.

## الإصلاحات
- إعادة فحص وجود trigger entity والـactivator بعد `waittill`.
- تسجيل `notifyonplayercommand` داخل المحول نفسه وعلى player صريح، ثم انتظار notify على الكيان نفسه.
- إعادة التحقق من native pair وplayer slot بعد انتهاء الانتظار وقبل حجز Event Lock.
- التحقق من event ID ومن أن completion flag تساوي 0 أو 1 قبل release.
- إضافة مدقق واختبارات mutation على كود GSC الفعلي وجرد Phase 118.

## حدود الدمج
لا تزال 15 نقطة trigger الأصلية غير معدلة، والتفاعلات الحرجة الأربعة ما زالت `0/4`. محول player-command يعمل على لاعب صريح واحد؛ يجب على mission coordinator إدارة عمر watchers وإيقاف watcher الخاسر عند مراقبة أكثر من لاعب. لم يتم تعديل retail mission handlers أو FastFiles.

## حدود الإثبات
ترجمة GSC واختبارات المصدر لا تثبت أن جهاز PS3 يرسل إشعارات trigger/command كما نتوقع. Player 2 ما زال `NOT_PROVEN`، ولم نستلم أدلة فعلية من Campaign على الجهاز.
