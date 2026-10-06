# Задачи robocup SSL

| ID | Задача | Владелец | Статус | Критерий готовности |
|---|---|---|---|---|
| SYNC-01 | Общие файлы состояния и протокол Codex/ZCode | Codex | Готово | AGENTS, STATE, TASKS, WORKLOG согласованы |
| RES-01 | Правила, открытые решения, план игры | Codex | Готово | Источники, ограничения и поэтапный план в docs/research |
| RULE-01 | Проверить применение найденных правил divC к хакатону | Человек | Открыт вопрос | Публичный регламент SPbUnited найден; отдельные условия мероприятия/сдачи ещё не известны |
| TEAM-01 | Командный Git remote | Codex | Готово | Приватный ssl-robofinist, подтверждённый repo-scoped ключ, source-only монорепозиторий/CI; origin организаторов сохранены |
| BASE-01 | Зафиксировать измеримый baseline шаблона | Codex | Готов первый стенд | Сценарии, seed, метрики, сохранённые результаты |
| RULE-02 | Проверить штатные действия и referee-переходы | Codex | Базовые проверки пройдены; полный аудит открыт | HALT/STOP/restart/placement и пропавшие данные проверены |
| GAME-01 | Роли, защита, атака, пас и переходы | Codex | Первая версия готова; улучшения после измерений | Отдельные изменения сравниваются с baseline |
| BENCH-02 | Независимые сценарии, 20 пар сравнений и аудит | ZCode | Готово 01.10 10:35 | tools/scenarios/ (runner+summarize+README), docs/reviews/ZCODE_BENCHMARK.md; 66 эпизодов/33 пары, referee-check пройден; преимущество adaptive не подтверждено |
| RULE-03 | Физический вывод после карточки и полное divC-судейство | Не назначен | Не реализовано | Полный матч с карточками и оценкой нарушений |
| DEMO-01 | Запустить и показать игру двух стратегий | Codex | Бесконечная служба запущена01.10 09:54 | Автоматические розыгрыши, make demo-status/demo-stop |
| FIX-01 | Колебания и отсутствие удара у мяча | Codex | Исправлено dcc3d7d/a491c9c | 23 теста, четыре живых сценария с ударами,120с двух команд без общего замирания |
| LIVE-01 | Бесконечные розыгрыши, подхват правок и обзор ZCode | Codex | Готово | Проверены goal/out/stall/timer/reload и фоновая служба; docs/LIVE_MATCH.md и ZCODE_REVIEW_CODEX.md |

30.09.2026 пользователь разрешил реализацию и двухкомандные матчи. ZCode может выбрать независимую задачу анализа, сначала записав владельца и начало в WORKLOG.


Подробный результат Codex — docs/IMPLEMENTATION_STATUS.md; промпт ZCode — HANDOFF_ZCODE.md.


| GAME-02 | Удар мимо GK, выход, резкий подход и управляемый пас | Codex | Первая итерация внедрена; надёжность стоек открыта |39unit, живые тактические сцены; долгие прогоны выявили остаточные зависания, docs/GAME_02.md |
| BENCH-03 | Независимая диагностика GAME-02 и сравнение | ZCode | ГОТОВО К ДИАГНОСТИКЕ | Сначала повторяемость стоек/пересечения и пик скорости, затем20пар60с; INBOX/OUTBOX |
| LIVE-02 | Восстановление некорректного пересечения в симуляторе | Codex | Готово | physics-overlap reset1с, отдельный счётчик/лог; fault injection прошла |

| GAME-03 | Пас в будущую точку, забег и приём | Codex | Готова первая версия c63d91d |47unit/4живые сцены; получатель бежит при запуске, подтверждённый приём и гол |

| BENCH-04 | Независимый аудит пасов на ход | ZCode | Готово к проверке |5 зеркальных повторов, движущиеся защитники, ETA/приём/продолжение атаки; INBOX |

| GAME-04 | Перехват GK, короткий поворот у мяча, блок удара, короткий пас и продольные роли | Codex | Готова первая версия d1596b0 |57unit,3новых живых сцены + пас/приём/гол; docs/GAME_04.md |

| GAME-05 | Разнести переднего и заднего по длине поля | Codex | Готово d744527 |60unit, GK и пас сохранились, демо восстановлено; docs/GAME_05.md |

