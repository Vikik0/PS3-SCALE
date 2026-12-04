# Phase 137 — تنفيذ أول التقاط فعلي على PS3

**الحالة:** جاهز للتنفيذ، بانتظار أول سجل من الجهاز الحقيقي.  
**الهدف:** الانتقال من إثباتات CI والتحليل الساكن إلى قياس سلوك نسخة Ghosts TU 1.16 على PS3 CEX.

## ملف البيئة الذي أكده المشغّل

- الجهاز: PS3 CEX CFW 4.93.
- webMAN MOD وPS3MAPI: متوفران.
- اللعبة: Call of Duty: Ghosts BLUS31270.
- التحديث: TU 1.16.
- وحدات التحكم: يدتا DualShock 3.
- نمط الاختبار: Offline، على جهاز واحد.

هذه معلومات أكدها المشغّل في المحادثة؛ لم يتم فحص الجهاز عن بُعد. لا تعتبرها بديلاً عن سجلات الالتقاط.

## حدود السلامة

1. ابدأ باختبار Campaign Pad Probe v4 وحده.
2. لا تشغّل Pad Probe v4 وDualShock Input Probe v1 في الوقت نفسه.
3. لا تحمّل `ghosts_coop.fake.sprx` في هذه المرحلة؛ هو bootstrap تشخيصي غير مربوط بإطار اللعبة وليس موداً قابلاً للعب.
4. لا تنسخ ملفات `Experimental_GSC_Not_Installed` إلى اللعبة.
5. لا تعدّل EBOOT أو FastFiles أو ذاكرة اللعبة. الاختبارات الحالية للقراءة فقط.
6. إذا تجمدت اللعبة أو أُغلقت، أوقف الاختبار ولا تكرر التحميل قبل مراجعة السجل.

## تنزيل الحزمة

