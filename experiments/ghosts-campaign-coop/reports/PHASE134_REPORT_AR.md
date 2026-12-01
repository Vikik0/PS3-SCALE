# تقرير المرحلة 134 — مطابقة جدول الموارد داخل GSC

## ما تم فحصه

تمت مقارنة جدول الموارد الموجود داخل ghc_campaign_local_session.gsc مع Phase 125 وPhase 132، مع مراجعة:

- الموارد المسموحة لكل Event ID.
- الموارد المشتركة بين Cornered Event 2 و3.
- حدود Event IDs والـResource IDs.
- أحجام جداول owner وactive وcomplete والموارد.
- تهيئة جميع الخانات قبل تفعيل الـAPI.
- تنظيف resource owner وresource event عند Abort.
- فشل الاستعلام بشكل مغلق عند فساد بيانات الموارد.

## النتيجة

جدول الموارد في GSC يطابق التوزيع المثبت: Event 0 يستخدم 4، Event 1 يستخدم 5، Event 2 يستخدم 0 و1 و2، وEvent 3 يستخدم 0 و1 و3.

هذا تحقق ساكن من المصدر. لم يتم ربط الأقفال بالـmission handlers، ولم يتم إثبات Campaign Player 2 على جهاز حقيقي.
