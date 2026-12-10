export default function ({parentElement, data, setTriggerValue}) {
  const canvas = parentElement.querySelector('canvas');
  const label = parentElement.querySelector('.coordinates');
  const reset = parentElement.querySelector('button');
  const ctx = canvas.getContext('2d');
  const image = new Image();
  let points = data.points.map(p => [...p]);
  let selected = data.selected || 0;
  let dragging = false;
  let scale = 1, minX = 0, minY = 0;
  const sourceW = data.size[0] - 1, sourceH = data.size[1] - 1;
  let disposed = false;

  function emit() {
    setTriggerValue('selection', {points, selected, revision: data.revision});
  }
  function position(p) {
    return [(p[0]-minX)*sourceW*scale, (p[1]-minY)*sourceH*scale];
  }
  function draw() {
    if (!image.complete || !image.naturalWidth || disposed) return;
    minX = Math.min(0, ...points.map(p => p[0])) - .055;
    minY = Math.min(0, ...points.map(p => p[1])) - .055;
    const maxX = Math.max(1, ...points.map(p => p[0])) + .055;
    const maxY = Math.max(1, ...points.map(p => p[1])) + .055;
    const fullW = (maxX-minX)*sourceW, fullH = (maxY-minY)*sourceH;
    const available = Math.max(180, parentElement.querySelector('.editor').clientWidth);
    scale = Math.min(available/fullW, 540/fullH);
    const width = fullW*scale, height = fullH*scale;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(width*dpr); canvas.height = Math.round(height*dpr);
    canvas.style.width = width+'px'; canvas.style.height = height+'px';
    ctx.setTransform(dpr,0,0,dpr,0,0);
    ctx.fillStyle = '#edf0f5'; ctx.fillRect(0,0,width,height);
    ctx.drawImage(image,-minX*sourceW*scale,-minY*sourceH*scale,sourceW*scale,sourceH*scale);
    ctx.beginPath(); ctx.rect(0,0,width,height);
    points.forEach((p,i) => {const [x,y]=position(p); i ? ctx.lineTo(x,y) : ctx.moveTo(x,y);});
    ctx.closePath(); ctx.fillStyle='rgba(24,33,50,.26)'; ctx.fill('evenodd');
    ctx.beginPath(); points.forEach((p,i) => {const [x,y]=position(p); i ? ctx.lineTo(x,y) : ctx.moveTo(x,y);});
    ctx.closePath(); ctx.strokeStyle='#7c3aed'; ctx.lineWidth=2.5; ctx.stroke();
    points.forEach((p,i) => {
      const [x,y]=position(p);
      ctx.beginPath(); ctx.arc(x,y,i===selected?10:8,0,Math.PI*2);
      ctx.fillStyle=i===selected?'#7c3aed':'white'; ctx.fill();
      ctx.strokeStyle='#7c3aed'; ctx.lineWidth=2; ctx.stroke();
      ctx.font="600 12px 'Segoe UI',sans-serif"; ctx.textAlign='center'; ctx.textBaseline='middle';
      ctx.fillStyle=i===selected?'white':'#6d28d9'; ctx.fillText(String(i+1),x,y+.5);
    });
    label.textContent=`Góc ${selected+1}: x ${Math.round(points[selected][0]*sourceW)}, y ${Math.round(points[selected][1]*sourceH)}`;
  }
  function eventPosition(e) {
    const rect=canvas.getBoundingClientRect();
    return [e.clientX-rect.left,e.clientY-rect.top];
  }
  canvas.onpointerdown=e => {
    const [mx,my]=eventPosition(e);
    const distances=points.map(p => {const [x,y]=position(p); return Math.hypot(x-mx,y-my);});
    const nearest=distances.indexOf(Math.min(...distances));
    if (distances[nearest]>30) return;
    selected=nearest; dragging=true; canvas.setPointerCapture(e.pointerId); canvas.focus(); draw();
  };
  canvas.onpointermove=e => {
    if (!dragging) return;
    const [x,y]=eventPosition(e);
    points[selected]=[Math.max(-.2,Math.min(1.2,x/(scale*sourceW)+minX)),
                      Math.max(-.2,Math.min(1.2,y/(scale*sourceH)+minY))];
    draw();
  };
  canvas.onpointerup=e => {
    if (!dragging) return;
    dragging=false; if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    emit();
  };
  canvas.onpointercancel=() => {dragging=false;};
  canvas.onkeydown=e => {
    const steps={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};
    if (e.key==='Tab' && !e.shiftKey && selected<3) {e.preventDefault();selected++;draw();return;}
    if (!steps[e.key]) return;
    e.preventDefault(); const n=e.shiftKey?10:1, [dx,dy]=steps[e.key];
    points[selected]=[Math.max(-.2,Math.min(1.2,points[selected][0]+dx*n/sourceW)),
                      Math.max(-.2,Math.min(1.2,points[selected][1]+dy*n/sourceH))];
    draw(); emit();
  };
  reset.onclick=() => {selected=(selected+1)%4;canvas.focus();draw();};
  image.onload=() => {draw(); if(data.focus) canvas.focus();};
  image.src=data.image;
  const observer=new ResizeObserver(draw); observer.observe(parentElement.querySelector('.editor'));
  return () => {disposed=true; observer.disconnect(); image.onload=null;};
}