استخدم أحدث Artifact ناجح باسم `ghosts-tu116-development-capture-kit` من workflow الخاص بهذا الفرع. خط الأساس الذي فُحص يدوياً هو [run 1842](https://github.com/Vikik0/PS3-SCALE/actions/runs/47433761546)، artifact رقم `15895460528`؛ تحقق منه 154 ملفاً من 154 واستهدف BLUS31270 / 01.16 / PS3 CEX. عند وجود تشغيل أحدث ناجح، استخدم Artifact الأحدث بدلاً من النسخة القديمة.

بعد فك ضغط Artifact الخارجي، فك ملف `Ghosts_TU116_Development_Capture_Kit.zip` الداخلي. استخدم فقط:

- `PS3/ghosts_campaign_pad_probe.fake.sprx`
- `PS3/mode_files/ghosts_probe_mode_CAMPAIGN.txt`

## الاختبار الأول — Campaign Pad Probe v4

1. أبقِ وحدتي DualShock 3 موصولتين قبل تشغيل اللعبة.
2. انقل `ghosts_campaign_pad_probe.fake.sprx` إلى:
   `/dev_hdd0/tmp/ghosts_campaign_pad_probe.fake.sprx`
3. انسخ ملف الوضع Campaign إلى:
   `/dev_hdd0/tmp/ghosts_probe_mode.txt`
   يجب أن يكون محتواه كلمة `CAMPAIGN` فقط.
4. شغّل Ghosts وادخل Campaign Offline فعلياً، وليس القائمة أو Multiplayer.
5. من متصفح الكمبيوتر افتح:
   `http://PS3_IP/ps3mapi.ps3?PROCESS+GETCURRENTPID`
   استبدل `PS3_IP` بعنوان PS3 المحلي، وسجّل PID الذي يظهر.
6. حمّل أداة التشخيص داخل عملية اللعبة:
   `http://PS3_IP/ps3mapi.ps3?MODULE+LOAD+PID_HERE+/dev_hdd0/tmp/ghosts_campaign_pad_probe.fake.sprx`
   استبدل `PS3_IP` و`PID_HERE` بالقيم الفعلية.
7. لا تعتمد على HTTP 200 وحده. افتح:
   `http://PS3_IP/ps3mapi.ps3?MODULE+GETALLPRXID+PID_HERE`
   وتأكد من ظهور الوحدة، ثم تحقق من اسمها باستخدام `MODULE+GETNAME` أو `MODULE+GETFILENAME` مع PID ومعرّف PRX.
8. انتظر 30 ثانية كاملة حتى تنتهي العينات الثلاثون.
9. انسخ السجل إلى الكمبيوتر من:
   `/dev_hdd0/tmp/ghosts_campaign_pad_probe.log`
   وإذا ظهر ملف خطأ، انسخ أيضاً:
   `/dev_hdd0/tmp/ghosts_pad_probe_error.log`
10. أزل الوحدة باستخدام `MODULE+UNLOAD+PID_HERE+PRX_ID`، ثم أعد طلب `MODULE+GETALLPRXID` للتأكد من اختفائها.
11. على الكمبيوتر، بعد نسخ السجل، شغّل محلل السجل الواحد المرفق بالحزمة:

    `python Tools/analyze_pad_probe_log.py ghosts_campaign_pad_probe.log --mode CAMPAIGN --json --output campaign_pad_probe_validation.json`

12. لا تنتقل إلى Input Probe إلا إذا كانت النتيجة `BOTH_CONTROLLERS_SIMULTANEOUSLY_VISIBLE` ورمز الخروج 0. أي نتيجة أخرى تعني التوقف ومراجعة السجل أولاً.

## ما الذي نبحث عنه؟

- ترويسة `Ghosts Pad Probe v4` و`READ_ONLY=1`.
- `MODE=CAMPAIGN`.
- العينات الدورية الست المطلوبة: 0 و5 و10 و15 و20 و25، دون تكرار أو عينات خارج النطاق.
- عدم وجود أي `result=ERROR` حتى لو حدث بين العينات الدورية.
- ظهور `port_mask=0x03` في عينة واحدة على الأقل؛ هذا يعني أن port 0 وport 1 ظهرا متصلين في اللحظة نفسها.

**تفسير النتيجة:** نجاح هذا الاختبار يثبت رؤية طبقة Pad للمنفذين فقط. لا يثبت وجود Local Client 1 أو Player Entity ثانية أو كاميرا/HUD مستقلة.

## ما ترسله لي الآن

أرسل سجل `ghosts_campaign_pad_probe.log` وملف `campaign_pad_probe_validation.json` الناتج أولاً. بعد اجتياز البوابة، أرسل أيضاً سجل `ghosts_campaign_pad_input_probe.log` وملف `campaign_pad_input_validation.json`. لا ترسل ملفات SEG0/SEG1 أو ELF أو SELF أو أي بيانات ترخيص/هوية للجهاز في هذه الخطوة.

بعد مراجعة السجل:
- إذا اجتاز Pad Probe الفحص، ننتقل إلى DualShock Input Probe v1 في Campaign Offline.
- شغّل Input Probe وحده، ولا تشغّل Pad Probe معه. اتبع دليل `Docs/PAD_INPUT_PROBE_README_AR.md` الموجود في الحزمة.
- انسخ `ghosts_campaign_pad_input_probe.log` إلى الكمبيوتر وشغّل:

  `python Tools/analyze_pad_input_probe_log.py ghosts_campaign_pad_input_probe.log --mode CAMPAIGN --json --output campaign_pad_input_validation.json`

- لا تنتقل إلى Multiplayer إلا إذا كانت النتيجة `INDEPENDENT_PORT_INPUT_OBSERVED` ورمز الخروج 0.
- إذا فشل أي محلل، توقف وأرسل السجل وملف JSON الناتج للمراجعة.
- بعد نجاح بوابتي Campaign، كرر الاختبارين بشكل منفصل في Multiplayer Offline، ثم نلتقط مقاطع الذاكرة ونبني تقارير PPU.

## شروط إغلاق Phase 137

لا تُغلق المرحلة بمجرد نجاح CI أو ظهور اليدين في Pad Probe. يلزم لاحقاً:

- سجلات Campaign وMultiplayer سليمة من Pad Probe v4.
- سجلات Input Probe v1 تثبت أزراراً مستقلة لكل منفذ.
- ملفات SEG0/SEG1 المطابقة لـTU 1.16 مع تقارير تحقق ناجحة.
- PPU inventories وXREFs حقيقية من ELF المعاد بناؤه.

يبقى Native Campaign Player 2 = `NOT_PROVEN` إلى أن تظهر أدلة مستقلة على Local Client/Player State/command stream/camera/HUD داخل Campaign.
