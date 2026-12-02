# دليل سريع — التقاط أدلة PS3 الفعلية لـ Ghosts TU 1.16

> هذه الخطوة مطلوبة قبل ترحيل أي تفاعل Campaign إلى Player 2. اختبارات GitHub وGSC لا تستطيع محاكاة Local Client حقيقي أو كاميرا وHUD مستقلين.

## المتطلبات

- PS3 يعمل عليه Ghosts **BLUS31270 / TU 1.16**.
- webMAN MOD مع تفعيل PS3MAPI.
- وحدتا تحكم موصولتان قبل تشغيل اللعبة.
- كمبيوتر على نفس الشبكة.
- حزمة التطوير والالتقاط: نزّل أحدث artifact باسم ghosts-tu116-development-capture-kit من آخر GitHub Actions run ناجح على فرع المشروع. الحزمة تحتوي أدوات الالتقاط والتحقق والتقارير الحالية.

نفّذ الاختبارات في Offline فقط. لا تشغّل Pad Probe وDualShock Input Probe في الوقت نفسه.

## 1. اختبار وجود المنفذين في الوقت نفسه

نفّذ هذا الاختبار مرة داخل Campaign Offline ومرة داخل Multiplayer Offline.

1. انسخ `ghosts_campaign_pad_probe.fake.sprx` إلى `/dev_hdd0/tmp/`.
2. انسخ ملف الوضع المطابق إلى `/dev_hdd0/tmp/ghosts_probe_mode.txt`:
   - Campaign: `ghosts_probe_mode_CAMPAIGN.txt`
   - Multiplayer: `ghosts_probe_mode_MULTIPLAYER.txt`
3. ادخل الوضع المطلوب فعلياً، ثم خذ PID الحالي من:
   `http://PS3_IP/ps3mapi.ps3?PROCESS+GETCURRENTPID`
4. حمّل PRX داخل PID اللعبة:
   `http://PS3_IP/ps3mapi.ps3?MODULE+LOAD+PID_HERE+/dev_hdd0/tmp/ghosts_campaign_pad_probe.fake.sprx`
5. تحقق من وجود الوحدة باستخدام `MODULE+GETALLPRXID` ثم `GETNAME` أو `GETFILENAME`.
6. انتظر 30 ثانية، ثم انسخ السجل:
   - Campaign: `/dev_hdd0/tmp/ghosts_campaign_pad_probe.log`
   - Multiplayer: `/dev_hdd0/tmp/ghosts_multiplayer_pad_probe.log`
7. أزل الوحدة باستخدام `MODULE+UNLOAD+PID_HERE+PRX_ID` وتأكد من اختفائها من قائمة الوحدات.

الشرط المهم: يجب ظهور `port mask = 0x03` في عينة واحدة على الأقل. هذا يثبت أن طبقة Pad رأت المنفذين معاً فقط؛ ولا يثبت وجود لاعب ثانٍ داخل المحرك.

## 2. اختبار قراءة أزرار كل يد بشكل مستقل

كرر الاختبار لكل وضع، بعد التأكد من إزالة Pad Probe.

1. انسخ `ghosts_pad_input_probe.fake.sprx` إلى `/dev_hdd0/tmp/`.
2. اختر ملف الوضع نفسه في `ghosts_probe_mode.txt`.
3. حمّل الوحدة داخل PID اللعبة وتأكد من ظهورها في قائمة PRX.
4. خلال 30 ثانية، اضغط Cross على اليد الأولى وCircle على اليد الثانية في الوقت نفسه لعدة ثوانٍ، ثم بدّل الأزرار والعصي.
5. انسخ السجل:
   - Campaign: `/dev_hdd0/tmp/ghosts_campaign_pad_input_probe.log`
   - Multiplayer: `/dev_hdd0/tmp/ghosts_multiplayer_pad_input_probe.log`
6. أزل الوحدة وتأكد من اختفائها.

