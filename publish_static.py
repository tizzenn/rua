#!/usr/bin/env python3
"""Genera un sitio ESTÁTICO (carpeta site/) desde la base de datos: sin servidor.
Uso: python publish_static.py [carpeta]      (RUA_BASE_URL = URL pública, para el RSS)"""
import html, json, sys
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
import core, geo, relevance

DESC_MAX = 600

INDEX = r"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rúa — agenda</title>
<link rel="alternate" type="application/rss+xml" title="Rúa — destacados" href="feed.xml">
<style>
:root{--bg:#fff;--fg:#1b1d22;--mut:#5d6470;--card:#f4f5f7;--acc:#0a7d4d;--warn:#b3361f}
@media(prefers-color-scheme:dark){:root{--bg:#14161b;--fg:#eceef2;--mut:#9aa1ad;--card:#1e2128;--acc:#5ee0a0;--warn:#ff8a70}}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.45 system-ui,sans-serif}
main{max-width:760px;margin:0 auto;padding:16px}
h1{margin:.2em 0}h2{margin:1.4em 0 .4em;font-size:1.05em;color:var(--acc);text-transform:uppercase;letter-spacing:.06em}
.bar{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}.bar input,.bar select{flex:1;min-width:140px;padding:9px;border-radius:8px;border:1px solid var(--mut);background:var(--card);color:var(--fg);font:inherit}
.card{background:var(--card);border-radius:12px;padding:12px 14px;margin:10px 0}.card h3{margin:0 0 2px;font-size:1.1em}
.meta{color:var(--mut);font-size:.9em}.tag{display:inline-block;font-size:.72em;font-weight:700;border:1px solid var(--mut);border-radius:99px;padding:1px 8px;margin-right:6px;color:var(--mut)}
.tag.warn{border-color:var(--warn);color:var(--warn)}.links a{margin-right:12px;color:var(--acc)}.foot{color:var(--mut);font-size:.85em;margin-top:24px}
.card.cancelled h3{text-decoration:line-through;opacity:.65}.card.out{opacity:.55}
.tag.t-followed{border-color:var(--acc);color:var(--acc)}.why{color:var(--mut);font-size:.85em;margin-top:2px}
#reachBox label{display:inline-flex;gap:4px;align-items:center;margin:4px 12px 4px 0}#reachBox input[type=range]{width:min(320px,100%)}
details{margin:8px 0}summary{cursor:pointer;color:var(--acc);font-weight:600}.row{display:flex;gap:8px;align-items:center;margin:4px 0}.row button{font:inherit;padding:4px 10px;border-radius:8px;border:1px solid var(--mut);background:var(--card);color:var(--fg);cursor:pointer}
</style></head><body><main>
<h1 id="title">Rúa</h1><div class="meta" id="sub"></div>
<div class="meta" id="example" hidden></div>
<div class="bar"><input id="q" type="search" placeholder="Buscar…"><select id="mun"><option value="">Todos los municipios</option></select><select id="cat"><option value="">Todas las categorías</option></select></div>
<details id="reach" hidden><summary>Hasta dónde voy</summary><div id="reachBox"></div></details>
<details id="mine"><summary>Mis intereses</summary><div id="mineBox"></div></details>
<div id="list"></div><p class="foot" id="foot"></p>
<script>
"use strict";
const $=id=>document.getElementById(id);
const el=(t,x,c)=>{const n=document.createElement(t);if(x!=null)n.textContent=x;if(c)n.className=c;return n;};
const fmt=a=>{const d=new Date(a);if(isNaN(d))return a.slice(0,10);const day=d.toLocaleDateString("es-ES",{weekday:"short",day:"numeric",month:"short",year:"numeric",timeZone:"Europe/Madrid"});
 return /T00:00:00$/.test(a)?day:day+" · "+d.toLocaleTimeString("es-ES",{hour:"2-digit",minute:"2-digit",timeZone:"Europe/Madrid"});};
const safe=u=>/^https?:\/\//.test(u||"")?u:null;
function card(a,names,info){info=info||{};const c=el("div",null,"card"+(a.status==="cancelled"?" cancelled":"")+(info.out?" out":""));
 c.append(el("h3",a.title));
 c.append(el("div",[fmt(a.starts_at),a.municipality,a.venue,info.km!=null?Math.round(info.km)+" km":null].filter(Boolean).join(" · "),"meta"));
 const tags=el("div");
 if(a.tier)tags.append(el("span",{followed:"SIGUES",affine:"PARA TI",discover:"DESCUBRIR"}[a.tier],"tag t-"+a.tier));
 if(info.out)tags.append(el("span","FUERA DE ALCANCE","tag warn"));
 if(a.status==="cancelled")tags.append(el("span","CANCELADO","tag warn"));
 if(a.status==="postponed")tags.append(el("span","APLAZADO","tag warn"));
 if(a.verification==="unverified")tags.append(el("span","SIN VERIFICAR","tag"));
 (a.category_ids||[]).forEach(id=>tags.append(el("span",names[id]||id,"tag")));
 c.append(tags);
 if(a.why&&a.why.length)c.append(el("div",a.why.join(" · "),"why"));
 const links=el("div",null,"links");
 [[safe(a.source_url),"Fuente"],[safe(a.ticket_url),"Entradas"]].forEach(([u,t])=>{if(u){const l=el("a",t);l.href=u;l.rel="noopener noreferrer";l.target="_blank";links.append(l);}});
 c.append(links);return c;}
(async()=>{
 const [data,prof,cats]=await Promise.all(["activities.json","profile.json","categories.json"].map(f=>fetch(f).then(r=>r.json())));
 const names={};(cats.categories||cats).forEach(c=>names[c.id]=c.name);
 $("title").textContent=prof.name||"Rúa";
 $("sub").textContent=data.count+" actividades · actualizado "+new Date(data.generated_at).toLocaleString("es-ES",{timeZone:"Europe/Madrid"});
 const acts=data.activities;
 const R=prof.reach||null;                       // alcance personal: lo define profile.json › reach
 const RK="rua.reach.v1";
 const loadR=()=>{try{return JSON.parse(localStorage.getItem(RK)||"{}");}catch(_){return {};}};
 const saveR=()=>{try{localStorage.setItem(RK,JSON.stringify(rs));}catch(_){}};
 let rs=Object.assign({mode:R?R.mode:null,manual:1,far:false,tiers:{followed:true,affine:true,discover:true,other:true}},loadR());
 if(R&&!(rs.mode in R.modes))rs.mode=R.mode;
 const factor=()=>R?R.season_factor*R.modes[rs.mode]*rs.manual:1;
 const activeAnchor=an=>!an.modes.length||an.modes.includes(rs.mode);
 const nearest=a=>{if(!R||!a.dist)return null;let b=null;for(const an of R.anchors){if(!activeAnchor(an))continue;const d=a.dist[an.name];if(d!=null&&(b===null||d<b))b=d;}return b;};
 const inReach=a=>{if(!R)return true;if(!a.dist)return a.tier==="followed";const f=factor();
  for(const an of R.anchors){if(!activeAnchor(an))continue;const d=a.dist[an.name];if(d==null)continue;
   const allowed=a.tier==="followed"?R.tiers.followed:an.km*(R.tiers[a.tier||"affine"]??1)*f;if(d<=allowed)return true;}return false;};
 [...new Set(acts.map(a=>a.municipality))].sort().forEach(m=>{const o=el("option",m);o.value=m;$("mun").append(o);});
 [...new Set(acts.flatMap(a=>a.category_ids||[]))].sort().forEach(id=>{const o=el("option",names[id]||id);o.value=id;$("cat").append(o);});
 const KEY="rua.interests.v1";
 const load=()=>{try{return JSON.parse(localStorage.getItem(KEY)||"null");}catch(_){return null;}};
 const save=v=>{try{if(v===null)localStorage.removeItem(KEY);else localStorage.setItem(KEY,JSON.stringify(v));}catch(_){}};
 let mine=load();   // null = perfil de la agenda; lista = elección propia (vacía = sin destacados)
 const isHi=a=>mine===null?!!a.highlight:(mine.length>0&&(a.category_ids||[]).some(c=>mine.includes(c)));
 const hiOn=()=>mine===null?!!(prof.highlight&&prof.highlight.length):mine.length>0;
 if(prof.example){const e=$("example");e.hidden=false;e.textContent="Perfil de ejemplo ("+(prof.name||"ejemplo")+"). Cámbialo en «Mis intereses»: es solo una sugerencia.";}
 function drawMine(){const box=$("mineBox");box.replaceChildren();
  const ids=[...new Set(acts.flatMap(a=>a.category_ids||[]))].sort((a,b)=>(names[a]||a).localeCompare(names[b]||b));
  const current=mine===null?(prof.highlight||[]):mine;
  ids.forEach(id=>{const lab=el("label",null,"row");const cb=document.createElement("input");cb.type="checkbox";cb.checked=current.includes(id);
   cb.addEventListener("change",()=>{const set=new Set(mine===null?(prof.highlight||[]):mine);cb.checked?set.add(id):set.delete(id);mine=[...set];save(mine);drawMine();draw();});
   lab.append(cb,el("span",names[id]||id));box.append(lab);});
  const r=el("div",null,"row");
  const reset=el("button","Usar el perfil de la agenda");reset.addEventListener("click",()=>{mine=null;save(null);drawMine();draw();});
  const none=el("button","Sin destacados");none.addEventListener("click",()=>{mine=[];save(mine);drawMine();draw();});
  r.append(reset,none);box.append(r);}
 function drawReach(){const box=$("reachBox");box.replaceChildren();if(!R)return;
  const row=(...n)=>{const r=el("div",null,"row");r.append(...n);box.append(r);return r;};
  const sel=document.createElement("select");Object.keys(R.modes).forEach(k=>{const o=el("option",k+" (×"+R.modes[k]+")");o.value=k;o.selected=k===rs.mode;sel.append(o);});
  sel.addEventListener("change",()=>{rs.mode=sel.value;saveR();drawReach();draw();});row(el("span","Modo:"),sel);
  const rg=document.createElement("input");rg.type="range";rg.min="0.3";rg.max="3";rg.step="0.1";rg.value=String(rs.manual);
  const lab=el("span","×"+rs.manual.toFixed(1));rg.addEventListener("input",()=>{rs.manual=parseFloat(rg.value);lab.textContent="×"+rs.manual.toFixed(1);saveR();draw();summary.textContent=sumTxt();});
  row(el("span","Ajuste:"),rg,lab);
  const sumTxt=()=>"Factor actual ×"+factor().toFixed(2)+" (época ×"+R.season_factor+" · modo ×"+R.modes[rs.mode]+" · ajuste ×"+rs.manual.toFixed(1)+"). Anclas: "+R.anchors.filter(activeAnchor).map(a=>a.name+" "+Math.round(a.km)+" km").join(", ")+".";
  const summary=el("div",sumTxt(),"meta");box.append(summary);
  const r2=el("div",null,"row");[["followed","Sigues"],["affine","Para ti"],["discover","Descubrir"],["other","Resto"]].forEach(([k,t])=>{
   if(k==="other"&&prof.show_others===false)return;const l=el("label");const cb=document.createElement("input");cb.type="checkbox";cb.checked=rs.tiers[k]!==false;
   cb.addEventListener("change",()=>{rs.tiers[k]=cb.checked;saveR();draw();});l.append(cb,el("span",t));r2.append(l);});
  const lf=el("label");const cf=document.createElement("input");cf.type="checkbox";cf.checked=rs.far;cf.addEventListener("change",()=>{rs.far=cf.checked;saveR();draw();});lf.append(cf,el("span","Mostrar también lo que queda fuera de alcance"));r2.append(lf);box.append(r2);}
 function drawReachList(ok){const box=$("list");box.replaceChildren();
  const keyOf=a=>a.tier||"other";const shown=acts.filter(a=>ok(a)&&rs.tiers[keyOf(a)]!==false&&(rs.far||inReach(a)));
  const groups=[["followed","Artistas que sigues"],["affine","Para ti"],["discover","Por descubrir"],["other","Resto de la agenda"]];
  groups.forEach(([k,label])=>{const items=shown.filter(a=>keyOf(a)===k);if(!items.length)return;box.append(el("h2",label+" ("+items.length+")"));
   items.forEach(a=>box.append(card(a,names,{km:nearest(a),out:!inReach(a)})));});
  if(!box.children.length)box.append(el("p","Nada dentro de tu alcance con estos filtros. Prueba el modo «escapada» o amplía el ajuste.","meta"));}
 function draw(){const q=$("q").value.trim().toLowerCase(),m=$("mun").value,c=$("cat").value;
  const ok=a=>(!m||a.municipality===m)&&(!c||(a.category_ids||[]).includes(c))&&(!q||(a.title+" "+(a.venue||"")+" "+(a.description||"")).toLowerCase().includes(q));
  if(R)return drawReachList(ok);
  const list=acts.filter(ok),hi=hiOn();const box=$("list");box.replaceChildren();
  const section=(label,items)=>{if(!items.length)return;if(label)box.append(el("h2",label));items.forEach(a=>box.append(card(a,names)));};
  if(hi){section("Destacado",list.filter(isHi));if(prof.show_others!==false)section("Resto de la agenda",list.filter(a=>!isHi(a)));}
  else section("",list);
  if(!box.children.length)box.append(el("p","Nada que mostrar con estos filtros.","meta"));}
 if(R){$("reach").hidden=false;$("mine").hidden=true;}
 ["q","mun","cat"].forEach(id=>$(id).addEventListener("input",draw));drawMine();drawReach();draw();
 $("foot").textContent="Datos de fuentes públicas; comprueba siempre la fuente antes de ir. ";
})().catch(()=>{$("list").textContent="No se pudieron cargar los datos.";});
</script></main></body></html>
"""


def _rfc822(iso):
    try:
        d = datetime.fromisoformat(iso)
        if d.tzinfo is None: d = d.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        d = datetime.now(timezone.utc)
    return format_datetime(d)


def rss(activities, base_url, profile):
    """Feed de lo DESTACADO por el perfil (o de todo si no hay perfil), lo más nuevo primero."""
    items = [a for a in activities if a["highlight"]] if (profile["highlight"] or profile.get("reach")) else list(activities)
    items.sort(key=lambda a: (a.get("created_at") or "", a["id"]), reverse=True)
    out = []
    for a in items[:60]:
        prefix = {"cancelled": "[CANCELADO] ", "postponed": "[APLAZADO] "}.get(a["status"], "")
        desc = f'{a["municipality"]} · {a["starts_at"][:10]}' + (f' · {a["venue"]}' if a.get("venue") else "") + \
               (" · sin verificar" if a.get("verification") == "unverified" else "")
        link = a.get("source_url") if str(a.get("source_url", "")).startswith("https://") else base_url + "/"
        out.append(f"<item><title>{html.escape(prefix + a['title'])}</title><description>{html.escape(desc)}</description>"
                   f"<link>{html.escape(link)}</link><guid isPermaLink=\"false\">urn:rua:activity:{html.escape(a['fingerprint'])}:{a['status']}</guid>"
                   f"<pubDate>{_rfc822(a.get('created_at'))}</pubDate></item>")
    title = html.escape(profile["name"] or "Rúa — agenda")
    return ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f"<title>{title}</title><link>{html.escape(base_url)}/</link>"
            f'<atom:link href="{html.escape(base_url)}/feed.xml" rel="self" type="application/rss+xml"/>'
            f"<description>Novedades de la agenda</description><language>es</language>{''.join(out)}</channel></rss>")


def build(out_dir="site"):
    core.init_db()
    out = Path(out_dir)
    (out / "api").mkdir(parents=True, exist_ok=True)
    base_url = core.BASE_URL.rstrip("/")
    acts = core.get_activities(unlimited=True)      # sin tope: nada se recorta en silencio
    profile = core.get_profile()
    reach_public = None
    if profile["reach"]:
        reach = geo.Reach.from_profile(profile)
        acts = relevance.enrich(acts, profile)
        for a in acts:   # compatibilidad: los clientes que solo leen «highlight» ven lo que de verdad te interesa y te queda a mano
            a["highlight"] = a["tier"] in ("followed", "affine") and bool(a["in_reach"])
        if not profile["show_others"]:
            acts = [a for a in acts if a["tier"] is not None]
        reach_public = {"anchors": [{"name": x["name"], "km": x["km"], "modes": x["modes"]} for x in reach.anchors],
                        "tiers": profile["reach"]["tiers"], "modes": profile["reach"]["modes"], "mode": reach.mode,
                        "season_factor": reach.season_factor, "factor_now": round(reach.factor, 2)}
    # The static client gets no private preferences, followed artists or home anchors.
    # Activity filtering/relevance has already been applied server-side where configured.
    pub_profile = {"name": "", "highlight": [], "notify": [], "show_others": True,
                   "example": False, "reach": None, "follow": [], "notify_tiers": []}
    # fingerprint y created_at solo se usan para el RSS; no se publican en el JSON
    public_acts = [{k: v for k, v in a.items() if k not in ("fingerprint", "created_at", "updated_at", "highlight")} for a in acts]
    for a in public_acts:      # el móvil descarga este fichero entero: la descripción completa está en la fuente
        text = a.get("description") or ""
        if len(text) > DESC_MAX:
            a["description"], a["description_truncated"] = text[:DESC_MAX].rstrip() + "…", True
    if len(public_acts) > 5000:
        print(f"AVISO: {len(public_acts)} actividades vigentes; el fichero público será grande. Considera acotar fuentes o fechas.")
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    status = [{k: s.get(k) for k in ("name", "type", "enabled", "status", "last_checked", "fetched", "consecutive_bad")}
              for s in core.get_source_status()]
    payloads = {
        "activities": {"activities": public_acts, "count": len(public_acts), "generated_at": generated},
        "profile": pub_profile,
        "categories": {"categories": core.get_categories()},
        "status": {"sources": status, "generated_at": generated,
                   "unhealthy": sum(1 for s in status if s["enabled"] and (s["consecutive_bad"] or 0) >= core.BAD_RUNS_ALERT)},
    }
    for name, data in payloads.items():
        text = json.dumps(data, ensure_ascii=False)
        (out / f"{name}.json").write_text(text, encoding="utf-8")
        (out / "api" / name).write_text(text, encoding="utf-8")      # misma ruta que la API (/api/activities…) para clientes existentes
    (out / "feed.xml").write_text(rss(acts, base_url, profile), encoding="utf-8")
    (out / "index.html").write_text(INDEX, encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return {"activities": len(public_acts), "highlighted": sum(1 for a in acts if a["highlight"])}


if __name__ == "__main__":
    info = build(sys.argv[1] if len(sys.argv) > 1 else "site")
    print(f'Sitio generado: {info["activities"]} actividades, {info["highlighted"]} destacadas.')
