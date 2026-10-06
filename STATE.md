# robocup SSL — текущее состояние

Обновлено: 2026-10-02 19:41 (Europe/Moscow), Codex. Рабочая папка `/home/abudfv/Documents/robocup SSL`; MTS не трогать.

## Разрешение и Git

Пользователь разрешил реализацию, симуляцию, приватный GitHub и push только в командный `yaroslav-yarik/ssl-robofinist`. Отдельный write deploy key подтверждён пользователем; приватная часть только в .runtime. Реальные роботы/организаторские origin не разрешены. Командный монорепозиторий `.team/ssl-robofinist`; оригинальные checkout/history сохранены. Код/CI/координация опубликованы commit0a2d198 в origin/main (GAME-03). Workflow Strategy checks на push/PR; локальные проверки пройдены, удалённый Actions отдельно не проверен (браузерная проверка политики была недоступна).

## Окружение и просмотр

PAcmaCS/grSim/Serviz восстановлены make up; GC make referee-up. SIM/divC 3×3, 4500×3000мм. Serviz http://localhost:8000, GC8081; GC DIV_B настроен под divC, автосудья A не является divC-судьёй. Отдельный регламент хакатона не подтверждён.

Бесконечная демонстрация robocup-ssl-demo.service работает: PID 41692 (восстановлена после GAME-04), BLUE adaptive / YELLOW baseline, DEBUG/RUN. Goal/out, stall15с/80мм, round-limit90с, source-reload3с. Добавлен отдельный physics-overlap reset: мяч<85мм от свежего робота непрерывно1с; это восстановление симулятора, не тактика/гол/судейство. Подтверждено искусственным пересечением64мм (.runtime/physics-overlap-check.json). Счётчик physics_resets и все причины в .runtime/live-match.json/log. make demo-status/demo-stop/demo; не запускать benchmark параллельно. Документ docs/LIVE_MATCH.md.

## GAME-02

StrategyTemplate codex/divc-match: de38bb6 →32db183 →4b2ef7d; checkout чистый. PAcmaCS codex/divc-referee963dc97 без изменений.39 unittest проходят.

Удар выбирает свободную точку относительно GK/движущихся соперников. GK adaptive держит линию320–600мм, выходит до850мм/900мм; полевые уступают. Подъезд200мм резкий (>800мм/с), торможение только на145мм перед контактом. Пас фиксирует отправителя/получателя/открывание, ждёт готовности, встречает остановившийся мяч, подтверждает приём и меняет атакующего. SIM удар до7ед. при торможении, бюджет учитывает входящую скорость мяча; real guard остаётся6. Dribbler0/верхний удар запрещён.

Живые сцены123858-tactics: гол мимо GK, выход GK≈689мм и вынос5,09м, pass attempts1/received1/aborted0 + гол; пики≤2,682м/с. Непересекающийся угол и5подходов прошли122333; внешний обход стойки прошёл123228. Но keeper-near-post нестабилен в повторениях: НЕ ЗАКРЫТ. Исходное пересечение64мм также не исправлено физически ядром: безопасная остановка + восстановление демо.

Длительные прогоны без watchdog не прошли критерий непрерывной игры:122619 (32db183) 0:0/5аутов/34,15м, позднее застывание и пик3,554м/с;123959 (ядро текущей итерации, запуск до коммита, dirty-метаданные сохранены) 0:0/1,04м/пик1,47 и длительное замирание с мячом внутри BLUE1. Это не доказательство соблюдения правил/силы стратегии. В демо розыгрыши продолжаются за счёт явно отмеченных сбросов. Оценка/история ошибок docs/GAME_02.md.

## ZCode и следующие задачи

BENCH-02 ZCode завершён:66эпизодов/32обменные пары+selfplay наa491c9c,3гола, счёт adaptive1:2baseline. Методика единиц/очередей/метаданных полезна; преимущество и симметрия не доказаны. Referee smoke RUN/HALT/STOP/цвет пройден. Исходный отчёт сохранён docs/reviews/ZCODE_BENCHMARK.md; рекомендации STOP630+, PREPARE_PENALTY/DIRECT/карточки остаются RULE-02/03.

BENCH-03 готов к независимой диагностике через ZCODE_INBOX.md: сначала5повторов каждой стойки с обменом сторон + источник пиков/пересечения;20пар60с только после smoke. Разрешена временная остановка именно демо и обязательное восстановление. Пути ZCode tools/scenarios/, docs/reviews/, ZCODE_OUTBOX.md и свои записи координации; ядро не менять. Файл не запускает агент автоматически, читать при активной сессии. Ответы OUTBOX. Задачи TASKS.md; история WORKLOG.md.

## GAME-03 — пасы на ход

StrategyTemplate c63d91d, checkout чистый;47unit и4живых тактических критерия прошли140152. Adaptive выбирает будущую свободную точку, получатель начинает забег, удар разрешён при скорости к точке≥350мм/с и расчётной достижимости. Приём подтверждён, следующий удар дал гол; замер0,971м/с и432мм до встречи на первых100мм полёта. Фиксированная точка/коррекция недолёта; прежний пас — запасной. BLUE adaptive/YELLOW baseline, постоянное демо восстановлено и подтверждено active, PID36702/runner36710, свежий vision14:05:20. Детали/ограничения docs/GAME_03.md. ZCode — BENCH-04 через файлы, старый BENCH-03 сохраняется.