هذا الاختبار يثبت قراءة بيانات المنفذين فقط، ولا يثبت وجود Client أو Player Entity ثانٍ.

## 3. التقاط ذاكرة Campaign وMultiplayer

استخدم ملفات SELF المطابقة لتحديث TU 1.16، وليس ملفات القرص 1.00.

### Campaign

1. ادخل Campaign Offline فعلياً.
2. سجّل PID واسم العملية كما يرجعان من PS3MAPI.
3. انسخ `dump_campaign_tu116.bat` إلى `/dev_hdd0/tmp/`.
4. شغّله من webMAN:
   `http://PS3_IP/play.ps3/dev_hdd0/tmp/dump_campaign_tu116.bat`
5. انسخ الملفين الناتجين إلى مجلد `campaign_dumps` على الكمبيوتر:
   - `GHOSTS_TU116_CAMPAIGN_SEG0.bin`
   - `GHOSTS_TU116_CAMPAIGN_SEG1.bin`

### Multiplayer

كرر الخطوات نفسها داخل Multiplayer Offline باستخدام `dump_multiplayer_tu116.bat`، ثم انسخ:
- `GHOSTS_TU116_MULTIPLAYER_SEG0.bin`
- `GHOSTS_TU116_MULTIPLAYER_SEG1.bin`

لا تخلط ملفات الوضعين؛ Title ID واحد مستخدم لكليهما.

## 4. التحقق على الكمبيوتر

من مجلد المشروع، شغّل التحقق على كل وضع. عدّل المسارات بما يناسب جهازك:

```powershell
python tools/ps3mapi/verify_tu116_dump.py --mode campaign --self "C:\Ghosts\TU116\default.self" --dumps "C:\Ghosts\captures\campaign_dumps" --elf "C:\Ghosts\analysis\campaign_tu116.elf" --report "C:\Ghosts\analysis\campaign_report.json"

python tools/ps3mapi/verify_tu116_dump.py --mode multiplayer --self "C:\Ghosts\TU116\default_mp.self" --dumps "C:\Ghosts\captures\multiplayer_dumps" --elf "C:\Ghosts\analysis\multiplayer_tu116.elf" --report "C:\Ghosts\analysis\multiplayer_report.json"
```

بعدها قارن سجلات Pad:

```powershell
python tools/compare_pad_probe_logs.py "C:\Ghosts\logs\campaign_pad.log" "C:\Ghosts\logs\multiplayer_pad.log" --json --output "C:\Ghosts\analysis\pad_comparison.json"

python tools/compare_pad_input_probe_logs.py "C:\Ghosts\logs\campaign_input.log" "C:\Ghosts\logs\multiplayer_input.log" --json --output "C:\Ghosts\analysis\input_comparison.json"
```

ثم شغّل التحليل الموحد:

```powershell
python tools/ps3mapi/analyze_tu116_runtime_capture.py --campaign-self "C:\Ghosts\TU116\default.self" --campaign-dumps "C:\Ghosts\captures\campaign_dumps" --multiplayer-self "C:\Ghosts\TU116\default_mp.self" --multiplayer-dumps "C:\Ghosts\captures\multiplayer_dumps" --campaign-log "C:\Ghosts\logs\campaign_pad.log" --multiplayer-log "C:\Ghosts\logs\multiplayer_pad.log" --campaign-input-log "C:\Ghosts\logs\campaign_input.log" --multiplayer-input-log "C:\Ghosts\logs\multiplayer_input.log" --output-dir "C:\Ghosts\analysis\tu116_runtime"
```

سيُنشئ التقرير `capture_summary.json` ونتائج التحليل المشتقة. لا تعتبر أي عنوان ذاكرة دليلاً على لاعب ثانٍ قبل ربطه بملاحظتين مستقلتين على الأقل، مثل إدخال اليد الثانية وتغير Player State الخاص بها.

## 5. ما الذي ترسله للتحليل؟

أرسل ملفات النتائج التالية فقط كبداية:

- `campaign_report.json` و`multiplayer_report.json`.
- `pad_comparison.json` و`input_comparison.json`.
- `capture_summary.json`.
- نسختي metadata بعد تعبئة PID واسم العملية والوضع والتاريخ.

احتفظ بملفات SEG0/SEG1 وELF الخام محلياً. لا ترسل PSN credentials أو IDPS أو PSID أو ملفات ترخيص.

## معيار الانتقال إلى دمج المهمات

لن نغيّر أي FastFile أصلي حتى يثبت الالتقاط، على نفس TU 1.16:

1. وجود Player Entity ثانٍ مسجل كـ native split-screen player داخل Campaign، وليس Multiplayer فقط.
2. استقلال client/player state بين المنفذين.
3. وجود مسار إدخال مستقل للمنفذ الثاني.
4. وجود camera/refdef وviewport وHUD مستقلين.
5. استمرار الزوج بعد الموت والـcheckpoint وإعادة تحميل المهمة.

إذا لم يظهر Native Campaign Local Client ثانٍ، فالتعديلات على GSC وحدها لن تصنعه، وسنعود لتحليل engine initialization قبل أي حقن.


## 6. ربط أدلة Campaign وMultiplayer بجلسة واحدة — Phase 128

قبل أول التقاط، أنشئ UUID v4 على الكمبيوتر:

~~~powershell
python -c "import uuid; print(uuid.uuid4())"
~~~

ضع القيمة نفسها في حقل capture_session_id داخل ملفي metadata: واحد لـ Campaign وآخر لـ Multiplayer. سجّل وقت الالتقاط الحقيقي لكل وضع. لا تستخدم UUID مختلفاً بين الملفين.

إذا التقطت Player Pair لاحقاً، ضع UUID نفسه في ملف campaign_player_pair_capture.json أيضاً. هذا المعرف يربط الملفات منطقياً فقط؛ لا يثبت هوية الجهاز ولا يصادق على مصدر القياسات.

بعد اكتمال ملفات probes وملفي dump وملفي metadata، شغّل الأمر التالي من مجلد المشروع كسطر واحد:

~~~powershell
python tools/ps3mapi/build_runtime_evidence_bundle.py --campaign-self "C:\Ghosts\TU116\default.self" --campaign-dumps "C:\Ghosts\captures\campaign_dumps" --multiplayer-self "C:\Ghosts\TU116\default_mp.self" --multiplayer-dumps "C:\Ghosts\captures\multiplayer_dumps" --campaign-metadata "C:\Ghosts\captures\campaign_capture_metadata.txt" --multiplayer-metadata "C:\Ghosts\captures\multiplayer_capture_metadata.txt" --campaign-pad-log "C:\Ghosts\logs\ghosts_campaign_pad_probe.log" --multiplayer-pad-log "C:\Ghosts\logs\ghosts_multiplayer_pad_probe.log" --campaign-input-log "C:\Ghosts\logs\ghosts_campaign_pad_input_probe.log" --multiplayer-input-log "C:\Ghosts\logs\ghosts_multiplayer_pad_input_probe.log" --output "C:\Ghosts\analysis\phase128_runtime_evidence_bundle.json"
~~~

تأكد أن التقرير يسجل PASS_SESSION_BUNDLE_INTEGRITY. هذا نجاح في مطابقة الملفات وفهرستها فقط، وليس إثباتاً لوجود لاعب ثانٍ.


## 7. إعادة التحقق من سلامة حزمة الأدلة — Phase 129

بعد نقل حزمة الأدلة أو قبل إرسالها للمراجعة، أعد فحص الملفات مقابل manifest المحفوظ باستخدام نفس مسارات Phase 128، مع إضافة مسار ملف الحزمة:

