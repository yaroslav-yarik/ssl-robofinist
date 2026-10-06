(() => {
  const box = document.createElement('div');
  box.style.cssText = 'position:fixed;right:18px;top:14px;z-index:2147483647;display:flex;align-items:center;gap:10px;padding:8px;background:#151922;border-radius:10px;box-shadow:0 3px 14px #0008;font:14px sans-serif;color:white';
  const button = document.createElement('button');
  button.textContent = 'СТОП ВСЁ';
  button.title = 'Остановить всех управляемых роботов, дрибблеры, зарядку и удары';
  button.style.cssText = 'background:#d52332;color:white;border:2px solid #ffabb2;border-radius:7px;padding:13px 22px;font:bold 18px sans-serif;cursor:pointer';
  const status = document.createElement('span');
  status.textContent = 'Проверка связи…';
  const start = document.createElement('button');
  start.textContent = 'ЗАПУСК МАТЧА';
  start.title = 'Запустить игру выбранной команды';
  start.style.cssText = button.style.cssText.replace('#d52332','#167847').replace('#ffabb2','#91e8b8');
  const formation = document.createElement('button');
  formation.textContent = 'НА СТАРТ';
  formation.title = 'Остановить матч и вернуть роботов в стартовую расстановку';
  formation.style.cssText = button.style.cssText.replace('#d52332','#285eaa').replace('#ffabb2','#a6caff');
  box.style.flexWrap = 'wrap';box.style.maxWidth = 'calc(100vw - 36px)';
  box.append(formation, start, button, status);document.body.append(box);
  const api = 'http://127.0.0.1:8009';
  let stopping = false;
  button.addEventListener('click', async () => {
    if (stopping) return;
    stopping = true;status.textContent = 'Останавливаю…';
    try {
      const response = await fetch(api + '/stop', {method:'POST',headers:{'Content-Type':'application/json','X-Robot-Control':'stop'},body:'{}',signal:AbortSignal.timeout(20000)});
      const result = await response.json();
      if (!response.ok || !result.stopped) throw new Error('stop failed');
      status.textContent = 'Все остановлены';
    } catch { status.textContent = 'Ошибка STOP — связь с кнопкой потеряна'; }
    finally { stopping = false; }
  });
  start.addEventListener('click', async () => {
    if (stopping) return;
    start.disabled = true;status.textContent = 'Запускаю матч…';
    try {
      const response = await fetch(api + '/start', {method:'POST',headers:{'Content-Type':'application/json','X-Robot-Control':'start'},body:'{}',signal:AbortSignal.timeout(20000)});
      const result = await response.json();
      if (!response.ok || !result.started) throw new Error('start failed');
      status.textContent = 'Матч запущен';
    } catch { status.textContent = 'Ошибка запуска матча'; }
    finally { start.disabled = false; }
  });
  formation.addEventListener('click', async () => {
    if (stopping) return;
    formation.disabled = true;status.textContent = 'Возвращаю на старт…';
    try {
      const response = await fetch(api + '/formation', {method:'POST',headers:{'Content-Type':'application/json','X-Robot-Control':'formation'},body:'{}',signal:AbortSignal.timeout(20000)});
      const result = await response.json();
      if (!response.ok || !result.started) throw new Error('formation failed');
      status.textContent = 'Расстановка · ждём запуск';
    } catch { status.textContent = 'Ошибка возврата на старт'; }
    finally { formation.disabled = false; }
  });
  async function refresh() {
    if (stopping) return;
    try {
      const response = await fetch(api + '/status', {signal:AbortSignal.timeout(3000)});
      const result = await response.json();
      status.textContent = !result.active.length ? 'Все остановлены' : result.mode === 'formation' ? 'Расстановка · ждём запуск' : 'Матч запущен';
    } catch { status.textContent = 'Нет связи с кнопкой STOP'; }
  }
  refresh();setInterval(refresh,2000);
})();