## GAME-04 — 2026-10-01 14:35

Ядро d1596b0 (после7aa200e),57unit OK, чистый checkout. Синие: немедленный пересчёт перехвата GK, короткая дуга125–145мм (в живом тесте≤176мм), блок линии собственных ворот при проигрыше контакта, пас≤2250мм, продольные keeper/defender/attacker со сменой ролей. Финальные143107-shape:3критерия OK;143144-tactics:пас на ход/приём/гол сохранились. Демонстрация восстановлена BLUE adaptive/YELLOW baseline. docs/GAME_04.md; ZCode независимые повторы после завершения.

GAME-04 финально подтверждён:143718-shape на d1596b0 dirty=False,3усиленных критерия OK; GK контакт104мм/без гола, дуга≤177мм, блок. Демо active PID41692/runner41699, vision2026-10-01 14:39:39.

## GAME-05 — 2026-10-01 16:22

Итог d744527,60unit OK. Задний650–1450мм в своей половине, передний650–1250мм в чужой при GK/возврате глубокого мяча; минимум1300мм между базовыми точками. Больше нет общего отката обоих к глубокому мячу.161916-shape GK/161929-tactics пас-приём-гол прошли; демо восстановлено PID51946, свежие данные2026-10-01 16:22:07. docs/GAME_05.md.

## LIVE-03 — 2026-10-01 17:07

Табло в Serviz (PAc c28d0ee), счёт MATCH_SCORE и отдельный атомарный match-score.json через рестарты. Стратегия407a87b,65unit+4arena OK; реальный боковой/торцевой отскок измерен, прогноз отражений для GK/перехватчика/приёма. XML Margin200мм: физические стенки2450/1700, арена4900×3400 вокруг разметки4500×3000; ворота открыты. Демо/train не сбрасывают обычный выход за разметку, escape отдельно. Active PID57073, данные2026-10-01 17:07:06, счёт5:3, outs0/escapes0. docs/BOARDS_SCORE.md. UI автообновление/скриншот заблокированы недоступной проверкой browser policy, нужна перезагрузка страницы новой сборки.

## LIVE-04 — 2026-10-01 18:23

Предыдущее ограничение LIVE-03 с отступом200мм снято. PAcmaCS c79694c: собственная GPL-3 сборка grSim, физические борта **по линиям 4500×3000**, открытые ворота. Стратегия2ba3527: прогноз и контакт у новых бортов/стыка ворот;66unit+4arena OK. Реальный probe1482/2230мм центров, открытый створ2407; пас на ход/приём/гол181907-tactics, GK102мм без своего гола182053-shape.

Рабочее место обучения: **http://localhost:8000/training/**, ссылка в табло матча.60 расстановок,120 решений current blue adaptive/yellow baseline,180 PNG кадров-схем. UI рисования с автосохранением: **PAcmaCS/serviz/backend/labels/shot-labels.json**, общий файл Codex/ZCode, в Git не попадает. Нового обученного алгоритма пока нет; сначала человеческие стрелки. Методика и проверки docs/SHOT_LABELING.md. Демо active PID73511, свежий статус2026-10-01 18:24:40, счёт11:8 сохранён; свежие проверки в WORKLOG.

Публикация LIVE-04: командный commit331f157 успешно отправлен origin/main. Разметка человека локальная, в исходный набор/Git не включается.

LIVE-04 fix (2026-10-01 18:39): PAc e648d25, исправлен catch-all маршрута /training/, стабильные пути assets; production build + startup/interaction/routing regression OK. Обновление страницы необходимо для загрузки нового HTML/JS. Матч продолжает работать.

LEARN-01 обзор (2026-10-01 19:27):83 человеческие метки,52 blue/31 yellow. Ломаные подтверждены как пас→приём→удар;33 цепочки.20 меток off-possession требуют отдельного рассмотрения;3 первых паса>2250мм;002-blue own-goal direction исключить из автоматического обучения, raw сохраняется.31 прямой доступный удар≤12° к коду. docs/LABEL_REVIEW.md. Стратегии/демо и labels не менялись; новой обученной модели нет.

GAME-06 (2026-10-01 19:40): StrategyTemplate8ce138a,74unit. Полевой adaptive выбирает пас по будущему shot window/ETA/коридорам; после приёма combine-finish, принимает роль атакующего и пересчитывает ворота. Open shot не заменяется без существенного улучшения; пас≤2250 и достижим по энергии.193546-pressure и193712-lead: dirty=False, приём+завершающий удар+гол. Baseline и GK вынос прежние. docs/GAME_06.md; demo running PID86153, fresh 2026-10-01 19:41:10, счёт19:17 сохранён.

GAME-07 (2026-10-01 20:38): прежняя линия сохранена отдельным commit9ad1f53/командным934661e и опубликованным tag line-play-v1. Adaptive74dbbde теперь играет по флангам/опеке; GK на динамической дуге с отходом и выходом к борту, быстрый удар приоритетен.82unit,203232-flanks4/4,203528-lead пас/приём/гол. Baseline жёлтого прежний. docs/GAME_07.md; финальная GK-проверка и восстановление ниже в WORKLOG.