~~~powershell
python tools/ps3mapi/verify_runtime_evidence_bundle.py --bundle "C:\Ghosts\analysis\phase128_runtime_evidence_bundle.json" --campaign-self "C:\Ghosts\TU116\default.self" --campaign-dumps "C:\Ghosts\captures\campaign_dumps" --multiplayer-self "C:\Ghosts\TU116\default_mp.self" --multiplayer-dumps "C:\Ghosts\captures\multiplayer_dumps" --campaign-metadata "C:\Ghosts\captures\campaign_capture_metadata.txt" --multiplayer-metadata "C:\Ghosts\captures\multiplayer_capture_metadata.txt" --campaign-pad-log "C:\Ghosts\logs\ghosts_campaign_pad_probe.log" --multiplayer-pad-log "C:\Ghosts\logs\ghosts_multiplayer_pad_probe.log" --campaign-input-log "C:\Ghosts\logs\ghosts_campaign_pad_input_probe.log" --multiplayer-input-log "C:\Ghosts\logs\ghosts_multiplayer_pad_input_probe.log"
~~~

إذا كانت الحزمة الأصلية تحتوي على Campaign Player Pair، أضف مسار الملف نفسه باستخدام --campaign-player-capture. يجب أن تظهر النتيجة PASS_BUNDLE_REVERIFICATION.

هذه النتيجة تؤكد تطابق الملفات مع البصمات المسجلة فقط، ولا تثبت مصدرها أو وجود لاعب ثانٍ داخل Campaign.


## 8. مصفوفة ملكية حالة اللاعب والمهمة — Phase 131

بعد مراجعة تقارير Phase 89 و90 و125 و130، يمكن إعادة بناء مصفوفة ملكية الحالات بالتحقق التالي:

~~~powershell
python tools/verify_phase131_player_state_ownership.py --overwrite
~~~

يُنشئ التقرير:
- reports/PHASE131_PLAYER_STATE_OWNERSHIP_PLAN.json
- reports/PHASE131_VALIDATION.json

المصفوفة تفصل بين بيانات كل لاعب وبين بيانات المهمة المشتركة، وتراجع عدد مراجع level.player لكل handler، وتثبت موارد Event Lock ومسارات الاستدعاء.

نقطتان لا تتجاوزهما:
- لا تعدّل generic waittill_trigger helpers المشتركة؛ استخدم helper منفصلاً واعرف activator الحقيقي أولاً.
- في Carrier لا تخلط self الخاص بحبل الإنزال أو var_0 الخاص بالـmap struct مع player entity.

نجاح التحقق هنا يعني أن الخطة متسقة مع التقارير المثبتة فقط. لا يعني أن Campaign Player 2 يعمل أو أن أي تفاعل أصبح جاهزاً للعب.


## 9. مراجعة دورة حياة Event Lock — Phase 132

للتأكد من أن الموارد المشتركة موزعة بشكل صحيح وأن قواعد acquire/release/abort متوافقة مع API:

~~~powershell
python tools/verify_phase132_event_lock_lifecycle.py --overwrite
~~~

يقرأ التحقق تقارير Phase 85 و88 و125 و131، ثم ينشئ:
- reports/PHASE132_EVENT_LOCK_LIFECYCLE_PLAN.json
- reports/PHASE132_VALIDATION.json

يجب أن يتم الحجز بترتيب resource IDs تصاعدياً، دون انتظار أو yield أثناء القفل، مع تحرير جميع الموارد قبل إكمال الحدث. أحداث Cornered رقم 2 و3 تتشارك الموارد 0 و1.

نجاح هذا الفحص لا يعني أن الأقفال رُبطت بالـmission handlers؛ الربط الأصلي ما زال غير منفذ، ولا يوجد إثبات بعد للاعب Campaign ثانٍ.


## 10. تدقيق GSC Event Lock Helpers — Phase 133

بعد اكتمال فحوصات الموارد والملكية، راجع تنفيذ الـhelpers نفسه:

~~~powershell
python tools/verify_phase133_event_lock_helper_contract.py --overwrite
~~~

يقرأ الملف:
- client/ps3/gsc/ghc_campaign_local_session.gsc
- تقارير Phase 85 و88 و132

