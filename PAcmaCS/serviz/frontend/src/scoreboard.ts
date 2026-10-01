import { bus } from './socketManager';

const header = document.createElement('header');
header.id = 'matchScore';
header.setAttribute('aria-label', 'Счёт тренировочного матча');
header.innerHTML = `<div class="score-team blue-team"><span class="score-dot"></span>Синие</div>
  <div class="score-tally" aria-live="polite"><span id="blueScore">—</span><span class="score-colon">:</span><span id="yellowScore">—</span></div>
  <div class="score-team yellow-team">Жёлтые<span class="score-dot"></span></div>
  <div id="scoreStatus">Ожидаем матч…</div><a href="/training/" style="color:#a8ccff;margin-left:auto;font-size:14px">Разметка ударов ↗</a>`;
document.body.appendChild(header);
const blue = header.querySelector('#blueScore')!;
const yellow = header.querySelector('#yellowScore')!;
const status = header.querySelector('#scoreStatus')!;
let received = 0;
bus.on('update_telemetry', (data: Record<string, any>) => {
  const score = data?.MATCH_SCORE;
  if (!score || !Number.isInteger(score.goals_blue) || !Number.isInteger(score.goals_yellow)) return;
  blue.textContent = String(score.goals_blue);
  yellow.textContent = String(score.goals_yellow);
  received = performance.now();
  status.textContent = `${score.running ? 'Тренировочный матч' : 'Матч приостановлен'} · ${score.boards ? 'Борта' : 'Открытое поле'} · Розыгрыш ${score.round}`;
});
setInterval(() => {
  if (received && performance.now() - received > 5000) status.textContent = 'Нет свежих данных матча';
}, 1000);