GAME-07 demo: active PID120144, fresh 2026-10-01 20:40:46, счёт26:20 сохранён. Синие — дуга/фланги, жёлтые baseline. Финальный203650-shot GK104,5мм/без своего гола.

## Остановка перед выключением — 2026-10-01 21:53

По поручению пользователя матч и все сервисы RoboCup корректно остановлены: demo.service inactive, стратегии завершены, PAcmaCS/grSim/Serviz/autoreferee/GameController остановлены через make down/referee-down. Активных Docker-контейнеров нет; порты8000/8100/8081 свободны. Счёт сохранён: синие 37, жёлтые 22. Разметка и исходники сохранены, оба исходных checkout чистые. После включения: make up, make referee-up, make demo. Матч самостоятельно не запускать до следующего поручения пользователя.

## Матч снова запущен — 2026-10-01 23:59

По поручению пользователя восстановлены make up/referee-up/demo. Все5 контейнеров работают, demo.service active, телеметрия свежая. BLUE adaptive (фланги/дуга GK), YELLOW baseline; сохранённый счёт38:22. Движение всех6 роботов и мяча подтверждено за4с, страница Serviz просмотрена через CUA.

## Матч запущен — 2026-10-02 00:26

make up/referee-up/demo выполнены. Demo active, свежая телеметрия 2026-10-02 00:26:03; движение обеих команд подтверждено. BLUE adaptive (фланги/дуга GK), YELLOW baseline; счёт 38:22 сохранён.

## Сохранено и остановлено — 2026-10-02 01:01

Матч/стратегии и сервисы RoboCup штатно остановлены. Demo inactive/running=False, процессов demo/runner нет, контейнеров RoboCup нет. Счёт 42:22, разметка и runtime-статус сохранены; дополнительная копия .runtime/shutdown-snapshots/20261002-010113. Код уже закоммичен/опубликован, исходники не менялись. Дальнейший запуск только по поручению пользователя. Отдельный go2_bag относится к MTS и не затрагивался.

## Матч восстановлен — 2026-10-02 12:48

Сервисы подняты make up/referee-up/demo, demo active/running=True, телеметрия свежая и обе команды движутся. Счёт 42:22 сохранён; BLUE adaptive (фланги/дуга GK), YELLOW baseline.

## GAME-08 — 2026-10-02 13:14

Общий wall-clear для adaptive/baseline: достижимый bank-удар и продолжение выноса после первого отражения. StrategyTemplate014a215 clean,85unit. Final131133-wall-clear на b46d558:4/4, углы вышли на540/588мм от обеих стен, стороны1487/1489мм. Промежуточные FAIL сохранены.

Demo снова active: BLUE adaptive/YELLOW adaptive, running True и обе команды движутся; свежие данные 2026-10-02 13:14:28, счёт новой пары 0:0. Старый счёт adaptive/baseline в .runtime/score-history/adaptive-vs-baseline-before-game08.json. Make demo/match теперь по умолчанию selfplay, baseline доступен через YELLOW=baseline. Документ docs/GAME_08.md, независимый аудит через ZCODE_INBOX.md.

## GAME-09 — 2026-10-02 13:35

Исправлен взаимный contest-block и ожидание паса при свободном спорном мяче. Явное преимущество соперника в контакте нужно для блока, иначе удар/вынос без pass preparation. bf0f409 clean,87unit,133322-contest2/2 (2332/2256мм). Demo adaptive/adaptive восстановлена, running True, первые12с мяч прошёл между крайними положениями3225мм. Счёт пока 0:0; это не доказательство устранения всех застреваний (ранний1stall сохраняется). docs/GAME_09.md/INBOX.

## LIVE-05 — 2026-10-02 13:58

PAcmaCS364e286: пустые слои очищаются, SVG-группы изолированы по экземплярам поля; устранены ghost robots/lines. Цвета ворот при geometry update сохраняются из конфигурации (в текущем матче синие слева). Offline actual-renderer regression100cycles/twofields/empty+missinglayers прошёл, production build OK. Страница обновлена через CUA, видны6 роботов/мяч/табло0:1. Матч adaptive/adaptive восстановлен после обнаруженной остановки сервисов, running True.

LIVE-05 Git: исходный364e286/командный локальный734f4e3 сохранены; push не завершён из-за двух разрывов SSH GitHub22. При восстановлении соединения отправить накопленный commit обычным push.

## GAME-10 — 2026-10-02 14:13

ad7080e clean,92unit: новая синяя adaptive оценивает геометрическую угрозу своих ворот, при score>=.60 и борьбе выходит на линию и выбивает, ближний контакт полевых ускорен. Жёлтая adaptive-old — побайтовый snapshot strategy_game09.py изbf0f409, SHA защищён тестом; общие formation/tactics/safety не менялись.141034-pressure2/2:near линия+2877мм/far2276мм, own_goal False.

