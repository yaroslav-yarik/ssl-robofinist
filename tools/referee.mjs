// Local official GameController UI API. No external endpoints.
const type = (process.argv[2] || 'status').toUpperCase();
const team = (process.argv[3] || 'UNKNOWN').toUpperCase();
const commands = ['HALT','STOP','FORCE_START','NORMAL_START','KICKOFF','DIRECT','PENALTY','TIMEOUT'];
if (type !== 'STATUS' && (!commands.includes(type) || !['BLUE','YELLOW','UNKNOWN'].includes(team))) {
  console.error('Usage: node tools/referee.mjs status|HALT|STOP|FORCE_START|NORMAL_START|KICKOFF|DIRECT|PENALTY|TIMEOUT [BLUE|YELLOW]'); process.exit(2);
}
if (['KICKOFF','DIRECT','PENALTY','TIMEOUT'].includes(type) && team === 'UNKNOWN') { console.error('Choose BLUE or YELLOW'); process.exit(2); }
const ws = new WebSocket('ws://localhost:8081/api/control');
let received = false;
const timer = setTimeout(() => { console.error('No matching GameController response'); ws.close(); process.exitCode=1; }, 3000);
ws.onopen = () => {
  if (type !== 'STATUS') ws.send(JSON.stringify({change:{origin:'local-training',newCommandChange:{command:{type,forTeam:team}}}}));
};
ws.onmessage = event => {
  const data = JSON.parse(event.data);
  if (data.matchState && (type === 'STATUS' || data.matchState.command?.type === type)) {
    received=true; console.log(JSON.stringify(data.matchState,null,2)); clearTimeout(timer); ws.close(1000);
  }
};
ws.onerror = () => { console.error('GameController connection failed'); clearTimeout(timer); process.exitCode=1; };
