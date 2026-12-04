# تقرير Phase 146 — إلغاء الانتظار عند فقدان الجلسة أو اللاعب

## المشكلة
كان يمكن أن يبقى trigger/command watcher معلقاً في `waittill` إذا فقدت جلسة Campaign صلاحيتها، أو إذا مات اللاعب/انقطع قبل تنفيذ الأمر.

## الإصلاح
- إرسال `ghc_campaign_session_invalidated` قبل مسح aliases والأقفال وحالة الجلسة.
- جعل entity-trigger wait ينتهي عند إبطال الجلسة.
- جعل player-command wait ينتهي عند إبطال الجلسة أو disconnect أو death أو إلغاء watcher صراحةً.
- الإبقاء على فحص native pair وplayer slot بعد الاستيقاظ.

## الحد المتبقي
هذه الآلية تلغي waiters المعلقة فقط. إذا كان اللاعب قد فاز بالقفل ثم مات، يجب على mission coordinator استدعاء abort/release. لا يوجد coordinator موصول بالـretail mission handlers حتى الآن، والتفاعلات الحرجة ما زالت `0/4`. لم يجر اختبار هذه الإشعارات على PS3 فعلي.