Демо восстановлена BLUE adaptive/YELLOW adaptive-old, обе команды движутся, fresh 2026-10-02 14:13:40, счёт пары 0:0. Предыдущий счёт в .runtime/score-history/adaptive-selfplay-before-game10.json. Make demo/match по умолчанию новаяblue/oldyellow. docs/GAME_10.md, аудит INBOX. Эвристика — не калиброванная вероятность/не доказательство преимущества.

GitHub: GAME-10 и ранее задержанная LIVE-05 опубликованы, origin/main2b5b90a.

## GAME-11 / LIVE-06 — 2026-10-02 14:32

BLUE adaptive: последняя треть (1500мм до чужого торца) → точка свободного створа/удар вместо подготовки паса, уже летящий пас доводится до приёма. YELLOW adaptive-old и shared tactics/formation сохранены.97unit, central/flank2/2 выбора удара и движения к воротам; flank близкий промах, не утверждать2гола. docs/GAME_11.md.

Под счётом: удары по траектории, фактически запущенные/принятые пасы, четыре вертикальные четверти по времени.6stats unit + actual TS scoreboard/field regression/build; реальный restart сохраняет накопленные данные. Счёт2:0 из предыдущих розыгрышей сохранён, статистика с14:27:38. Demo adaptive/adaptive-old running, docs/MATCH_STATS.md; коммиты/публикация в WORKLOG.

## GAME-12 — 2026-10-02 15:23

aee45ad clean,103+6unit; закрытый створ в последней трети → безопасная точка паса с большим углом/будущим ударом, вместо безусловного удара. Быстрый bank у боковых/торцевых стен и мяч вдоль борта. adaptive фиксированный GK сохранён; отдельный adaptive-free: ближайший к мячу keeper только в своей половине, без дуги/лимита области, в чужой половине играют все3. Frozen yellow/shared helpers не менялись. docs/GAME_12.md.

151637-game12 на clean aee45ad5/5:side1496/1496мм,end593мм,closed-pass1приём+удар,freeGK№2+1608мм; собственных голов нет. Бесконечная demo ACTIVE BLUE adaptive-free/YELLOW adaptive-old, свежие данные 2026-10-02 15:23:35. Новая серия с15:18:53, прежние счёт/статистика в .runtime/score-history/adaptive-vs-adaptive-old-before-game12-20261002-151851.json. В обычном матче уже есть успешные синие передачи; сила новой версии не доказана.

## LIVE-07 — 2026-10-02 19:41

Пользователь подтвердил проблему отрисовки. PAc b27ed4e: viewport/mouseup/blur, кнопка возврата вида, восстановление закрытого Field и broken savedState, безопасная geometry и продолжение после invalidframe.3actual TS regression +89module build OK, HTTP200/корректныйdrawing7объектов. Новая сборка обслуживается8000; открытая вкладка требует обновления, browseraction заблокирована URLpolicy, визуально не подтверждено. docs/LIVE_07.md. Стратегии и runningadaptive-free/adaptive-old/счёт не менялись. GAME-12 longrun1:36/217stall/154overlap передан ZCode для анализа.

## Остановка — 2026-10-02 20:26

Demo и все пять контейнеров RoboCup корректно остановлены. Счёт синие 6 : 48 жёлтые, удары 134/262, пасы синих 540/921 и жёлтых 78/281 успешных/всего. Финальная статистика сохранена в .runtime/match-score.json и score-history/shutdown-20261002-202607.json. Следующий запуск той же пары adaptive-free/adaptive-old продолжает сохранённую серию.

## Запуск — 2026-10-02 23:33

Сервисы и бесконечная demo активны: BLUE adaptive-free, YELLOW adaptive-old. Сохранённые счёт6:48 и статистика восстановлены; HTTP8000 OK, свежая телеметрия3+3роботов. Готово к отладке тактики.

## GAME-13 — 2026-10-02 23:43

7111800: adaptive-free добавляет переходящую goal-cover страховку (2/3 минимального enemy-to-own-goal, запас100мм, позади мяча). Все роботы доступны пасам; текущие sender/receiver сохраняют команды, страхует свободный третий.106unit OK, live BLUE736мм от ворот при радиусе827мм; HTTP200/demo active, Yellow old неизменна. docs/GAME_13.md.

## GAME-14 — 2026-10-03 00:00

136bbf5: страховка не заменяет действующий GroundKick; bank+rapid допускает сближение сбоку внутри230мм до110мм.108unit, боковые3/3 выход~1493мм, торец20сек2250мм, своястойка1790мм. Yellow frozen неизменна. Повторный тест missingvision после остановки контейнеров; сервисы восстановлены, demo active/HTTP200, счёт6:50 сохранён. docs/GAME_14.md.

## GAME-15 — 2026-10-03 00:19

e18bf9f: новый FinishPassPlan/ReceiveShot — подготовка под угол, компенсация поперечной скорости и контактный auto-kick; fallback обычный приём. Yellow snapshot/sharedPassPlan unchanged.114unit,001819live:one-touch-flight/5armed№2/1received. Эффективность против активной защиты не измерена. Demo BLUEfree/YELLOWold active, HTTP200, счёт6:50 сохранён. docs/GAME_15.md.

## Baseline comparison — 2026-10-03 00:24

