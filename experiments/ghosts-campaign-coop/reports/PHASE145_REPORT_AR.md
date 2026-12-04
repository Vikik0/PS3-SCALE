# تقرير Phase 145 — إدارة عمر command watchers وإلغاء الخاسر

## المشكلة
بعد Phase 144 أصبح كل watcher يسجل أوامر اللاعب المحدد بنفسه، لكن عند مراقبة اليدين بالتوازي لم يكن هناك مسار واضح لإيقاف watcher الذي لم يفز بقفل التفاعل. تركه ينتظر قد يسبب خيوط انتظار قديمة عند تكرار المهمة.

## التطوير
- إضافة `endon` خاص لإلغاء انتظار اللاعب قبل تسجيل command notification.
- بعد نجاح watcher في حجز Event Lock، يرسل إشعاراً إلى level يتضمن اللاعب الفائز وEvent ID.
- إضافة `ghc_campaign_cancel_owned_player_command_watch(player)` لإلغاء watcher على كيان لاعب محدد.
- Event Lock المشترك يضمن أن مرشحاً واحداً فقط يستطيع امتلاك التفاعل.
- توثيق ترتيب coordinator: تجهيز listener أولاً، تشغيل watcher لكل لاعب، استقبال الفائز، ثم إلغاء المرشحين.

## الحدود
الـcoordinator نفسه لم يربط بعد بأي retail mission handler، ولا تزال 15 نقطة trigger الأصلية غير معدلة، والتفاعلات الحرجة `0/4`. لم يجر اختبار command notifications على PS3 فعلي. Player 2 ما زال `NOT_PROVEN`.
