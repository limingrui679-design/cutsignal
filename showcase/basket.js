"use strict";
const get=id=>document.getElementById(id);
const write=(id,text)=>{get(id).textContent=text};
const cad=x=>"$"+x.toFixed(2);
const sum=(items,fn)=>items.reduce((a,b)=>a+fn(b),0);

function plot(costs,limit,months){
  const svg=get("chart");
  svg.replaceChildren();
  function el(tag,params,words){
    const e=document.createElementNS("http://www.w3.org/2000/svg",tag);
    for(const [name,value] of Object.entries(params))e.setAttribute(name,value);
    if(words!==undefined)e.textContent=words;
    svg.appendChild(e);return e;
  }
  const x=i=>88+440*i/21;
  const low=Math.floor(Math.min(...costs,limit)*4-0.1)/4;
  const high=Math.ceil(Math.max(...costs,limit)*4+0.1)/4;
  const y=n=>200-170*(n-low)/(high-low);
  for(const v of [low,(low+high)/2,high]){
    el("line",{x1:80,x2:539,y1:y(v),y2:y(v),stroke:"#d1c5ae"});
    el("text",{x:70,y:y(v)+5,"text-anchor":"end"},cad(v));
  }
  el("line",{x1:80,x2:539,y1:y(limit),y2:y(limit),stroke:"#342e25","stroke-dasharray":"6 5","stroke-width":2});
  el("polyline",{points:costs.map((v,i)=>x(i)+","+y(v)).join(" "),stroke:"#5a5249",fill:"none","stroke-width":2.4});
  costs.forEach((v,i)=>{
    const mark=v<=limit?el("circle",{cx:x(i),cy:y(v),r:6,fill:"#15554d"}):
      el("path",{d:"M"+x(i)+" "+(y(v)-8)+"l8 8-8 8-8-8Z",fill:"#943918"});
    const title=document.createElementNS(svg.namespaceURI,"title");
    title.textContent=months[i]+" · "+cad(v);mark.appendChild(title);
  });
  for(const [i,label]of [[0,"Jan ’25"],[6,"Jul ’25"],[12,"Jan ’26"],[18,"Jul ’26"]])
    el("text",{x:x(i),y:240,"text-anchor":"middle"},label);
  svg.setAttribute("aria-label","Monthly cost ranges from "+cad(Math.min(...costs))+" to "+
    cad(Math.max(...costs))+". Dashed budget line at "+cad(limit)+". Monthly amounts follow in the table.");
}
function fill(id,rows){
  const target=get(id);target.replaceChildren();
  for(const row of rows){
    const tr=target.insertRow();
    row.forEach((value,i)=>{
      const cell=document.createElement(i?"td":"th");
      if(!i)cell.scope="row";
      cell.textContent=value;tr.appendChild(cell);
    });
  }
}
function setup(data){
  const short=name=>name.split(",")[0];
  for(const f of data.folds)get("place").add(new Option(f.province));
  get("place").selectedIndex=1;
  get("exclusion").add(new Option("Each one in turn"));
  for(const i of data.items)get("exclusion").add(new Option(short(i)));
  function update(){
    const fold=data.folds[get("place").selectedIndex],j=get("room").selectedIndex;
    const p=get("rule").selectedIndex+3*get("reserve").selectedIndex;
    const plan=fold.policies[p],t=data.totals[p];
    const limit=fold.anchor*(1+data.headroom[j]/100);
    write("province",fold.province);
    write("count",plan.hits[j]+" / 22");
    write("comparison",t.both[j]+" of 220 later province-months met both tests across Canada.");
    write("delta","Mean "+cad(plan.mean)+" per day. "+(plan.premium===0?"It matched the lowest possible cost every month.":"Average premium over hindsight: "+cad(plan.premium)+"."));
    write("ceiling","– – Budget "+cad(limit));
    plot(plan.costs,limit,data.months);
    write("message","The training reference was "+cad(fold.anchor)+". "+(plan.nutrition?
      "The fixed basket also passed the newer composition check.":"The revised file rejected this basket."));
    fill("foods",plan.servings.map((n,i)=>[short(data.items[i]),data.grams[i]*n]));
    fill("prices",plan.costs.map((v,i)=>[data.months[i],cad(v),cad(fold.oracle[i])]));
  }
  function stress(){
    const dest=get("bands");dest.replaceChildren();
    const j=get("stressRoom").selectedIndex, k=get("exclusion").selectedIndex-1;
    const counts=[];
    for(const [name,label]of [["0.0","No protection"],["single","Any one ±5%"],["2.5","All ±2.5%"],["5.0","All ±5%"]]){
      const list=data.folds.flatMap(f=>k<0?f.exclusions[name]:[f.exclusions[name][k]]);
      const valid=list.filter(p=>p.served).length;
      const n=sum(list,p=>p.hits[j]),m=list.length*22;
      const card=document.createElement("div");
      card.className="band";
      const head=document.createElement("div"),strong=document.createElement("strong"),b=document.createElement("b");
      strong.textContent=label;b.textContent=n+" / "+m;
      head.append(strong,b);
      const meter=document.createElement("i"),f=document.createElement("span");
      f.style.width=100*n/m+"%";meter.append(f);
      const detail=document.createElement("p");
      detail.textContent=valid+" of "+list.length+" plans met nutrient limits. "+sum(list,p=>p.price_hits[j])+" price checks passed.";
      card.append(head,meter,detail);dest.append(card);counts.push(n);
    }
    const diff=counts[1]-counts[0];
    write("interpretation","Bars count scenarios passing both checks. Single-category protection produced "+
      (diff===0?"the same number of passes":Math.abs(diff)+(diff>0?" additional ":" fewer ")+(Math.abs(diff)===1?"pass":"passes"))+
      " compared with no protection at +"+data.headroom[j]+"%.");
  }
  for(const id of ["place","rule","reserve","room"])get(id).onchange=update;
  for(const id of ["exclusion","stressRoom"])get(id).onchange=stress;
  update();stress();
  get("loading").hidden=true;get("live").hidden=false;get("stressLive").hidden=false;
}
fetch("basket.json").then(response=>{
  if(!response.ok)throw Error("Unable to load results");
  return response.json();
}).then(setup).catch(()=>write("loading","Interactive results are unavailable. See the linked calculations below or reload the page."));
