(function(){
var $=function(s){return Array.prototype.slice.call(document.querySelectorAll(s))};
// чек-лист: отметки сохраняются в браузере
var boxes=$('[data-step]');
function count(){var n=boxes.filter(function(b){return b.checked}).length;
 document.getElementById('done').textContent='Выполнено '+n+' из '+boxes.length;
 document.getElementById('fill').style.width=n/boxes.length*100+'%'}
boxes.forEach(function(b){var k='sg-step-'+b.dataset.step;
 try{b.checked=localStorage.getItem(k)==='1'}catch(e){}
 b.onchange=function(){try{localStorage.setItem(k,b.checked?'1':'0')}catch(e){}count()}});
if(boxes.length)count();
// сколько дней до события
$('.left').forEach(function(el){var now=new Date();now.setHours(0,0,0,0);
 var d=Math.round((new Date(el.dataset.date+'T00:00:00')-now)/864e5);
 if(d>=0)el.textContent=d?'· через '+d+' дн.':'· сегодня'});
// расписание: фильтр по группе и дню
var days=document.getElementById('days');
if(days){var rows=$('table tr').slice(1).filter(function(r){return r.cells.length>1}),day='Все',group='Все';
 var cell=function(r,i){return r.cells[i].textContent.trim()};
 function show(){rows.forEach(function(r){r.hidden=(day!=='Все'&&cell(r,0)!==day)||(group!=='Все'&&cell(r,7)!==''&&cell(r,7)!==group)})}
 function chips(box,list,first,pick){list.forEach(function(name){var b=document.createElement('button');b.type='button';b.textContent=name;
   b.onclick=function(){pick(name);$('#'+box.id+' button').forEach(function(x){x.classList.toggle('on',x===b)});show()};
   box.appendChild(b);if(name===first)b.click()})}
 var names=['Все','Понедельник','Вторник','Среда','Четверг','Пятница','Суббота'],today=names[new Date().getDay()];
 chips(days,names,rows.some(function(r){return cell(r,0)===today})?today:'Все',function(n){day=n});
 var groups=rows.map(function(r){return cell(r,7)}).filter(function(g,i,a){return g&&a.indexOf(g)===i}).sort();
 if(groups.length){var saved='Все';try{saved=localStorage.getItem('sg-group')||'Все'}catch(e){}
  chips(document.getElementById('groups'),['Все'].concat(groups),groups.indexOf(saved)<0?'Все':saved,
   function(n){group=n;try{localStorage.setItem('sg-group',n)}catch(e){}})}}
// живой поиск на страницах со списками
$('.filter').forEach(function(f){f.oninput=function(){var q=f.value.toLowerCase();
 $('.faq-list details, table tr:not(:first-child)').forEach(function(x){x.hidden=x.textContent.toLowerCase().indexOf(q)<0})}});
// появление блоков, полоса прокрутки, кнопка наверх
var bar=document.createElement('div');bar.id='prog';document.body.appendChild(bar);
var up=document.getElementById('up');up.onclick=function(){scrollTo({top:0,behavior:'smooth'})};
addEventListener('scroll',function(){var h=document.documentElement.scrollHeight-innerHeight;
 bar.style.width=(h>0?scrollY/h*100:0)+'%';up.classList.toggle('on',scrollY>400)});
if(window.IntersectionObserver){var io=new IntersectionObserver(function(list){list.forEach(function(e){if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}})});
 $('.card,.check label,.stat,details').forEach(function(el){el.classList.add('rv');io.observe(el)})}
})();
// поисковик в шапке: открывается с курсором, сам сворачивается
(function(){var find=document.querySelector('.sg-find');if(!find)return;
var box=find.querySelector('.checkbox'),input=find.querySelector('.search_input'),startY=0;
function close(){if(box.checked)return;box.checked=true;input.value='';input.blur()}
box.addEventListener('change',function(){if(!box.checked){startY=scrollY;setTimeout(function(){input.focus({preventScroll:true})},50)}});
addEventListener('scroll',function(){if(Math.abs(scrollY-startY)>20)close()},{passive:true});
document.addEventListener('pointerdown',function(e){if(!find.contains(e.target))close()},true);
document.addEventListener('keydown',function(e){if(e.key==='Escape')close()});
find.addEventListener('focusout',function(e){if(e.relatedTarget&&!find.contains(e.relatedTarget))close()});
})();
// сейчас идёт пара, следующая пара и мини-расписание на неделю
(function(){var holder=document.getElementById('now-data');if(!holder)return;
var data=JSON.parse(holder.textContent),sel=document.getElementById('nowgroup'),group='';
var el=function(id){return document.getElementById(id)};
var DAYS=['Воскресенье','Понедельник','Вторник','Среда','Четверг','Пятница','Суббота'];
var SHORT=['Вс','Пн','Вт','Ср','Чт','Пт','Сб'];
var box=el('today'),head=box.previousElementSibling;head.textContent='Мини-расписание';
var css=document.createElement('style');
css.textContent='#today{display:grid;grid-template-columns:repeat(6,1fr);gap:8px}.day{padding:12px;border:1px solid var(--line);border-radius:10px;background:var(--surface)}.day.today{border-color:#73C0FC;box-shadow:0 0 0 1px #73C0FC}.day h4{margin:0 0 8px;font-size:13px}.day .lesson{display:block;padding:8px 10px;margin:0 0 6px;background:var(--hover);font-size:13px}.day .lesson b,.day .lesson span{display:block}.day .lesson span{margin:0;font-size:11px}.day .free{color:var(--soft);font-size:12px}@media(max-width:900px){#today{grid-template-columns:repeat(2,1fr)}.day.today{order:-1}}@media(max-width:600px){#today{grid-template-columns:1fr}}';
css.textContent+='.nx-top{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px}.nx-when{color:#73C0FC;font-size:13px}html.light .nx-when{color:#185FA5}.nx-body{display:flex;align-items:center;gap:20px;margin-top:14px}.nx-time{padding-right:20px;border-right:1px solid var(--line)}.nx-time b{display:block;font-size:30px;line-height:1.2}.nx-time span{color:var(--muted);font-size:13px}.nx-body h3{margin:0 0 8px}.nx-tags{display:flex;flex-wrap:wrap;gap:8px}.nx-tags span{background:var(--hover);border-radius:8px;padding:3px 10px;font-size:13px}';
document.head.appendChild(css);
var groups=data.lessons.map(function(l){return l.group_name}).filter(function(g,i,a){return g&&a.indexOf(g)===i}).sort();
if(groups.length){try{group=localStorage.getItem('sg-group')||''}catch(e){}
 if(groups.indexOf(group)<0)group=groups[0];
 groups.forEach(function(g){sel.add(new Option('Группа '+g,g,false,g===group))});sel.hidden=false;
 sel.onchange=function(){group=sel.value;try{localStorage.setItem('sg-group',group)}catch(e){}show()}}
function mins(t){var p=t.split(':');return p[0]*60+ +p[1]}
function info(l){return [l.start&&l.start+'–'+l.end,l.room&&'каб. '+l.room,l.teacher].filter(Boolean).join(' · ')}
function lessonsOf(d){return data.lessons.filter(function(l){return l.weekday===DAYS[d]&&(!l.group_name||l.group_name===group)}).map(function(l){
  var b=data.bells.filter(function(x){return x.lesson_number==l.lesson_number})[0]||{};
  return {n:l.lesson_number,subject:l.subject,room:l.room,teacher:l.teacher,start:l.start_time||b.start_time||'',end:l.end_time||b.end_time||''}})
 .sort(function(a,b){return a.n-b.n})}
function show(){var now=new Date(),t=now.getHours()*60+now.getMinutes(),today=now.getDay();
 var timed=lessonsOf(today).filter(function(l){return l.start&&l.end});
 var cur=timed.filter(function(l){return mins(l.start)<=t&&t<mins(l.end)})[0];
 var next=timed.filter(function(l){return mins(l.start)>t})[0],ahead=0;
 // если сегодня пар больше нет, ищем ближайший день с парами
 for(var k=1;!next&&k<=7;k++){var list=lessonsOf((today+k)%7);if(list.length){next=list[0];ahead=k}}
 el('now-title').textContent=cur?cur.subject:'Пары нет';
 el('now-info').textContent=cur?info(cur)+' · осталось '+(mins(cur.end)-t)+' мин':'';
 // карточка следующей пары: крупное время слева, детали справа
 var card=el('next-title').closest('.card');card.textContent='';
 function make(tag,cls,text,parent){var e=document.createElement(tag);e.className=cls;if(text)e.textContent=text;(parent||card).appendChild(e);return e}
 var top=make('div','nx-top');make('span','eyebrow','СЛЕДУЮЩАЯ ПАРА',top);
 var hidden=make('div','');hidden.hidden=true;make('span','','',hidden).id='next-title';
 if(!next){make('h3','','Пар в расписании нет')}else{
  var left=next.start?ahead*1440+mins(next.start)-t:0,h=Math.floor(left/60),m=left%60;
  var when=ahead===0?'Сегодня':ahead===1?'Завтра':DAYS[(today+ahead)%7];
  if(next.start)when+=' · через '+(left>=1440?Math.round(left/1440)+' дн.':h?h+' ч'+(h<3&&m?' '+m+' мин':''):m+' мин');
  make('span','nx-when',when,top);
  var body=make('div','nx-body');
  if(next.start){var time=make('div','nx-time','',body);make('b','',next.start,time);if(next.end)make('span','','до '+next.end,time)}
  var main=make('div','','',body);make('h3','',next.subject,main);var tags=make('div','nx-tags','',main);
  [next.room&&'Кабинет '+next.room,next.teacher].forEach(function(x){if(x)make('span','',x,tags)})}
 // вся неделя сразу: колонка на каждый день, сегодняшний обведён
 box.textContent='';
 [1,2,3,4,5,6].forEach(function(d){var col=document.createElement('div');col.className='day'+(d===today?' today':'');
  var title=document.createElement('h4');title.textContent=DAYS[d]+(d===today?' · сегодня':'');col.appendChild(title);
  var rows=lessonsOf(d);
  if(!rows.length){var free=document.createElement('div');free.className='free';free.textContent='Пар нет';col.appendChild(free)}
  rows.forEach(function(l){var cls='',state='';
   if(today&&d<today){cls=' past';state='была'}
   else if(d===today){if(l.end&&mins(l.end)<=t){cls=' past';state='была'}else if(l.start&&mins(l.start)<=t){cls=' on';state='идёт'}else state='будет'}
   var row=document.createElement('div');row.className='lesson'+cls;
   [l.n+'. '+l.subject,l.start?l.start+'–'+l.end:'',[l.room&&'каб. '+l.room,state].filter(Boolean).join(' · ')].forEach(function(text,i){
    if(!text)return;var e=document.createElement(i?'span':'b');e.textContent=text;row.appendChild(e)});
   col.appendChild(row)});
  box.appendChild(col)})}
show();setInterval(show,20000)})();