Текущая demo BLUEadaptive-free/YELLOWbaseline активна, отдельная статистика с2026-10-03 00:23:38, HTTP200/3+3robots. Предыдущая накопленная серия7:50 (shots145/274, passes590/1001 и86/313) сохранена в.runtime/score-history/adaptive-free-vs-adaptive-old-before-baseline-20261003-002338.json и соседнем-live.json. Возобновлять эту пару командой make demo BLUE=adaptive-free YELLOW=baseline; стандартный Makefile по-прежнему oldyellow. Тактики не менялись.

## GAME-16 — 2026-10-03 01:35

d183559/4bd2a2e: отдельный attack-map против baseline,121unit,010448direct1received/4armed и010705relay2received. Общая28точек карта/выборnearestenemygoalfinisher/directилиrelay, отдельный видимый drawinglayer подтверждён протоколом. Старыйadaptive-free tagpasses-one-touch-v1=e18bf9f; серия14:0+stats архив005519. Make demo теперь attack-map/baseline, возобновляет новую серию; старая make demo BLUE=adaptive-free YELLOW=baseline. Браузерная визуальная проверка не проведена. docs/GAME_16.md.

## GAME-17 — 2026-10-03 01:54

6e44bcc: attack-map переплан150мс до запуска, ожиданиеприёмника в прогнозахзащитников,36точек удара/y0±200 relay, предпочтение безопасногоцентра.126unit/015021directpass/015242centralrelay-shortcut проходят; один расчёт11.64мс. Полёт не перенаправляется, маленькие изменения не отменяют план. Demo attack-map/baseline ACTIVE, HTTP200, счёт4:0 иstats сохранены; отдельныйархивbefore-fast-centre. docs/GAME_17.md.

## GAME-18 — 2026-10-03 10:11

f95e625: attack-map PrecisionPass yaw0.03/lateral10/sidewaysdriftgate; фиксация полёта до переплана, готовыйконтакт не меняется из-за score.131unit/100843-fast-map:received1/armed4,8samples median0.7/max1.9мм firstpassline до80%. Только статическая сцена; матчевую точность наблюдать. Demo attack-map/baselineACTIVE/HTTP200, счёт9:1 иstats сохранены. Старые профили untouched. docs/GAME_18.md.

## GAME-19 — 2026-10-03 10:20

bb23cba: MapReceiveShot до старта при закрытииgeometry едетк plan.point, не к текущемумячу. ОранжевыеR<built-in function id>MOVE показываютцели команд (неполныепути), белаяточка — мячприёма.133unit/101832live1received+5armed/visibleMOVE вprotocol. DemoACTIVE attack-map/baseline, счёт10:2 сохранён; старыепрофилинеизменны. docs/GAME_19.md.

## GAME-20 — 2026-10-03 10:53

Strategy4434abe,149unit. Только BLUEattack-map: открытый удар с любой дальности при ближайшем к чужим воротам игроке/пустом секторе; с препятствиями до1500мм удар, дальше пас. Дальнее добивание после наблюдаемого запуска тем же игроком в RUN, послеrestart другим до касания. Предконтактная отмена при закрытии. SHOOT/FOLLOW SHOT и actualMOVE. Три физические сцены/финальный дальний повтор прошли без своего гола, docs/GAME_20. ДемоBLUEattack-map/YELLOWbaseline восстановлено, прежние счёт/статистика сохранены.

## Остановлено — 2026-10-03 11:01

По просьбе пользователя матч и все сервисы RoboCup штатно остановлены. running=False, счёт BLUE14:YELLOW2. Статистика сохранена в .runtime/match-score.json, дополнительная копия .runtime/shutdown-snapshots/20261003-110148. Код GAME-20 уже опубликован7340aba. Следующий запуск только по поручению пользователя.

## Матч восстановлен — 2026-10-03 13:28

up/referee-up/demo active, BLUE attack-map/YELLOW baseline, счёт14:2 восстановлен и матч продолжается. При старте обнаружен чужой LAN vision10.145.77.29, смешанный с локальным198.18.0.1. SIM-only SSL_VISION_SOURCE_IP filter в SocketReader, Makefileup определяет source из multicastroute; REAL и referee не фильтруются. После пересоздания pacmacs свежие3+3/HTTP200/движение208/199мм подтверждены. Интервал до13:27 содержал смешанныйvision, его статистику не считать чистым сравнением. При смене VPN/сети повторить make up для актуализацииsource.

## Запущено — 2026-10-03 14:18

Все сервисы подняты. BLUEattack-map/YELLOWbaseline, свежие3x3 и движение подтверждены, HTTP200. Сохранённые счёт/статистика восстановлены, текущийсчёт16:4.

## Запуск — 2026-10-03 16:06

up/referee-up/demo: свежие3x3,HTTP200 и движение подтверждены, BLUEattack-map/YELLOWbaseline. Счёт31:6, прежние статистика и код сохранены.

## GAME-21 — 2026-10-03 16:38