| LIVE-03 | Видимый счёт, физические борта и прогноз отскоков | Codex | Реализовано; UI-снимок недоступен |65+4теста, физические отскоки, score telemetry/restart; docs/BOARDS_SCORE.md |

| LIVE-04 | Борта по линиям,60 сцен и автоматическое сохранение стрелок | Codex | Готово; демо восстановлена | Физический отскок/открытый створ,66+4 теста, API persistence/CORS,120 решений, docs/SHOT_LABELING.md |
| LEARN-01 | Настройка выбора ударов по человеческим стрелкам | Codex/ZCode | Ожидает разметку | Читать общий labels, группировать сцены для отложенной проверки; не менять исходные предложения |

| LIVE-04-FIX | Кнопка разметки открывает нужную страницу | Codex | Готово e648d25 | Убран SPA catch-all, абсолютные assets, startup/interaction/routing regressions и production build |

| LEARN-01-REVIEW | Разобрать человеческие стрелки и качество набора | Codex | Готово |83 метки, подтверждена семантика цепочек, exclusions/приоритеты в docs/LABEL_REVIEW.md; исходные данные сохранены |

| GAME-06 | Выбор комбинации по будущему удару и завершение после приёма | Codex | Готово8ce138a |74unit; чистые lead/pass-pressure приём+combine-finish+shots1+гол |
| BENCH-06 | Независимая проверка комбинаций при движущихся соперниках | ZCode | Готово к проверке | Зеркальные повторения/ETA/доступность будущего окна; INBOX и docs/GAME_06.md |

| GAME-07 | Сохранить линию; дуга GK и фланги/опека полевых | Codex | Готово74dbbde | Snapshot line-play-v1,82unit,4/4живые сцены, пас/приём/гол |

- SHUTDOWN-01 — Codex — DONE (2026-10-01 21:53): корректная остановка матча/сервисов перед выключением; процессов стратегии и активных контейнеров нет, данные сохранены.

- LIVE-RESUME — Codex — DONE (2026-10-01 23:59): сервисы/бесконечный матч восстановлены, обе команды движутся, страница матча работает.

- LIVE-RESUME-02 — Codex — DONE (2026-10-02 00:26): запуск сервисов и бесконечного матча, обе команды движутся.

- SHUTDOWN-02 — Codex — DONE (2026-10-02 01:01): сохранены данные, создан локальный snapshot счёта/разметки, матч и сервисы остановлены.

- LIVE-RESUME — Codex — DONE (2026-10-02 12:48): матч восстановлен для просмотра, движение обеих команд проверено.

- GAME-08 — Codex — DONE (2026-10-02 13:14): вынос от бортов для обоих профилей,85unit/4физических эпизода; adaptive/adaptive демонстрация работает.

- GAME-09 — Codex — DONE (2026-10-02 13:35): конкретный симметричный тупик/ожидание паса исправлены;87unit,2контактных эпизода. Длительная игра без watchdog остаётся предметом аудита ZCode.

- LIVE-05 — Codex — DONE (2026-10-02 13:58): исправлены старые линии/роботы при пустых обновлениях и смешивание слоёв разных окон; regression/build/визуальная проверка.

- GAME-10 — Codex — DONE (2026-10-02 14:13): синяя оценка угрозы/блок с выносом/быстрый контакт; жёлтая snapshot неизменна,92unit/2sim, сравнение запущено.

| GAME-11 | Оценка атакующего удара и приоритет в последней трети | Codex | Готово |97unit/2живые сцены, синий новый/жёлтый старый, docs/GAME_11.md |
| LIVE-06 | Удары, успешные пасы и время по четвертям под счётом | Codex | Готово |6unit/TS regressions/build/UI, сохраняется через restart, docs/MATCH_STATS.md |

| GAME-12 | Активные стены, пас из закрытого створа, отдельный свободный GK | Codex | Готово aee45ad |103+6unit/5sim; BLUE adaptive-free vs frozen yellow, fixed GK доступен |
| BENCH-12 | Независимый аудит GAME-12 | ZCode | Готово к проверке | Зеркальные стены/движущийся мяч, перехват пасов, роли GK; одинаковые seed, отчёт OUTBOX |

| LIVE-07 | Восстановление исчезнувшего поля и устойчивость UI | Codex | Сборка исправлена; визуальная проверка ожидает обновления вкладки | actual TS regressions/build/HTTP OK, browser URLpolicy блокирует refresh |

