// Medições visuais de elementos renderizados em Chromium. Não substitui a revisão manual.
export function inspect(){
  const visible=e=>e.getClientRects().length>0 && getComputedStyle(e).visibility!=='hidden'
  const list=q=>[...document.querySelectorAll(q)].filter(visible)
  const summary=q=>[...new Set(list(q).map(e=>getComputedStyle(e).borderTopLeftRadius))].sort()
  const typography=[...new Set(list('body *').filter(e=>e.firstChild?.nodeType===3).map(e=>getComputedStyle(e).fontSize))].sort()
  const svg=list('svg path,svg circle,svg rect,svg line,svg polyline,svg text')
  const styles=svg.map(e=>getComputedStyle(e))
  const result={width:innerWidth,overflow:Math.max(0,document.documentElement.scrollWidth-innerWidth),typography,
    radii:summary('button'), controls:list('button').length,svgElements:svg.length,
    svgWidths:[...new Set(styles.filter(s=>s.stroke!=='none').map(s=>s.strokeWidth))].sort(),
    svgPaint:[...new Set(styles.flatMap(s=>[s.fill,s.stroke]).filter(s=>s!=='none'))].sort(),
    shadows:list('main *').filter(e=>getComputedStyle(e).boxShadow!=='none').length,
    pairs:[],failures:[],skipped:0}
  const ctx=document.createElement('canvas').getContext('2d',{willReadFrequently:true})
  function rgb(c){
    ctx.clearRect(0,0,1,1);ctx.fillStyle=c;ctx.fillRect(0,0,1,1)
    return [...ctx.getImageData(0,0,1,1).data]
  }
  function lum(v){return v.slice(0,3).map(x=>x/255).reduce((n,x,i)=>n+[.2126,.7152,.0722][i]*(x<=.04045?x/12.92:((x+.055)/1.055)**2.4),0)}
  const toHex=c=>'#'+c.slice(0,3).map(v=>v.toString(16).padStart(2,'0')).join('')
  function check(el,paint,limit,kind){
    const fg=rgb(paint)
    let bg
    for(let a=el;a;a=a.parentElement){
      const css=getComputedStyle(a)
      if(css.backgroundImage!=='none'||+css.opacity!==1){result.skipped++;return}
      bg=rgb(css.backgroundColor)
      if(bg[3])break
    }
    if(fg[3]!==255||bg[3]!==255){result.skipped++;return}
    const f=lum(fg), b=lum(bg), ratio=(Math.max(f,b)+.05)/(Math.min(f,b)+.05)
    const row=[kind,toHex(fg),toHex(bg),+ratio.toFixed(2),limit]
    if(!result.pairs.some(r=>r.join()===row.join()))result.pairs.push(row)
    if(ratio<limit)result.failures.push([...row,el.tagName,el.matches('svg')?el.getAttribute('class')?.slice(0,55):el.textContent.trim().slice(0,55)])
  }
  for(const e of list('body *')){
    if(![...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())||e.matches('script,style,option'))continue
    let s=getComputedStyle(e)
    check(e,e.matches('svg text')?s.fill:s.color,parseFloat(s.fontSize)>=24||parseFloat(s.fontSize)>=18.67&&+s.fontWeight>=700?3:4.5,'text')
  }
  for(const e of list('.graph path:not([stroke-dasharray="4 4"]),.graph circle,.gauge circle+circle,svg.lucide')){
    check(e,getComputedStyle(e).stroke,3,'graphic')
  }
  return result
}