Strategy6f2a58e,165unit, новый отдельныйfootball. Исследование16тактик/18источников синхронизировано; сроки готовности корпуса/yaw, выборdirect/relay по времени, передача страховки и ограниченное давление после потери. Контрольныйпас→приём→удар→гол и боковойвынос прошли, docs/GAME_21. Старыйattack-map4434abe сохранён; прежние34:6/stats в score-history. Новый BLUEfootball/YELLOWbaseline матч0:0 на отдельнойсерии; движение3x3/HTTP200/Tracebackнет подтверждены. make demo поумолчаниюfootball; возвратdemo-restart BLUE=attack-map. Полныйbenchmark исследования ещёнепроведён.

## Остановлено — 2026-10-03 17:10

По просьбе пользователя demo и все контейнеры RoboCup штатно остановлены. running=False; итоговая статистика сохранена в .runtime/match-score.json и .runtime/shutdown-snapshots/20261003-171010. Код сохранён без изменений. Следующий запуск по поручению пользователя.

## Реальный FB4 интерфейс — 2026-10-03 17:34

По поручению пользователя PAcmaCS/Serviz запущены CTRL=FB4 DIV=divC с исходным config.yml. Камера10.0.120.47/4500x3000, BLUE0; существующий ID0→220. Только сервисы интерфейса, стратегия/demo/grSim не запущены. robocup-ssl-field-view.service: проводной multicast membership и видимый REAL_TEST_PLAN. http://localhost:8000 HTTP200, свежийvision подтверждён. Ручное движение по просьбе пользователя приостановлено; короткие проезды работали, полный маршрут не выполнен. Существующий config и код не менялись.

REAL-01 актуально: BLUE0 FB4, штатный config; сеть eno1/10.0.120.112 восстановлена. Тест 2м/с/2м/с² завершён, peak2.024м/с, торможение после центра/остановка x=-1333мм; STOP отправлен, ожидаем оценку пользователя.

REAL-01 2026-10-03 18:29: 2м/с/2м/с² оценено нормально; 4м/с² отклонено (резкость/увод). Последний trial2м/с/3м/с² completed, peak1.892м/с, уход≈14см; STOP sent, ожидаем оценку.

REAL-01 2026-10-03 18:32: тесты завершены пользователем. Выбраны2м/с и2.4м/с²; отдельного прогона2.4не было, 2.5оценено почтиOK. BLUE0 остановлен после последнего проезда, motionpaused. Штатный PAcmaCSconfig прежний; интерфейс FB4/vision оставлен.

REAL-02 2026-10-03 18:52: BLUE0 FB4: дрибблер15/движение/перевозкавцентр подтверждены пользователем. Один нижний удар setting3 после3секcharging отправлен/STOP; результатожидает оценки. Автозахват заблокирован нестабильным ballvision, отдельные carry/kick manual подтверждены человеком. Штатныйconfigбезизменений.

REAL-02 2026-10-03 19:06: lower6 принятпользователем,charge5sec/pulse100ms. Fullcycle пока не выполнен: роботпересталреагироватьнаmotion (probe150ммс/1sec≈2мм),base220/networkOK. STOPsent, ждёмпроверки/перезапускаBLUE0 пользователем.

REAL-02 2026-10-03 19:17: assisted циклBLUE0подъезд/дрибблер15/центр/нижнийудар6→ворота+X подтверждёнпользователем. Charge5sec/pulse100ms, STOPпоследнегоцикла. Полныйавтоциклнепроверениз-за потериballvisionуfront; humanподтвержденияpossession. Ждёмследующуюточкуилиstop.

REAL-AUTO 2026-10-03 19:27: постоянныйrobocup-ssl-auto-ball.service active, BLUE0existingFB4config, max2м/с/acc2.4м/с²/drib15/lower6/5секcharge/100мсpulse. 30unitOK; одинавтоматическийкомандныйциклдошёлдоудара, goalнеподтверждён. Потеряpose/ball/obstacle→STOP+PAUSE/автовозобновление. ПоследнийстатусPAUSEfreshBLUE0lost. Сервисоставленработатьпоинструкциипользователя; stop_auto_ball.sh илиsystemctl--userstop.

REAL-AUTO 2026-10-03 19:32: правкиfree2мс/nearball300/carry0.6мс+acc0.8мс²/drib1секrampготовы,33unitOK. Сервисостановленштатно; запускждёткабельполя(eno1DOWN/carrieroff/noIP).

REAL-AUTO 2026-10-03 19:33: offlineправкиГОТОВЫ,33unitOK; реальногопогонаизмененийнебыло. Полеотключено, сервисautoостановлен. Свободныйход2мс, замедлениеумяча, carry0.6мс/acc0.8мс², drib0→15за1сек. Длявозобновленияstart_auto_ball.shпослесети.

REAL-AUTO 2026-10-03 19:42: все сервисыRoboCupостановленыпопоручениюпользователя, PAcmaCS/Servizcontainersremoved, field-viewstopped, autoinactive. Правки33unitOKсохранены; следующийзапусквручнуюstart_auto_ball.shпридоступномполе.

REAL-AUTO 2026-10-04 11:34: системаFB4/Serviz/field-view/autoactive, сеть112/base220OK/vision47жив. BLUE0нетвvision(есть2/6/14), скриптждётBLUE0наPAUSEбездвижения; пользовательуведомлён.

