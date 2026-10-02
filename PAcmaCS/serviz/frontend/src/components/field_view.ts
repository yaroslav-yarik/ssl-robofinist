// Pure viewport/geometry guards used by the actual field component.
export function safeViewport(width: number, height: number, scale: number, x: number, y: number) {
  if (![width,height,scale,x,y].every(Number.isFinite) || width<=0 || height<=0) return {scale:.9,x:0,y:0};
  scale=Math.max(.3,Math.min(10,scale));
  const visibleX=Math.min(80,width/3),visibleY=Math.min(80,height/3);
  return {scale,x:Math.max(visibleX-width*(1+scale)/2,Math.min(width-visibleX-width*(1-scale)/2,x)),
    y:Math.max(visibleY-height*(1+scale)/2,Math.min(height-visibleY-height*(1-scale)/2,y))};
}
export function safeGeometry(data: any, previous: any) {
  if (!data || !Number.isFinite(data.length) || !Number.isFinite(data.width) || data.length<=0 || data.width<=0) return null;
  const next={...previous,width:data.length,height:data.width};
  for (const key of ['goalWidth','goalDepth','penaltyAreaWidth','penaltyAreaDepth','centerCircleRadius','borderSize']) {
    if (Number.isFinite(data[key]) && data[key]>=0) next[key]=data[key];
  }
  for (const key of ['leftGoalColor','rightGoalColor']) if (typeof data[key]==='string') next[key]=data[key];
  return next;
}

export function containsField(config: any): boolean {
  if (!config || typeof config!=='object') return false;
  return config.componentType==='Field' || containsField(config.root) || (Array.isArray(config.content) && config.content.some(containsField));
}