ويُنشئ:
- reports/PHASE133_EVENT_LOCK_HELPER_CONTRACT_PLAN.json
- reports/PHASE133_VALIDATION.json

الفحص يتأكد من أن الحجز والتحرير atomic، وأن trigger wait لا يحجز القفل قبل وصول activator، وأن إعادة التحقق من native player pair تحصل بعد الانتظار، وأن Abort لا يحوّل الحدث إلى completed.

النجاح يعني أن helper source يطابق العقد الساكن فقط. لا يعني أن الـhelpers مرتبطة بالـmission handlers أو أن Campaign Player 2 يعمل فعلياً.


## 11. مطابقة Resource Allowlist وجداول Lock State — Phase 134

للتأكد من أن جدول الموارد داخل GSC مطابق لخريطة Phase 125 وخطة Phase 132:

~~~powershell
python tools/verify_phase134_resource_table_implementation.py --overwrite
~~~

يقرأ الملف GSC source وتقارير Phase 85 و125 و132، وينشئ:
- reports/PHASE134_RESOURCE_TABLE_IMPLEMENTATION_PLAN.json
- reports/PHASE134_VALIDATION.json

التحقق يراجع موارد كل Event ID، وعدد خانات جداول owner/active/complete/resource، وتهيئتها، وتنظيف الموارد عند Abort، والتعامل مع الحالة الفاسدة بشكل fail-closed.

النجاح لا يعني أن Event Lock مربوط بالـhandlers الأصلية أو أن لاعب Campaign ثانياً يعمل فعلياً.


## 12. مطابقة جدول الموارد وجداول الحالة داخل GSC — Phase 134

شغّل:

~~~powershell
python tools/verify_phase134_resource_table_implementation.py --overwrite
~~~

هذا الفحص يقارن allowlist داخل ghc_campaign_local_session.gsc مع Phase 125 وPhase 132، ويتأكد من حدود Event IDs وResource IDs، وأحجام جداول lock، والتهيئة والتنظيف عند Abort.

الملفات الناتجة:
- reports/PHASE134_RESOURCE_TABLE_IMPLEMENTATION_PLAN.json
- reports/PHASE134_VALIDATION.json

النجاح هنا لا يثبت سلوك الأقفال على جهاز حقيقي ولا يفعّل أي handler أصلي.


## 13. تدقيق Native Campaign Pair Binding — Phase 135

شغّل:

~~~powershell
python tools/verify_phase135_native_pair_binding_contract.py --overwrite
~~~

يقرأ ملف ghc_campaign_local_session.gsc وتقارير Phase 85 و88 و134، وينشئ:
- reports/PHASE135_NATIVE_PAIR_BINDING_PLAN.json
- reports/PHASE135_VALIDATION.json

يفحص وجود لاعبين native فقط، Primary/Secondary identity، ربط aliases، إعادة التحقق من اللاعبين، وإبطال الجلسة وتنظيف الحالة.

هذا فحص ساكن ولا يثبت وجود Local Client 1 داخل Campaign على جهاز PS3. لا تعتبر Player 2 مثبتاً حتى تكتمل تجربة الجهاز الحقيقية.


## 14. الحفاظ على تقدم المهمة عند Rebind — Phase 136

شغّل:

~~~powershell
python tools/verify_phase136_rebind_progress_persistence.py --overwrite
~~~

يقرأ الملف GSC source وتقارير Phase 85 و135، وينشئ:
- reports/PHASE136_REBIND_PROGRESS_PERSISTENCE_PLAN.json
- reports/PHASE136_VALIDATION.json

يتأكد أن إعادة ربط اللاعب تنظف الأقفال والحالات المؤقتة، لكنها لا تصفر completion flags الخاصة بالمهمة أو التدريب. Reset الصريح فقط يمسح إكمال الحدث.

هذا لا يغني عن اختبار disconnect/reconnect حقيقي أثناء اللعب على PS3.