REAL-AUTO 2026-10-04 11:37: выбранBLUE2поразрешениюпользователя, robot-id2persisted; auto/field-view/FB4/Servizactive. Все softнастройкипрежние;33unitOK. Штатныйconfigнеизменялся. ДругиеIDобрабатываютсякакпрепятствия.

REAL-AUTO 2026-10-04 11:41: автономныйциклBLUE2перезапущенпопоручениюпользователя,active; последниеsoftнастройкипрежние.

REAL-AUTO 2026-10-04 11:46: BLUE2active сboardpickup/безблокировокдругихроботов(попрямомуuserrequest).35unitOK; camera/ownfieldboundaryguardsпрежние. Center→lower6, softcarry/dribпрежние.

REAL-AUTO 2026-10-04 11:54: исправленыpickup/carryheading/поворотвцентредляотсутствияудара,38unitOK; автоBLUE2active, сейчасcameraBLUE2lost/PAUSE. Реальногоударапослеправокещёнеподтверждено; userуведомлён.

- 2026-10-04 11:58, Codex: BLUE2 автономно выполнил зарядку5с и нижний удар6 из центра; SSL-Vision ballx173→2208,y≈−18мм. Сервис active, человек ещё не подтвердил гол. Потеря распознавания мяча останавливает текущий захват.

- 2026-10-04 12:02, Codex: REAL-DIRECT подготовлен/DONE offline: отдельный direct_ball.py для удара с места, 4 теста OK. Не запущен; текущий auto-ball BLUE2/PID13063 active. Переключение позже через stop_auto_ball.sh и start_direct_ball.sh.

- 2026-10-04 12:12, Codex: REAL-DIRECT RUNNING наBLUE2, service robocup-ssl-direct-ball PID13758; старыйauto-ball остановлен. Обе вратарские зоны500x1300мм +120мм исключены с обходом/торможением; 8testsOK. Реальный цикл нового режима предстоит подтвердить.

- 2026-10-04 12:17, Codex: REAL-DIRECT обновлён и перезапущен BLUE2: дрибблер разгоняется с начала подъезда, 0→15 за1с, ещё до контакта; 9testsOK.

- 2026-10-04 12:21, Codex: REAL-DIRECT BLUE2 перезапущен с заходомпо дуге320мм за мяч/выравниванием передGRAB; earlydrib/zoneguardsсохранены,11testsOK.

- 2026-10-04 12:27, Codex: REAL-DIRECT BLUE2active: посленаведениянижнийautokick6/окно1с, manualoff; у бортаband180ммзахватпередомбездуги.14testsOKвключаяFB4packet, реальноесрабатываниедатчикапредстоитпроверить.

- 2026-10-04 12:32, Codex: REAL-DIRECT BLUE2active, исчезновениемячаактивногоподбора→зарядка/нижнийautokick6→WAIT;17testsOK.

- 2026-10-04 12:42, Codex: REAL-DIRECT BLUE2active: захват±2.9°, доворачивание передподачей; negativeYс мячомкцентрувместодвижениявдольборта.19testsOK.

- 2026-10-04 12:46, Codex: directBLUE2updated/running, захват±4.5°, финальныйGRABтольковперёдбезбоковойскорости;21testsOK.

- 2026-10-04 12:57, Codex: directBLUE2updated/running: lower-rightaimсместа+hiddenalign, negativepickupCW15°, arc160мм/max1мс.24testsOK, камераbiasнеподтверждённезависимо.

- 2026-10-04 13:03, Codex: выбранBLUE6вместоBLUE2, стабильнонаполе; управлениеостаётсяостановлено, следующийзапускпоумолчаниюID6.

- 2026-10-04 13:04, Codex: direct-ballactiveнаBLUE6PID15790; пользовательразрешилдвижение.

- 2026-10-04 13:13, Codex: directBLUE6active, проверенвизуальныйID6/rawpose; автоматическиймедленныйвыходизвратарскойзоны200ммсразрешён,25testsOK.

- 2026-10-04 13:22, Codex: directBLUE6active сSEAT100ммпослезахватапередповоротом/перевозкой;26testsOK.

- 2026-10-04 13:29, Codex: universalgameDONEoffline: yellow+Xsaved/blue−XselectedBLUE6,29testsOK. RobotcontrolOFF; passivefieldviewactive.

- 2026-10-04 13:32, Codex: BLUE6универсальнаяигра−XactivePID16514попоручениюuser.

- 2026-10-04 13:42, Codex: baselineBLUE3×3unitactive, IDs5GK/6+7field, attack−X; trainingRUN без внешнегоGC. SinglebotSTOP.2tests/dryrunOK, ждётсвежегомяча.

- 2026-10-04 13:44, Codex: baseline3×3phaseattack/freshball/все5,6,7командуются, roles5GK6attacker7defender. ServiceactivePID17180; duplicatevisionID/dt0исправленвадаптере.

- 2026-10-04 13:57, Codex: REAL-3V3 защиты готовы (5 recovery + 2 baseline tests), STOP ВСЁ показан и проверен в PAcmaCS. Старт BLUE5/6/7 разрешён пользователем, но ожидает кабель поля: eno1 carrier0/IP отсутствует; USB NIC в сети10.241.134.0/24. Control OFF; локальный stop API active.

