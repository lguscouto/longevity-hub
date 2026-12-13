import React,{useState,useRef,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import {Activity, ArrowUpRight, ChevronRight, CloudCheck, Footprints, HeartPulse, Layers, Menu, Moon, MoonStar, Plus, Scale, Sparkles, Sun, X, Droplets, ClipboardList, Gauge, Table2, ChartLine, FlaskConical, BookOpen, PanelTop, ScanHeart, Waypoints} from 'lucide-react'
import {Input} from '../../../../../frontend/src/components/ui/Input'
import {Button} from '../../../../../frontend/src/components/ui/Button'
import {IconButton} from '../../../../../frontend/src/components/ui/IconButton'
import {Card} from '../../../../../frontend/src/components/ui/Card'
import {TimeRangeControl} from '../../../../../frontend/src/components/ui/TimeRangeControl'
import {StatusBadge} from '../../../../../frontend/src/components/ui/StatusBadge'

const params = new URLSearchParams(location.search)
const pages = [['painel','Painel',PanelTop],['comparar','Comparar',Layers],['biblioteca','Biblioteca',BookOpen],['marca','Marca',Activity]]
const links = ['Hoje','Saúde','Treinos','Rotina','IA e Copiloto','Perfil']
const days = [41,40,39,38,42,41,40,39,null,42,41,40,39,38]
const signals = [['Sono','7','h',MoonStar,'Duração'],['VFC','38','ms',Activity,'RMSSD'],['FC em repouso','62','bpm',HeartPulse,'Repouso']]
const records = [
  [Footprints,'Passos','7.000','passos','Zepp'],[Scale,'Peso','72,5','kg','Zepp'],
  [Droplets,'SpO₂','98','%','Zepp'],[Activity,'Glicose média','108','mg/dL','CGM'],
  [FlaskConical,'Hemoglobina glicada (HbA1c)','5,2','%','Laudo'],[FlaskConical,'Triglicerídeos','90','mg/dL','Laudo']
]
const help = {
  'Prontidão diária':'Estimativa experimental de 48 em 100, com confiança baixa. O modelo considerou sono, variabilidade da frequência cardíaca (VFC) e frequência cardíaca de repouso. Os três sinais foram elegíveis. A VFC noturna é o fator de atenção. Sem base comparável para ontem. A nota não é um diagnóstico.',
  'Sono':'Duração de 420 minutos em 28/11. As fases e o tempo acordado não foram registrados nessa noite. A eficiência da noite está indisponível.',
  'VFC':'Variabilidade da frequência cardíaca durante a noite, expressa pelo RMSSD em milissegundos. Último registro em 28/11. A ausência de leitura em 23/11 interrompe a série.',
  'FC em repouso':'Frequência cardíaca de repouso de 62 batimentos por minuto em 28/11. Registro da Zepp.',
  'Pressão arterial':'Sem medição para 28 de novembro. O painel preserva a lacuna até que haja uma medição real.',
  'Disposição':'Não há check-in para 28 de novembro. A ausência de resposta não recebe pontuação.',
  'Fontes do dia':'Dados de demonstração em 28/11/2026. Os sinais são da Zepp, a glicose média é do resumo de CGM e os dois exames são de laudo. Última sincronização simulada às 10h.',
  'Treinos':'Sem registros de treino nesta semana da demonstração. A carga do dia está indisponível.',
  'Rotina':'Nenhum check-in registrado nesta semana da demonstração. Sem informação suficiente para avaliar adesão.',
  'IA e Copiloto':'A prévia é local e não envia dados. Uma síntese de IA sem metadados deve informar “Fontes não disponibilizadas”.',
  'Perfil':'Perfil de demonstração. Nenhum dado pessoal ou preferência do aplicativo é alterado.'
}
function Brand({size=36,original=false}){
  return <img className={original?"symbol":"symbol candidate"} width={size} height={size} alt="" src={original?'pulso-anterior.svg':'pulso.svg'}/>
}
function Signature(){return <div className="signature"><Brand/><span>Longevidade <b>Hub</b></span></div>}
function Action({variant='primary',className='',...props}){
  return <Button type="button" variant={variant} className={'action '+variant+' '+className} {...props}/>
}
function Segment({items,value,change,label}){
  return <TimeRangeControl className="switch" label={label} options={items.map(([value,label])=>({value,label}))} value={value} onChange={change}/>
}
function Gauge48(){
  return <div className="gauge"><svg aria-hidden="true" viewBox="0 0 144 144" fill="none">
    <circle cx="72" cy="72" r="63" stroke="var(--track)" strokeWidth="9"/>
    <circle cx="72" cy="72" r="63" stroke="var(--attention)" strokeWidth="9" strokeLinecap="round" pathLength="100" strokeDasharray="48 52" transform="rotate(-90 72 72)"/>
  </svg><div><strong>48</strong><small>de 100</small></div></div>
}
function Trend(){
  const [range,setRange]=useState(14), [table,setTable]=useState(false), [point,setPoint]=useState(13)
  const change=n=>{setRange(n);setPoint(13)}
  const values=days.map((v,i)=>({i,v})).slice(-range)
  const [width,setWidth]=useState(560), ref=useRef(null)
  useEffect(()=>{const ro=new ResizeObserver(([e])=>setWidth(Math.max(200,Math.floor(e.contentRect.width))))
    ro.observe(ref.current);return ()=>ro.disconnect()},[])
  const x=i=>34+(i-14+range)*(width-50)/(range-1),y=v=>16+(44-v)*15
  const label=i=>(i+15)+' nov · '+(days[i]===null?'Sem registro':days[i]+' ms')
  const path=values.map(({i,v},j)=>v===null?'':((j===0||days[i-1]==null)?'M':'L')+x(i)+','+y(v)).join(' ')
  return <Card className="panel trend">
    <div className="row"><h2>VFC noturna</h2><Segment items={[[7,'7 dias'],[14,'14 dias']]} value={range} change={change} label="Janela da VFC"/></div>
    <div className="row readout"><b aria-live="polite">{label(point)}</b><small>RMSSD · Zepp</small></div>
    <div ref={ref}>
    {!table?<svg className="graph" viewBox={'0 0 '+width+' 176'} role="group" aria-label="VFC noturna em milissegundos. Use as setas para percorrer os dias." onMouseLeave={()=>setPoint(13)}>
    {[44,42,40,38,36].map(v=><g key={v}><text x="0" y={y(v)+4}>{v}</text><path d={'M30 '+y(v)+'H'+(width-8)} stroke="var(--line)" strokeDasharray="4 4"/></g>)}
    <path stroke="var(--observed)" strokeLinejoin="round" strokeWidth="2.5" fill="none" d={path}/>
    {values.map(({i,v},j)=><g key={i}>
      {(j===0||j===range-1||((j% (width<410?4:2))===0&&j<range-2))&&<text x={x(i)} textAnchor="middle" y="164">{i+15}</text>}
      {v!==null&&<circle cx={x(i)} cy={y(v)} r={point===i?5.5:3.5} fill={point===i?'var(--observed)':'var(--panel)'} stroke="var(--observed)" strokeWidth="2"/>}
      {point===i&&<path d={'M'+x(i)+' 6V143'} stroke="var(--observed)" strokeDasharray="3 5"/>}
    </g>)}
    <rect role="slider" aria-label="Dia de novembro" aria-valuenow={point+15} aria-valuemin={29-range} aria-valuemax={28} aria-valuetext={label(point)} tabIndex={0} width={width} height={173} fill="transparent"
      onKeyDown={e=>{const n=({ArrowLeft:point-1,ArrowDown:point-1,ArrowUp:point+1,ArrowRight:point+1,Home:14-range,End:13})[e.key];if(n!=null){e.preventDefault();setPoint(Math.max(14-range,Math.min(n,13)))}}}
      onPointerMove={e=>setPoint(Math.max(14-range,Math.min(13,Math.round((e.clientX-e.currentTarget.getBoundingClientRect().left-34)*(range-1)/(width-50))+14-range)))}
      onPointerDown={e=>setPoint(Math.max(14-range,Math.min(13,Math.round((e.clientX-e.currentTarget.getBoundingClientRect().left-34)*(range-1)/(width-50))+14-range)))} />
    </svg>:<table><caption>Novembro de 2026</caption><thead><tr><th>Dia</th><th>VFC</th></tr></thead><tbody>{values.map(({i,v})=><tr key={i}><td>{i+15}/11</td><td>{v===null?'Sem registro':v+' ms'}</td></tr>)}</tbody></table>}</div>
    <div className="row chartfoot"><small>{range-1} de {range} noites · sem dado em 23/11</small><Action variant="ghost" onClick={()=>setTable(!table)} leftIcon={table?ChartLine:Table2}>{table?'Gráfico':'Tabela'}</Action></div>
  </Card>
}
function Records({all=false}){
  const [more,setMore]=useState(all)
  return <Card className="panel records">
    <div className="row"><h2>Registros do dia</h2>{!all&&<Action variant="ghost" aria-expanded={more} onClick={()=>setMore(!more)}>{more?'Mostrar menos':'Ver todos (6)'}</Action>}</div>
    {records.slice(0,more?6:3).map(([Icon,name,v,unit,source])=><div className="record" key={name}><Icon/><span>{name}</span><small>{source}</small><strong>{v} <small>{unit}</small></strong></div>)}
  </Card>
}
function Today({open,toggle,dark}){
  return <>
    <header><div className="wrap bar"><IconButton className="mobile" aria-label="Menu" icon={Menu} onClick={()=>open('Menu')}/><Signature/>
    <nav>{links.map(l=><button aria-current={l==='Hoje'?'page':undefined} key={l} onClick={()=>l==='Hoje'?window.scrollTo(0,0):open(l)}>{l}</button>)}</nav>
    <div className="tools"><IconButton aria-label={dark?'Tema claro':'Tema escuro'} icon={dark?Sun:Moon} onClick={toggle}/><Action aria-label="Registrar medição" onClick={()=>open('Registrar medição')} leftIcon={Plus}>Registrar</Action></div></div></header>
    <main className="wrap">
    <div className="heading row"><div><h1>Hoje</h1><p>Sábado, 28 de novembro de 2026</p></div>
    <button className="sync" onClick={()=>open('Fontes do dia')} aria-label="Fontes do dia, sincronizado às 10h"><CloudCheck/><span>Sincronizado às 10h</span><ChevronRight/></button></div>
    <div className="grid">
    <Card className="panel readiness">
      <div className="summary"><Gauge48/><div><div className="eyebrow">Prontidão diária</div><h2>Baixa</h2><p>Confiança baixa <span>·</span> 3 de 3 sinais</p></div></div>
      <div className="detail"><span>VFC noturna abaixo da referência pessoal.</span><Action variant="ghost" rightIcon={ArrowUpRight} onClick={()=>open('Prontidão diária')}>Entender</Action></div>
    </Card>
    <Card className="panel signs"><div className="row"><h2>Sinais de hoje</h2><small>Zepp</small></div>
      <div className="three">{signals.map(([title,v,u,Icon,sub])=><button onClick={()=>open(title)} key={title}><Icon/><span>{title==='FC em repouso'?'FC':title}</span><b>{v} <small>{u}</small></b><small>{sub}</small></button>)}</div>
    </Card>
    <Trend/>
    <Card className="panel pending"><div className="row"><h2>O que conferir</h2><small>2 itens</small></div>
    {[[Gauge,'Pressão arterial','Sem medição para hoje'],[ClipboardList,'Disposição','Check-in ainda não registrado']].map(([Icon,name,desc])=><button className="pendingItem" key={name} onClick={()=>open(name)}><Icon/><span><b>{name}</b><small>{desc}</small></span><ChevronRight/></button>)}
    <p className="hint">Os campos sem registro ficam fora do resumo de medições.</p></Card>
    <Records/>
    </div>
    <footer>Proposta C · Dados sintéticos · Estimativa experimental para acompanhamento pessoal.</footer></main>
  </>
}

function Library({open}){
  const [query,setQuery]=useState('')
  const entries = [[Activity,'observed','Observado','VFC · 38 ms'],[Waypoints,'derived','Derivado','Média do CGM · 108 mg/dL'],[ScanHeart,'model','Modelo','Prontidão · 48/100'],[Sparkles,'inference','Inferência de IA','Fontes não disponibilizadas'],[BookOpen,'reference','Referência','Referência pessoal']]
  const plain=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
  const filtered=entries.filter(([, ,t,v])=>plain(t+' '+v).includes(plain(query.trim())))

  return <main className="wrap catalog"><h1>Biblioteca visual</h1><p>Componentes do Hub com os tokens da proposta C.</p>
  <div className="grid">
  <Card className="panel"><h2>Ações e estados</h2><div className="samples">
   {['primary','secondary','outline','ghost','destructive'].map((v,i)=><Action key={v} variant={v} onClick={()=>open('Variante '+v)}>{['Registrar','Cancelar','Editar','Detalhes','Remover'][i]}</Action>)}
   <Action disabled>Indisponível</Action><Action loading loadingText="Salvando…">Salvar</Action></div>
   <div className="samples">{['success','warning','error','neutral'].map((variant,i)=><StatusBadge key={variant} className={'badge '+variant} variant={variant}>{['Favorável','Atenção','Alerta','Indisponível'][i]}</StatusBadge>)}</div>
   
   <Action variant="outline" onClick={()=>open('Registrar medição')}>Abrir diálogo</Action></Card>
  <Card className="panel"><h2>Origem da informação</h2>
  <label>Filtrar por tipo ou indicador<Input type="search" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Ex.: VFC"/></label>
  {!filtered.length&&<p role="status">Nenhum indicador encontrado.</p>}
  {filtered.map(([I,kind,t,v])=><div key={kind} className="kind" style={{color:'var(--'+kind+')'}}><I/><b>{t}</b><span>{v}</span></div>)}</Card>
  <Card className="panel"><h2>Tipografia</h2><h1>Hoje</h1><h2>Plus Jakarta Sans Variable</h2><p>Consulte as medições do dia.</p><p className="mono">JetBrains Mono · 38 ms · 62 bpm</p><small>32 / 20 / 16 / 14 / 12 px · números tabulares</small></Card>
  <Card className="panel"><h2>Forma e espaço</h2><div className="samples">{[8,12,16].map((v,i)=><div key={v} className="shape" style={{borderRadius:v}}>{['Selo','Controle','Painel'][i]}<br/>{v} px</div>)}</div><p>Espaçamento de 4, 8, 12, 16, 24, 32 e 48 px.</p><small>Painéis no plano da página. Sombra reservada ao diálogo.</small></Card>
  <Trend/><Card className="panel"><h2>Cores da interface</h2>
  {['canvas','panel','text','secondary','primary','line','success','attention','danger','missing'].map((t,i)=><div key={t} className="swatch"><i style={{background:'var(--'+t+')'}}/>{['Fundo','Painel','Texto','Texto secundário','Ação','Divisor','Favorável','Atenção','Alerta','Indisponível'][i]}<code>{getComputedStyle(document.documentElement).getPropertyValue('--'+t).trim()}</code></div>)}</Card>
  </div></main>
}
function Marks(){return <main className="wrap catalog"><h1>Assinatura e símbolo</h1><p>Mesmo pulso, desenho simplificado para tamanhos reduzidos.</p>
  <div className="grid">{['light','dark'].map(t=><Card className="panel brandcard" data-theme={t} key={t}><h2>{t==='light'?'Tema claro':'Tema escuro'}</h2><Signature/>
    {['Atual','Proposta C'].map(l=><div className="proof" key={l}><b>{l}</b>{[16,32,64].map(n=><figure key={n}><Brand size={n} original={l==='Atual'}/><figcaption>{n} px</figcaption></figure>)}</div>)}
  </Card>)}</div><p>Em 16 px, o traço proposto ocupa 1,25 px. A cor da assinatura permanece independente dos estados de saúde.</p></main>}
function Compare({dark}){
 const [w,setW]=useState(1280), [sync,setSync]=useState(true)
 const theme=dark?'dark':'light'
 function align(e){if(!sync)return;const a=e.currentTarget,b=a.parentElement.parentElement.querySelectorAll('.pane')[1-Number(a.dataset.index)]
 if(b&&a.matches(':hover,:focus-within')) b.scrollTop=(a.scrollTop/Math.max(1,a.scrollHeight-a.clientHeight))*(b.scrollHeight-b.clientHeight)}
 return <main className="wrap catalog comparison"><h1>Antes e depois</h1><div className="row"><Segment label="Largura" value={w} change={setW} items={[[1280,'Desktop'],[375,'Celular']]}/><label><input type="checkbox" checked={sync} onChange={e=>setSync(e.target.checked)}/> Vincular rolagem</label></div>
 <p>Mesmo dia simulado. A proposta mostra um recorte da tela inicial. Abra a imagem para inspecionar em tamanho real.</p>
 <div className="compare">{['Fase 01 · Hub 3.0','Fase 02 · Proposta C'].map((t,i)=>{const src=(i?'capturas/painel-':'../01/depois/hub3-')+w+'-'+theme+'.png';return <Card key={src} className="panel"><div className="row"><b>{t}</b><a target="_blank" rel="noreferrer" href={src}>Ampliar</a></div><div className="pane" tabIndex={0} data-index={i} onScroll={align}><img alt={t} width={w} src={src}/></div></Card>})}</div></main>
}
function Pop({title,open}){
  const ref=useRef(null)
  React.useLayoutEffect(()=>{const d=ref.current;d.showModal();return ()=>d.close()},[])
  return <dialog ref={ref} onCancel={()=>open('')} aria-labelledby="dialog-title">
    <div className="row"><h2 id="dialog-title">{title}</h2><IconButton icon={X} aria-label="Fechar" onClick={()=>open('')}/></div>
    {title==='Menu'?links.map(l=><button className="menuitem" key={l} onClick={()=>open(l==='Hoje'?'':l)}>{l}<ChevronRight/></button>):
      title==='Saúde'?<Records all/>:title==='Registrar medição'?<><p>Prévia local com valores sintéticos. Nenhum dado será salvo.</p>
      <label>Indicador<select><option>Peso</option><option>Pressão arterial</option><option>Frequência cardíaca</option></select></label>
      <p>O registro real continua disponível no aplicativo.</p></>:<p>{help[title]||'Amostra de botão do componente Button. Nenhuma alteração foi realizada.'}</p>}
    <Action variant="outline" onClick={()=>open('')}>Voltar</Action>
  </dialog>
}
function App(){
 const [page,setPage]=useState(pages.find(([k])=>k===params.get('vista'))?.[0]||'painel')
 const [dark,setDark]=useState(params.get('tema')==='dark'), [dialog,open]=useState('')
 const toggle=()=>setDark(!dark)
 document.documentElement.dataset.theme=dark?'dark':'light'
 return <>
 {params.get('limpo')!=='1'&&<div className="studio"><div className="wrap"><b>Proposta C <span>· Dados sintéticos</span></b>
 <div className="studioNav">{pages.map(([k,t,I])=><button key={k} aria-pressed={k===page} onClick={()=>{setPage(k);window.scrollTo(0,0)}}><I/>{t}</button>)}</div>
 <IconButton icon={dark?Sun:Moon} aria-label={dark?'Visualizar tema claro':'Visualizar tema escuro'} onClick={toggle}/></div></div>}
 {page==='painel'?<Today open={open} dark={dark} toggle={toggle}/>:page==='biblioteca'?<Library open={open}/>:page==='marca'?<Marks/>:<Compare dark={dark}/>}
 {dialog&&<Pop key={dialog} title={dialog} open={open}/>}</>
}
createRoot(document.getElementById('root')).render(<App/>)
