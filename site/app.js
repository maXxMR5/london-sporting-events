/* Sideline London — zero-dependency, accessible client for a static JSON calendar. */
const SPORTS = ["Football", "Rugby Union", "Cricket", "Tennis", "Athletics", "Darts", "Cycling"];
const SHORT = {"Football":"FB", "Rugby Union":"RU", "Cricket":"CR", "Tennis":"TN", "Athletics":"AT", "Darts":"DT", "Cycling":"CY"};
const COLOURS = {"Football":"#e17e56", "Rugby Union":"#4e7a73", "Cricket":"#709267", "Tennis":"#c4a548", "Athletics":"#9072a1", "Darts":"#527caa", "Cycling":"#c27668"};
const $ = id => document.getElementById(id);
const state = {data: null, selectedDate: null, month: null, sports: new Set(SPORTS), view: "day", search: ""};

function todayLondon(){return new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/London",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());}
function parseDate(day){return new Date(`${day}T12:00:00Z`);}
function dateIso(d){return d.toISOString().slice(0,10);}
function addDays(day, delta){const d=parseDate(day);d.setUTCDate(d.getUTCDate()+delta);return dateIso(d);}
function humanDate(day, opts={weekday:"long",day:"numeric",month:"long"}){return new Intl.DateTimeFormat("en-GB",{timeZone:"UTC",...opts}).format(parseDate(day));}
function monthText(ym){return humanDate(`${ym}-01`,{month:"long",year:"numeric"});}
function clampDate(day){if(day<state.data.window_start)return state.data.window_start;if(day>state.data.window_end)return state.data.window_end;return day;}
function withinRange(day){return day>=state.data.window_start && day<=state.data.window_end;}
function make(tag,cls,text){const node=document.createElement(tag);if(cls)node.className=cls;if(text!==undefined&&text!==null)node.textContent=String(text);return node;}
function toast(message){const t=$("toast");t.textContent=message;t.classList.add("visible");clearTimeout(toast.timer);toast.timer=setTimeout(()=>t.classList.remove("visible"),2700);}
function updateUrl(){const url=new URL(window.location.href);url.searchParams.set("date",state.selectedDate);if(state.view!=="day")url.searchParams.set("view",state.view);else url.searchParams.delete("view");if(state.sports.size!==SPORTS.length)url.searchParams.set("sports",SPORTS.filter(s=>state.sports.has(s)).map(s=>s.replace(/ /g,"-")).join(","));else url.searchParams.delete("sports");history.replaceState(null,"",url);}
function sportStyle(s){return `--sport:${COLOURS[s]||"#819099"}`;}

function selectDate(day){if(!withinRange(day))return;state.selectedDate=day;state.month=day.slice(0,7);updateUrl();render();}
function changeMonth(offset){const [y,m]=state.month.split("-").map(Number);const d=new Date(Date.UTC(y,m-1+offset,1,12));const next=dateIso(d).slice(0,7);if(next<state.data.window_start.slice(0,7)||next>state.data.window_end.slice(0,7))return;state.month=next;renderCalendar();}
function renderCalendar(){
  const grid=$("calendar-grid");grid.replaceChildren();
  $("month-label").textContent=monthText(state.month);
  const [year,month]=state.month.split("-").map(Number);
  const startOffset=(new Date(Date.UTC(year,month-1,1)).getUTCDay()+6)%7;
  const daysInMonth=new Date(Date.UTC(year,month,0)).getUTCDate();
  for(const w of ["M","T","W","T","F","S","S"]){grid.append(make("div","calendar-weekday",w));}
  for(let i=0;i<startOffset;i++){grid.append(make("span","calendar-empty"));}
  const datesWithEvents=new Set((state.data.events||[]).filter(e=>state.sports.has(e.sport)).map(e=>e.date));
  for(let d=1;d<=daysInMonth;d++){
    const day=`${year}-${String(month).padStart(2,"0")}-${String(d).padStart(2,"0")}`;
    const classes=["calendar-day",day===state.selectedDate?"active":"",day===todayLondon()?"today":""].filter(Boolean).join(" ");
    const button=make("button",classes,String(d));button.type="button";button.disabled=!withinRange(day);
    button.setAttribute("aria-label",`${humanDate(day)}${datesWithEvents.has(day)?", events listed":""}`);
    button.setAttribute("aria-pressed",String(day===state.selectedDate));
    if(datesWithEvents.has(day)){const dot=make("span","day-dot");dot.setAttribute("aria-hidden","true");button.append(dot);}
    button.addEventListener("click",()=>selectDate(day));grid.append(button);
  }
  $("prev-month").disabled=state.month<=state.data.window_start.slice(0,7);
  $("next-month").disabled=state.month>=state.data.window_end.slice(0,7);
  $("window-label").textContent="90-day view";
}

function renderFilters(){
  const list=$("sport-filters");list.replaceChildren();
  for(const sport of SPORTS){
    const count=(state.data.events||[]).filter(e=>e.sport===sport).length;
    const label=make("label","sport-option");label.style.setProperty("--sport",COLOURS[sport]);
    const input=make("input");input.type="checkbox";input.checked=state.sports.has(sport);input.setAttribute("aria-label",`Show ${sport} events`);
    input.addEventListener("change",()=>{if(input.checked)state.sports.add(sport);else state.sports.delete(sport);updateUrl();render();});
    label.append(input,make("span","sport-check","✓"),make("span","sport-pip"),make("span","sport-name",sport),make("span","sport-filter-count",String(count)));
    list.append(label);
  }
  $("selected-count").textContent=String(state.sports.size);
}

function visibleEvents(){
  const low=state.selectedDate;
  const high=state.view==="week" ? addDays(low,6) : low;
  const query=state.search.trim().toLowerCase();
  return (state.data.events||[]).filter(e=>e.date>=low&&e.date<=high&&state.sports.has(e.sport)&&(!query||[e.title,e.venue,e.competition,e.sport].join(" ").toLowerCase().includes(query)))
    .sort((a,b)=>a.date.localeCompare(b.date)||(a.time||"99:99").localeCompare(b.time||"99:99")||a.title.localeCompare(b.title));
}

function statusText(status){return {postponed:"POSTPONED",cancelled:"CANCELLED",time_tbc:"TIME TBC"}[status]||"";}
function addEventCard(container,e){
  const article=make("article","event-card");article.style.setProperty("--sport",COLOURS[e.sport]||"#819099");
  const strip=make("div","event-color");strip.setAttribute("aria-hidden","true");
  const inner=make("div","event-inner");
  const badge=make("div","event-badge");badge.append(make("strong",null,SHORT[e.sport]||"SP"),make("small",null,"LIVE SPORT"));
  const details=make("div","event-details");
  const category=make("div","event-category");category.append(make("span","category-dot"),make("span",null,e.sport));
  if(e.competition)category.append(make("span",null,"· "+e.competition));
  details.append(category,make("h3",null,e.title));
  const venue=make("div","event-venue");venue.append(make("span",null,"⌖  "+e.venue));
  venue.append(make("span","middot","·"));venue.append(make("span",null,`${e.distance_miles} mi from centre`));
  details.append(venue);
  const right=make("div","event-right");
  const t=make("div",e.time?"event-time":"event-time tbc",e.time||"Time TBC");right.append(t);
  if(e.status&&statusText(e.status))right.append(make("span","event-stamp",statusText(e.status)));
  if(e.source_url && /^https:\/\//i.test(e.source_url)){
    const a=make("a","event-link","Event details ↗");a.href=e.source_url;a.target="_blank";a.rel="noopener noreferrer";a.setAttribute("aria-label",`Official information for ${e.title}, opens new tab`);right.append(a);
  }
  if(e.stale)right.append(make("span","event-stamp","SOURCE STALE"));
  else if(e.confidence==="provisional")right.append(make("span","event-stamp","VERIFY FIXTURE"));
  inner.append(badge,details,right);article.append(strip,inner);container.append(article);
}

function renderEvents(){
  const events=visibleEvents();const list=$("event-list");list.replaceChildren();
  const long=humanDate(state.selectedDate,{weekday:"long",day:"numeric",month:"long",year:"numeric"});
  $("active-date-label").textContent=state.view==="day"?long:`${humanDate(state.selectedDate,{day:"numeric",month:"short"})} — ${humanDate(addDays(state.selectedDate,6),{day:"numeric",month:"short"})}`;
  $("event-count").textContent=`${events.length} event${events.length===1?"":"s"}`;
  $("results-subtitle").textContent=state.view==="day"?`Discover what's happening on ${long}.`:`Explore the next seven days, starting ${long}.`;
  $("view-day").classList.toggle("active",state.view==="day");$("view-week").classList.toggle("active",state.view==="week");
  $("view-day").setAttribute("aria-pressed",String(state.view==="day"));$("view-week").setAttribute("aria-pressed",String(state.view==="week"));
  $("next-events").hidden=true;
  if(events.length===0){
    const empty=make("div","empty");empty.append(make("span","empty-icon","◌"),make("h3",null,"Nothing on the board."));
    const msg=!state.sports.size?"Select at least one sport to see the fixtures.":state.search?"No matching events. Try a different search or sport filter.":"No qualifying events are currently listed for this date. That may reflect gaps in the free data feeds rather than a definite absence of sport.";
    empty.append(make("p",null,msg));list.append(empty);
    const next=(state.data.events||[]).filter(e=>e.date>state.selectedDate && state.sports.has(e.sport)).sort((a,b)=>a.date.localeCompare(b.date))[0];
    if(next){$("next-events").hidden=false;$("next-events").onclick=()=>{state.view="day";selectDate(next.date);};}
    return;
  }
  let currentDate="",currentSport="";
  // Day view groups by sport, 7-day view groups by date and then by sport.
  const sorted=state.view==="day"?[...events].sort((a,b)=>SPORTS.indexOf(a.sport)-SPORTS.indexOf(b.sport)||(a.time||"99:99").localeCompare(b.time||"99:99")):events;
  for(const e of sorted){
    if(state.view==="week"&&e.date!==currentDate){currentDate=e.date;currentSport="";list.append(make("h3","date-heading",humanDate(e.date,{weekday:"long",day:"numeric",month:"long"})));}
    if(e.sport!==currentSport){currentSport=e.sport;list.append(make("div","group-heading",e.sport));}
    addEventCard(list,e);
  }
}

function renderCoverage(){
  const statuses=state.data.sources||[];
  const active=statuses.filter(s=>s.state==="ok"||s.state==="limited");
  const issues=statuses.filter(s=>s.state==="error"||s.state==="not_configured"||s.state==="not_run");
  const generated=state.data.generated_at;
  const age=generated?Date.now()-new Date(generated).getTime():Infinity;
  const old=age>48*60*60*1000 || age<0;
  const hasAutomatedSources=statuses.some(s=>s.state==="ok"&&s.name!=="Curated official listings");
  $("header-status").textContent=generated?(old?"Data may be out of date":hasAutomatedSources?"Updated daily":"Curated snapshot"):"Awaiting first refresh";
  document.querySelector(".live-dot").classList.toggle("stale",old);
  $("coverage-summary").textContent=`${active.length} sources active · ${issues.length} not fully active · ${generated?"refreshed "+new Date(generated).toLocaleDateString("en-GB",{timeZone:"Europe/London",day:"numeric",month:"short",year:"numeric"}):"awaiting first refresh"}`;
  const body=$("coverage-body");body.replaceChildren();
  for(const item of statuses){
    const row=make("div","source-row");const label=make("div");label.append(make("strong",null,item.name),make("p",null,item.detail||"No status"));
    const cls=item.state==="error"?"source-status error":item.state==="ok"?"source-status":"source-status warning";
    const status=make("span",cls,item.state.replaceAll("_"," "));row.append(label,status);body.append(row);
  }
  body.append(make("p","coverage-foot","Coverage is not guaranteed. TheSportsDB's free National League feed is especially limited; clubs, cups, women's fixtures and specialist sports may require configured official feeds. Manually curated entries are not independently rechecked by the daily job. The venue and ticketing links are authoritative for attendance details."));
  const notice=$("results-notice");
  if(old || (issues.length>=4)){
    notice.hidden=false;
    notice.textContent=old?"The published event file may be out of date. Check the official source before making travel plans.":"Some automatic feeds are not configured or have not been checked. The current listings are a partial calendar, not a complete inventory of London sport.";
  } else notice.hidden=true;
}

function render(){renderCalendar();renderFilters();renderEvents();renderCoverage();}
function escapeIcs(s){return String(s||"").replace(/\\/g,"\\\\").replace(/\n/g,"\\n").replace(/,/g,"\\,").replace(/;/g,"\\;");}
function exportIcs(){
  const events=visibleEvents();if(!events.length){toast("No events in this view to export");return;}
  const rows=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Sideline London//Sports Calendar//EN","CALSCALE:GREGORIAN"];
  for(const e of events){
    const date=e.date.replaceAll("-","");const stamp=new Date().toISOString().replaceAll(/[-:]/g,"").replace(/\.\d{3}/,"");
    rows.push("BEGIN:VEVENT","UID:"+escapeIcs(e.id)+"@sideline-london","DTSTAMP:"+stamp,
      e.time?`DTSTART;TZID=Europe/London:${date}T${e.time.replace(":","")}00`:`DTSTART;VALUE=DATE:${date}`,
      ...(e.time?[]:[`DTEND;VALUE=DATE:${addDays(e.date,1).replaceAll("-","")}`]),
      "SUMMARY:"+escapeIcs(e.title),"LOCATION:"+escapeIcs(e.venue),"DESCRIPTION:"+escapeIcs(`${e.sport} | ${e.competition}. Times and fixtures subject to change. ${e.source_url||""}`),"END:VEVENT");
  }
  rows.push("END:VCALENDAR");
  const blob=new Blob([rows.join("\r\n")+"\r\n"],{type:"text/calendar;charset=utf-8"});const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="sideline-london-events.ics";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
  toast(`${events.length} events exported`);
}

function bindControls(){
  $("prev-month").addEventListener("click",()=>changeMonth(-1));$("next-month").addEventListener("click",()=>changeMonth(1));
  $("today-button").addEventListener("click",()=>selectDate(clampDate(todayLondon())));
  $("reset-filters").addEventListener("click",()=>{state.sports=new Set(SPORTS);state.search="";$("search-events").value="";updateUrl();render();});
  $("view-day").addEventListener("click",()=>{state.view="day";updateUrl();renderEvents();});
  $("view-week").addEventListener("click",()=>{state.view="week";updateUrl();renderEvents();});
  $("search-events").addEventListener("input",e=>{state.search=e.target.value;renderEvents();});
  $("coverage-toggle").addEventListener("click",()=>{const btn=$("coverage-toggle");const open=btn.getAttribute("aria-expanded")==="true";btn.setAttribute("aria-expanded",String(!open));$("coverage-body").hidden=open;});
  $("download-ics").addEventListener("click",exportIcs);
  $("share-button").addEventListener("click",async()=>{try{await navigator.clipboard.writeText(location.href);toast("Link copied to clipboard");}catch{toast("Copy the page address to share this date");}});
}

async function initialise(){
  bindControls();
  try{
    if(window.__SIDELINE_DATA){state.data=window.__SIDELINE_DATA;}else{const resp=await fetch("./data/events.json",{cache:"no-store"});if(!resp.ok)throw Error(`Could not load events (${resp.status})`);state.data=await resp.json();}if(!state.data.window_start||!state.data.window_end)throw Error("The daily data collection has not run yet");
    const query=new URLSearchParams(location.search);
    state.selectedDate=clampDate((query.get("date")||todayLondon()).match(/^\d{4}-\d\d-\d\d$/)?query.get("date")||todayLondon():todayLondon());
    state.month=state.selectedDate.slice(0,7);
    state.view=query.get("view")==="week"?"week":"day";
    if(query.has("sports")){const requested=query.get("sports").split(",").map(x=>x.replaceAll("-"," ").toLowerCase());state.sports=new Set(SPORTS.filter(s=>requested.includes(s.toLowerCase())));}
    render();
  } catch(err){
    $("results-subtitle").textContent="The calendar dataset is unavailable.";
    $("header-status").textContent="Data unavailable";
    const host=$("event-list");host.replaceChildren();const error=make("div","empty");error.append(make("span","empty-icon","!"),make("h3",null,"Calendar not connected"),make("p",null,`${err.message}. Run the collector or deploy through GitHub Actions. The project README has setup instructions.`));host.append(error);
    $("active-date-label").textContent="Setup required";$("event-count").textContent="—";
    $("month-label").textContent="No dates yet";
  }
}
initialise();