- 2026-10-04 14:18, Codex: REAL-3V3 RUNNING YELLOW1/3/4, GK1; свои ворота +X/атака −X явно подтверждены пользователем. PID21189, свежие poses всех 3, protections active, STOP ВСЁ в PAcmaCS доступен.

- 2026-10-04 14:18, Codex: по исправлению пользователя стороны YELLOW развёрнуты: свои ворота −X, атака +X. Предыдущий baseline штатно STOP, перезапуск YELLOW1/3/4 --attack1.

- 2026-10-04 14:24, Codex: REAL-3V3 YELLOW1/3/4 расставлены (live ready); команды приводов/ballactuators нулевые. ЗАПУСК МАТЧА/СТОП ВСЁ видны в PAcmaCS, ждёт пользовательского запуска.

- 2026-10-04 14:26, Codex: НА СТАРТ добавлена/проверена: возврат в formation и ожидание запуска; отдельные ЗАПУСК МАТЧА/СТОП ВСЁ сохранены.

- 2026-10-04 14:29, Codex: НА СТАРТ live исправлена/POST200: устранена зависимость rg/PATH. Последний пользовательский STOP выполнен, controllerOFF; passivefield-view восстановлен.

- 2026-10-04 14:45, Codex: offlineготово angular+20% всем/GKlinear+20%/field-view targetNone crash исправлен, независимый view стартует с wrapper. Без любых перезапусков; controllerOFF по факту проверки. Изменения применятся при следующем запуске кнопкой, live validation pending.

- 2026-10-04 14:50, Codex: fast_capture realonly готов offline: полевые rapid/финальныйfeed250..700 без таймера. GK/дрибблер early ramp сохранены. 2unit+actualActioncheck OK; PID26434 не перезапускался, применение при следующем старте.

- 2026-10-04 15:06, Codex: defense-clear готов/ждёт сети поля: fixedGK/быстрыйвынос/ETAblock/второйscreen,13tests+mirror OK. YELLOW1/3/4attack+X; userразрешилстарт. eno1carrier0, controllerOFF, требуется кабель.

- 2026-10-04 15:09, Codex: defense-clear RUNNING YELLOW1GK/3/4, свои−X/атака+X, PID31328. Dryrun/livepipeline проверены; все3freshпоследнеенаблюдение. Fieldview/APIactive, физическая оценка pending.

- 2026-10-04 15:18, Codex: YELLOW1/3/4 defense-clear activePID32728; user-approvedrestart. GKполукруг600мм, ownhalfвынос/enemyhalfсразуgoal/earlyautokick. Все3видны, passiveviewactive.

- 2026-10-04 15:28, Codex: defense-clear YELLOW1/3/4livePID34302, frontwallpickup/pull/aim + freeattacker1.5m/s/earlyautokick + ownhalfopen goalprioritized. All3fresh, view/APIactive; hardwarefeedback pending.

- 2026-10-04 15:46, Codex: REAL-CONTACT-BRAKE готов и проверен, YELLOW1/3/4 attack+X. APIstart был успешен, последующий UIstop сохранён; управление OFF, продолжение ожидает ответ пользователя.

- 2026-10-04 16:00, Codex: REAL-CAPTURE-CHIP DONE/RUNNING YELLOW1GK/3/4attack+X PID41759; дожим/slowcarryyaw/GKbodyexclusion/randomgroundchip. 39tests+livecommands OK, все3fresh, physicalfeedback pending.

- 2026-10-04 16:04, Codex: REAL-CAPTURE-CHIP финальная версия RUNNING PID42800/YELLOW1,3,4attack+X; 40testsOK, guards/shotmode/misalignedcontact review исправлены.

- 2026-10-04 16:37, Codex: REAL-SHOT-BY-TARGET код DONE, поenemygoal ground/иначеchip, randomoff. 27tests+1APIerror test OK; deploy ждёткабеляeno1carrier0, controllerOFF.

- 2026-10-04 16:43, Codex: REAL-SHOT-BY-TARGET загружен/PID50207 FORMATION YELLOW1/3/4attack+X; сеть .112 восстановлена, ready/freshposes подтверждены, матч ждёткнопку.

- 2026-10-04 17:04, Codex: YELLOW1GK/3/4attack+X MATCH RUNNING PID53337, all3fresh/commands confirmed; groundgoal/chipclear rule active.

- 2026-10-04 17:28, Codex: USER STOP ALL выполнен, controllerOFF/MainPID0/active[]; BLUEне запускался, пассивныйview/APIactive. Ждать нового явного запуска.

- 2026-10-06 10:05, Codex: REAL-GIT package READY, tools/real-launch + UI3buttons + sourceexport, 142testsOK; push в командный main выполняется. Последний USER STOP сохраняется.

- 2026-10-06 10:08, Codex: REAL-GIT DONE, main d6e3407 содержит весь realruntime/UI/docs; 142testsOK. USER STOP ALL сохраняется, ни RoboCup units ниDockercontainers не работают. Движение не запускать без нового поручения.
