import { bus } from './socketManager';

const header = document.createElement('header');
header.id = 'matchScore';
header.setAttribute('aria-label', 'Счёт тренировочного матча');
header.innerHTML = `<div class="score-main"><div class="score-team blue-team"><span class="score-dot"></span>Синие</div>
  <div class="score-tally" aria-live="polite"><span id="blueScore">—</span><span class="score-colon">:</span><span id="yellowScore">—</span></div>
  <div class="score-team yellow-team">Жёлтые<span class="score-dot"></span></div>
  <div id="scoreStatus">Ожидаем матч…</div><a href="/training/" style="color:#a8ccff;margin-left:auto;font-size:14px">Разметка ударов ↗</a><button id="restoreField" style="padding:5px 8px;cursor:pointer">Вернуть поле</button></div>
  <div class="match-stats" title="Удар: мяч после контакта направлен к створу до отскока, включая промахи до 20 см от штанг. Пас: фактический запуск; успешный — подтверждённый приём. Четверти: время наблюдения без сбросов." aria-label="Статистика матча">
    <div class="team-stats blue-team"><span>Удары к воротам <b id="blueShots">—</b></span><span>Пасы <b id="bluePasses">—</b><small>всего / успешных</small></span></div>
    <div class="quarter-stats"><div class="quarter-title">Время мяча по четвертям · слева → направо <span id="statsTime"></span></div><div class="quarter-track">${[1,2,3,4].map(i => `<div class="quarter"><span>${i}</span><b id="quarter${i}">—</b><div class="quarter-meter" id="quarterMeter${i}"></div></div>`).join('')}</div></div>
    <div class="team-stats yellow-team"><span>Удары к воротам <b id="yellowShots">—</b></span><span>Пасы <b id="yellowPasses">—</b><small>всего / успешных</small></span></div>
  </div>`;
document.body.appendChild(header);
header.querySelector('#restoreField')!.addEventListener('click',()=>bus.emit('restore_field'));
const blue = header.querySelector('#blueScore')!;
const yellow = header.querySelector('#yellowScore')!;
const status = header.querySelector('#scoreStatus')!;
let received = 0;
bus.on('update_telemetry', (data: Record<string, any>) => {
  const score = data?.MATCH_SCORE;
  if (!score || !Number.isInteger(score.goals_blue) || !Number.isInteger(score.goals_yellow)) return;
  blue.textContent = String(score.goals_blue);
  yellow.textContent = String(score.goals_yellow);
  const stats=score.stats;
  if (stats?.version===2) {
    for (const color of ['blue','yellow']) {
      header.querySelector(`#${color}Shots`)!.textContent=String(stats.shots[color]);
      header.querySelector(`#${color}Passes`)!.textContent=`${stats.passes[color].total} / ${stats.passes[color].successful}`;
    }
    stats.quarter_percent.forEach((value: number, i: number) => {
      header.querySelector(`#quarter${i+1}`)!.textContent=`${value.toFixed(1)}%`;
      (header.querySelector(`#quarterMeter${i+1}`) as HTMLElement).style.width=`${Math.max(0,Math.min(100,value))}%`;
    });
    header.querySelector('#statsTime')!.textContent=`· ${Math.floor(stats.observed_seconds/60)}:${String(Math.floor(stats.observed_seconds%60)).padStart(2,'0')}`;
  }
  received = performance.now();
  status.textContent = `${score.running ? 'Тренировочный матч' : 'Матч приостановлен'} · ${score.boards ? 'Борта' : 'Открытое поле'} · Розыгрыш ${score.round}`;
});
setInterval(() => {
  if (received && performance.now() - received > 5000) status.textContent = 'Нет свежих данных матча';
}, 1000);