- STOP-20261002 — Codex — DONE (2026-10-02 20:26): корректная остановка demo/5контейнеров, финальная статистика проверена и архивирована.

- START-20261002 — Codex — DONE (2026-10-02 23:33): сервисы/demo запущены, HTTP/телеметрия/восстановление статистики проверены.

- GAME-13 — Codex — DONE (2026-10-02 23:43): динамическая страховка2/3, сохранение пасов,106unit/живой матч.

- GAME-14 — Codex — DONE (2026-10-03 00:00):108unit, боковые/торцевые живые эпизоды; медленный обход торца остаётся наблюдать.

- GAME-15 — Codex — DONE (2026-10-03 00:19): подготовленный пас в удар,114unit/живое armed-подтверждение; матч запущен для оценки.

- BASELINE-COMPARE — Codex — DONE (2026-10-03 00:24): снимок7:50/stats, новая серия free/baseline запущена.

- GAME-16 — Codex — DONE (2026-10-03 01:35): отдельная общая карта атаки/direct+relay,121unit/две живые сцены, visible drawinglayer, матч запущен.

- GAME-17 — Codex — DONE (2026-10-03 01:54): быстрый переплан/безопасный центр,126unit/2живые сцены, обычный матч восстановлен.

- GAME-18 — Codex — DONE (2026-10-03 10:11): точный контакт/фиксацияполёта,131unit/контрольный пас, матч восстановлен.

- GAME-19 — Codex — DONE (2026-10-03 10:20): корректнаяprepцель иactualmovementdraw,133unit/живойпас/протоколотрисовки.

- GAME-20 — Codex — DONE (2026-10-03 10:53): дальность удара/пас/легальное добивание,149unit/3физические сцены/финальныйповтор; матч восстановлен.

- FOOTBALL-RES-01 — Codex football research — DONE: 16принципов/18источников/shortlist5/3эксперимента. Финальные outputs синхронизированы Codex в общей папке при GAME-21; технический блок записи закрыт.

- GAME-21 — Codex — DONE (2026-10-03 16:38): отдельныйfootball/165unit/пас-приём-удар-гол и бортовая сцена; новый матчfootball/baseline запущен.

- REAL-01 — Codex — интерфейс FB4 ГОТОВ (2026-10-03 17:34); медленный маршрут НА ПАУЗЕ по просьбе пользователя: HTTP/vision/слой плана подтверждены, только BLUE0.

- REAL-01 speed tuning — Codex — ОЖИДАЕТ ОЦЕНКУ: 2м/с + 2м/с² center_brake пройден; бинарный поиск продолжать после ответа пользователя.

- REAL-01 acceleration tuning — Codex — ОЖИДАЕТ ОЦЕНКУ: acceleration[2,4], midpoint3м/с² при speed2м/с; каждый проезд после обратной связи.

- REAL-01 speed/acceleration tuning — Codex — DONE по решению пользователя: рабочие2м/с/2.4м/с² сохранены, дальнейшие тесты прекращены; абсолютный maxspeed не установлен.

- REAL-02 ball drill — Codex — IN PROGRESS: dribbler и carryцентр подтверждены; lowerkick3 отправлен, ждёт оценки. Полный автоматический цикл требует устойчивого распознавания мяча.

- REAL-02 ball drill — Codex — assisted цикл DONE/автоматизация IN PROGRESS: groundgoal6/capture/carry подтверждены; устранить потерю ballvision для полного auto. Ожидает следующиймяч/stopпользователя.

- REAL-AUTO — Codex — запуск DONE/RUNNING: самостоятельныйсервисдо2м/с, onecommandcycle→PULSEпроверен; надёжностьgoal/repeatedcaptureнеподтверждена, паузыпотериvisionобрабатываютсяскриптом. Сервиспродолжаетработатьбезмодели/ручныхподтверждений.

- REAL-AUTO soft carry/dribbler — Codex — DONE offline: free2мс/nearballbraking/carry0.6мс+acc0.8мс²/drib1секramp,33unitOK. Реальнуюпроверкупослеправоквыполнитьпоследоступноститполя; serviceостановлен.

- REAL-AUTO selected ID — Codex — DONE/RUNNING: --robot-id2/динамическийview/STARTdefault2,33unitOK, сервисзапущен.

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
