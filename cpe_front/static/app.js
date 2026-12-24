"use strict";
const $=s=>document.querySelector(s);
const root=$("#root"), dlg=$("#sheet");
let auth=null, data=null, tab="talk", waiting=false, timer, delay, typing="", addressed="auto", activeId=null;
const states={Draft:"相談中",Ready:"GO 待ち",Queued:"受注済み",Running:"生産中",Checking:"検査中",AwaitingQA:"独立審査待ち",
 Delivered:"検収待ち",Accepted:"検収済み",Conditional:"条件付き受入",Changed:"変更依頼",Cancelled:"中止",
 Blocked:"保留",Exhausted:"上限到達",Experiment:"隔離実験中",Reviewed:"採用判断待ち",Adopted:"反映待ち",
 Active:"試験反映中",Measuring:"測定中",Measured:"測定済み",Restoring:"切戻し検証中",RolledBack:"切戻し済み",Rejected:"不採用"};
const words={advice:"助言を記録",go:"生産 GO",review:"検収を記録",change:"変更依頼",cancel:"この注文を中止",experiment:"実験 GO",
 "withdraw-dependent":"引用の失効",prepared:"候補の確定",veto:"審査で差戻し",attest:"独立審査を確定",batch:"まとめて審査を確定",withdraw:"再利用の許可を撤回",
 adopt:"採用 GO",apply:"試験環境に反映",measure:"効果を測定",rollback:"切戻し",reject:"不採用",stop:"緊急停止",resume:"運転を再開",
 start:"生産を開始",inspect:"品質・許可の照合",production:"生産結果を確定",interlock:"提供を遮断",
 "experiment-result":"実験結果を記録",measured:"試験実績を記録",interrupt:"運転中断",stopped:"全体停止"};
const roles={client:"クライアント",owner:"オーナー",expand:"発散役",narrow:"収束役",analyst:"分析・提案役",system:"運転通知",core:"Core"};
const outcomes={accept:"受入",conditional:"条件付き受入",defect:"不適合・再生産",change:"要求変更・新規合意"};
const icons={plus:"M12 5v14M5 12h14",menu:"M3 6h18M3 12h18M3 18h18",close:"M5 5l14 14M19 5 5 19",send:"M12 20V4M5 11l7-7 7 7",file:"M5 3h10l4 4v14H5zM14 3v6h5M8 13h8M8 17h6",book:"M12 6C8 3 5 3 2 4v15q5-2 10 1 5-3 10-1V4q-5-1-10 2v14",arrow:"M9 5l7 7-7 7",expand:"M12 2v5M12 17v5M2 12h5M17 12h5M5 5l3 3M16 16l3 3M5 19l3-3M16 8l3-3",narrow:"M3 4h18l-7 9v5l-4 3v-8z",analyst:"M3 20h18M6 15v-3M12 15V4M18 15V8",out:"M11 3H3v18h8M8 12h13M16 7l5 5-5 5",down:"M12 3v13M6 10l6 6 6-6M4 17v4h16v-4",check:"M4 12l5 5L20 6",edit:"M4 20l1-5L17 3l4 4L9 19zM14 6l4 4",chat:"M4 4h16v13H9l-5 4zM8 9h8M8 13h5",stop:"M5 5h14v14H5z"};
const icon=k=>`<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[k]||icons.chat}"/></svg>`;
const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const btn=(cmd,title,cls="",ic="",off=false)=>`<button type="button" data-do="${cmd}" class="${cls}" ${off?"disabled":""}>${ic?icon(ic):""}${esc(title)}</button>`;
const pair=(k,v)=>`<dt>${esc(k)}</dt><dd>${esc(v||"未設定")}</dd>`;
const tag=s=>`<span class="badge ${["Ready","Delivered","Reviewed","Accepted","Active","Measured"].includes(s)?"good":["Blocked","Exhausted","Rejected"].includes(s)?"warn":""}">${esc(states[s]||s)}</span>`;
const brand='<div class="brand"><img src="/icon.svg" alt="">CPE</div>';
const user=()=>auth?.role==="client", editing=c=>["Draft","Ready"].includes(c.status);
const busy=c=>c && (c.thinking || ["Queued","Running","Checking","AwaitingQA","Experiment","Measuring","Restoring"].includes(c.status));
const folio=c=>c.check?.kind==="folio";
const canReview=()=>auth?.role==="owner"&&Array.isArray(data?.rubrics);
const draft=()=>data?.case;
const opts=(map,selected)=>Object.entries(map).map(([v,t])=>`<option value="${esc(v)}" ${v===selected?"selected":""}>${esc(t)}</option>`).join("");
function tell(msg){
 const t=$("#toast");t.textContent=msg;t.hidden=false;clearTimeout(delay);delay=setTimeout(()=>t.hidden=true,5500);
}
async function api(path,body,download=false){
 const r=await fetch("/api/"+path,{method:body?"POST":"GET",headers:{"X-CSRF":auth?.csrf||"",...(body?{"Content-Type":"application/json"}:{})},body:body?JSON.stringify(body):undefined});
 if(download&&r.ok)return r.blob();
 const res=await r.json();
 if(!r.ok){if(r.status===401&&path!=="login"){auth=null;login()}throw Error(res.error||"操作に失敗しました")}
 return res;
}
function clearSession(){
 data=null;typing="";activeId=null;addressed="auto";tab="talk";clearTimeout(timer);
 dlg.close();dlg.replaceChildren();$("#file").value="";$("#file").onchange=null;
 $("#toast").hidden=true;$("#toast").textContent="";
 root.replaceChildren();
}
function login(){
 clearSession();
 root.innerHTML=`<section class="login"><article class="loginbox">${brand}<h1>生産室にログイン</h1><p class="muted">この作業で使う立場を選択してください。</p>
 <form id="login" class="stack"><label>操作する立場<select name="role">${opts({client:roles.client,owner:roles.owner})}</select></label>
 <label>アクセスキー<input id="token" name="token" type="password" required autocomplete="off" placeholder="設置時に発行したキー"></label>
 <button class="primary full">生産室を開く ${icon("arrow")}</button></form><small>試験環境　·　ローカル接続のみ</small></article></section>`;
 $("#login").onsubmit=async e=>{e.preventDefault();try{auth=await api("login",Object.fromEntries(new FormData(e.target)));await refresh()}catch(err){tell(err.message)}};
}
async function refresh(id,watch=false){
 if(!auth||waiting)return;
 const snapshot=auth, current=data;
 const next=await api("state"+(id?"?id="+encodeURIComponent(id):""));
 if(auth!==snapshot||current!==data||waiting)return;
 data=next;
 const queuePins=s=>[...(s?.rubrics||[]),...(s?.batches||[])].map(x=>x.pin).join(",");
 if(!watch||draft()?.rev!==current?.case?.rev||data.site.stopped!==current?.site.stopped||
    (canReview()&&queuePins(current)!==queuePins(next))) render();
 else poll();
}
function poll(){
 clearTimeout(timer);
 if(busy(draft())) timer=setTimeout(()=>refresh(draft()?.id,true).catch(e=>tell(e.message)),700);
}
async function act(op,fields={},target=draft()){
 if(waiting)return;
 waiting=true;clearTimeout(timer);
 try{
 const b={op,v:1,...fields};
 if(op!=="new"&&op!=="batch")Object.assign(b,{id:target.id,rev:target.rev,pin:target.pin});
 const next=await api("action",b);
 data=next;if(op==="chat")typing="";
 if(["check","go","review","experiment","adopt","apply","measure","rollback","save","sample","upload","use","future","withdraw","attest","batch"].includes(op))tab="side";
 if(["new","chat"].includes(op))tab="talk";
 render();
 }catch(e){tell(e.message);waiting=false;await refresh(["attest","veto","batch"].includes(op)?draft()?.id:target?.id==="site"?null:target?.id)}
 finally{waiting=false;poll()}
}
function welcome(c){
 const intro=user()?"作りたいものを話してください":"どこから改善しますか？";
 return `<div class="welcome"><span class="flag">${user()?"発注相談":"改善相談"}</span><h1>${intro}</h1><p>${user()?"発散役が別の可能性を提案し、収束役が今回の範囲を整理します。資料を添付するか、登録済みの例から始められます。":"実際の生産結果と検収の集計を参照します。相談を進めても、実験や設定変更は自動で始まりません。"}</p>
 <div class="starters">${(user()?[["expand","発散役に聞く","別の使い方や着想を探す"],["narrow","収束役に聞く","今回の成果物と完成条件を整理する"],["book","能力カタログ","対応条件と発注例を見る"]]:[["analyst","操業実績から改善を相談","手直しや設備消費に注目する"]]).map(([k,t,n])=>`<button class="starter" data-do="${k==="book"?"catalog":"focus:"+k}"><span class="avatar ${k}">${icon(k)}</span><span>${t}<small>${n}</small></span>${icon("arrow")}</button>`).join("")}</div></div>`;
}
function discussion(c){
 const on=busy(c)||data.site.stopped;
 const messages=c.chat.map((m,i)=>{
 if(m.who==="user")return `<div class="mine"><p>${esc(m.text)}</p>
 ${m.observed?'<small>集計 '+esc(m.observed.slice(0,12))+' · 仮説は参考です。実験は改善契約の範囲に限ります。</small>':""}</div>`;
 return `<div class="speaker"><span class="avatar ${m.who}">${icon(m.who)}</span><div class="msg"><div class="row"><strong>${roles[m.who]}</strong><small>${esc(m.source)}</small></div><p>${esc(m.text)}</p>
 ${m.observed?'<small>集計 '+esc(m.observed.slice(0,12))+' · 仮説は参考です。実験は改善契約の範囲に限ります。</small>':""}
 ${m.who==="narrow"?'<small>受理範囲は条件確認後の成果物欄に限ります。外部送信はできません。</small>':""}
 ${editing(c)&&m.source&&!on?`<div class="actions">${btn("use:"+i,"検討メモに反映","tiny")}${user()?btn("candidate:"+i,"将来候補に保存","tiny"):""}</div>`:""}</div></div>`}).join("");
 const pending=c.status==="AwaitingQA";
 const current=pending?'<div class="note">原文の候補を独立審査に送りました。結果は自動で更新されます。</div>':
  c.thinking?'<div class="note">相談内容を読んでいます…</div>':"";
 const members=user()?"発散役　·　収束役":"分析・提案役";
 return `<div class="talkhead"><div><h2>${user()?"注文の相談":"改善の相談"}</h2><div class="team">あなた　·　${members}　<span class="badge">${data.ai?"ローカル AI":"規則案内"}</span></div></div>${tag(c.status)}</div>
 <div class="scroll"><div class="chatbody">${messages||welcome(c)}${current}${!editing(c)?`<section class="box"><div class="spread"><h3>進捗</h3>${tag(c.status)}</div>${timeline(c)}${buttons(c)}</section>`:""}</div></div>
 <div class="compose"><form class="composer" id="speak"><textarea aria-label="メッセージ" maxlength="700" rows="2" ${pending?"disabled":""} placeholder="${pending?"独立審査の終了後に相談できます":editing(c)?"目的や相談したいことを入力…":"進捗や検査結果を相談…"}">${esc(typing)}</textarea><div class="spread"><div class="row">
 ${user()&&editing(c)?btn("upload","添付","ghost","file",on):""}
 <select id="speaker" aria-label="相談相手" ${pending?"disabled":""}>${opts(user()?{auto:"自動で指名",expand:"発散役",narrow:"収束役"}:{analyst:"分析・提案役"},addressed)}</select></div>
 <button class="primary send" aria-label="送信" ${on?"disabled":""}>送信${icon("send")}</button></div></form>
 <small>対話は提案のみです。正式な操作には確認が必要です。</small></div>`;
}
function timeline(c){
 return `<ul class="timeline">${c.history.map(r=>`<li>${esc(words[r.action]||r.action)}　<small>${esc(roles[r.role])}${r.decision?" "+esc(r.actor)+" · v"+r.decision.revision:""} · ${new Date(r.at/1e6).toLocaleTimeString("ja-JP")}</small></li>`).join("")}</ul>`;
}
function buttons(c){
 let s=c.status, keys=[];
 if(user()){
  if(c.invalidated)keys=["change"];
  else if(["Queued","Running","Checking","AwaitingQA"].includes(s))keys=["cancel"];
  else if(s==="Delivered")keys=["download","review"];
  else if(["Accepted","Conditional","Changed"].includes(s))keys=["download","change"];
  else if(["Blocked","Cancelled","Exhausted"].includes(s))keys=["change"];
  if(s==="Accepted"&&folio(c)&&c.share===true)keys.push("withdraw");
 }else keys=({Reviewed:["adopt","reject"],Adopted:["apply","reject"],Active:["measure","rollback"],Measured:["rollback"]})[s]||[];
 return `<div class="actions">${keys.map(k=>btn(k,k==="download"?"納品を取得":words[k],
 ["cancel","reject","rollback","withdraw"].includes(k)?"danger":"primary",k==="download"?"down":"",!!c.thinking||(data.site.stopped&&k!=="withdraw"))).join("")}</div>`;
}
function facts(s){
 const meter=(k,v)=>`<div><small>${k}</small><b>${esc(v)}</b></div>`;
 const labels=x=>Object.entries(x).map(([k,v])=>(k==="Delivered"?"納品済み":states[k]||outcomes[k]||k)+" "+v).join("　")||"記録なし";
 return `<div class="meter">${meter("納品 / 生産",s.delivered+" / "+s.trials)}${meter("手直し",s.rework+" 回")}${meter("設備呼出",s.calls+" 回")}${meter("検収",s.reviews+" 件")}</div>
 <dl>${pair("完了した実行の内訳",labels(s.outcomes))}${pair("計測時間・推論消費",`${(s.busy_ms/1000).toFixed(2)} 秒 · ${s.tokens} トークン`)}
 ${s.citation_checks||s.citation_reuse?pair("引用の新規判定 / 継承",s.citation_checks+" 件 / "+s.citation_reuse+" 件"):""}
 ${pair("検収の内訳",labels(s.accepted))}${pair("適合 / 目的達成 / 満足度",`${s.fit} 件 / ${s.useful} 件 / ${s.satisfaction??"—"}`)}</dl><small>集計参照 ${esc(s.source.slice(0,12))}</small>`;
}
function contract(c,detail=false){
 const d=c.draft,k=c.check,a=d.attachment;
 const fields=user()?`${pair("要求事項",d.request)}${a?`<div class="attach">${icon("file")}<span>${esc(a.name)} · ${a.size} B</span></div><div class="code">${esc(a.sha256)}</div>`:pair("資料","添付してください")}
 ${k?pair("業務",data.catalog.find(x=>x.kind===k.kind)?.title):""}${pair("成果物",k?.products.join(" ・ ")||"受理チェック後に表示")}${pair("完成条件",k?.criteria.join("\n")||"未確認")}
 ${pair("予算・期限",d.seconds+" 秒以内　"+(d.deadline?new Date(d.deadline).toLocaleString("ja-JP"):"期限指定なし"))}
 ${pair("対象外",d.excluded||"追加の成果物なし")}${pair("仮定",d.assumptions||"添付版を使用")}${pair("未決事項",d.open||"なし")}
 ${pair("将来候補",d.future.join("\n")||"なし")}${detail?pair("検収・中止条件","合意条件と目的達成を別々に評価。期限・上限超過または中止の確定時は未提供。"):""}`
 :`${Object.entries({hypothesis:"実験で検証する仮説",scope:"変更範囲",baseline:"対照",candidate:"試験候補",metric:"評価指標",threshold:"採用条件",budget:"資源枠",isolation:"実験環境",stop:"停止条件"}).map(([key,label])=>pair(label,d.trial[key])).join("")}${pair("実績の参照",c.facts.source)}${detail?facts(c.facts):""}`;
 return `<dl>${pair("目的・期待する価値",d.goal)}${fields}${pair("検討メモ（参考）",d.note||"なし")}</dl>`;
}
function effects(c){
 if(!c.experiment)return "";
 const result=c.experiment, card=(label,x)=>pair(label,`${x.strategy}　${x.calls} 呼出 / 手直し ${x.rework} 回 / ${(x.elapsed_ns/1e6).toFixed(1)} ms`);
 return `<div class="note"><b>${result.eligible?"独立検証合格":"採用条件未達"}</b>${card("対照",result.before)}${card("候補",result.after)}
 <div class="code">${esc(result.evidence)}</div>${(c.effects||[]).map(x=>card(`設置版 ${x.generation} · ${x.matched?"一致":"要確認"}`,x)).join("")}</div>`;
}
function reviewPanel(){
 if(!canReview())return "";
 const summary=data.effort;
 const stats=summary?`<details><summary>審査実績</summary><dl>
  ${pair("審査した注文",`${summary.sessions} 件`)}
  ${pair("審査の確定",`${summary.human_sessions} 回（うち一括 ${summary.group_count} 回）`)}
  ${pair("注文別の判定項目",`${summary.votes} 件`)}
  ${pair("入力した判定",`${summary.human_votes} 件（うち否 ${summary.human_negative} 件）`)}
  ${pair("候補の文字数",`${summary.human_candidate_chars} 字`)}
  ${pair("原文の文字数",`${summary.human_source_chars} 字`)}
  </dl></details>`:"";
 const groups=(data.batches||[]).map((card,i)=>{
  const uses=card.checks.reduce((n,c)=>n+c.uses.length,0);
  return `<div class="note"><strong>${esc(card.title)}</strong>
   <p>${card.members.length} 件で延べ ${uses} 項目。一括審査では ${card.checks.length} 項目を判定します。</p>
   ${btn("batch:"+i,"共通の候補をまとめて審査","full","book",data.site.stopped)}</div>`;
 }).join("");
 return `<section class="box"><div class="spread"><h2>文書の独立審査</h2>${btn("refreshQA","更新","tiny")}</div>
  <div class="actions">${btn("rubrics",`審査待ちを確認（${data.rubrics.length}件）`,"primary full","book",data.site.stopped||!data.rubrics.length)}</div>
  ${groups}${stats}</section>`;
}
function side(c){
 const edit=editing(c), on=busy(c)||data.site.stopped;
 const run=c.runs?.at(-1);
 return `${reviewPanel()}
 ${!user()?`<section class="box"><div class="spread"><h2>工場状態</h2><span class="badge">${data.site.strategy} · v${data.site.generation}</span></div>${facts(data.stats)}</section>`:""}
 <section class="box"><div class="spread"><h2>${user()?"注文":"改善"}${edit?"ドラフト":"契約"}</h2>${edit?btn("edit","編集","tiny","edit",on):tag(c.status)}</div>
 <small>記録 v${c.rev}　${esc(c.id.slice(0,10))}</small>
 ${c.reason&&c.status!=="Reviewed"?`<div class="note warn">${esc(c.reason)}</div>`:""}
 ${c.check&&edit?`<div class="note">条件を確認しました。${user()?"受理可能です。":"実験を申請できます。"}</div>`:""}
 ${folio(c)&&c.status==="Accepted"?`<div class="note">${c.withdrawn?"再利用の許可を撤回しました。":c.share?"条件が一致するご自身の注文に限り、検証済みの引用を再利用できます。":"この注文からの引用の再利用は許可されていません。"}</div>`:""}
 ${run?.status?`<div class="note"><b>納品版 ${c.runs.length}　${c.invalidated?"再取得停止":run.sha256?"QA 合格・出荷許可済み":"提供なし"}</b><br>${run.calls??"—"} 呼出　${run.wall_ns?(run.wall_ns/1e9).toFixed(2)+" 秒":""}${run.assessments!=null?`<br>新規判定 ${run.assessments} 件 ・ 継承 ${run.reused} 件`:""}<div class="code">${esc(run.sha256)}</div></div>`:""}
 ${effects(c)}${edit?`<div class="actions">${user()?btn("upload","資料を添付","","file",on)+btn("catalog","能力カタログ","","book",on):""}
 ${btn("check",user()?"受理可能性を確認":"実績と実験条件を確認",c.check?"full":"primary full","check",on)}
 ${c.check?btn(user()?"go":"experiment",user()?"生産 GO を確認":"実験 GO を確認","primary full","arrow",on):""}</div>`:buttons(c)}
 ${edit?contract(c):`<details><summary>凍結した契約</summary>${contract(c,true)}<div class="code">${esc(c.frozen)}</div></details>`}
 ${edit&&user()?btn("future","将来候補を追加","tiny","plus",on):""}
 ${c.feedback.map(f=>`<div class="note">${outcomes[f.outcome]} · v${f.revision}　評価 ${f.score}/5<br>適合 ${f.fit?"○":"×"}　目的達成 ${f.useful?"○":"×"}<br>${esc(f.note)}</div>`).join("")}</section>
 <section class="box"><h3>正式な記録</h3>${c.history.length?timeline(c):"<small>まだ承認操作はありません。</small>"}</section>`;
}
function render(){
 const c=draft();
 if(!c){if(!waiting)act("new");return}
 if(activeId!==c.id){
  activeId=c.id;typing="";addressed=user()?"auto":"analyst";
 }
 const latched=data.site.stopped;
 const threads=data.threads.map(t=>`<button class="thread ${c.id===t.id?"active":""}" data-do="thread:${t.id}"><strong>${esc(t.title||"新しい相談")}</strong>${tag(t.status)}</button>`).join("");
 const stop=latched?"resume":"stop";
 root.innerHTML=`<header>
 <div class="row"><button type="button" class="mobile-open ghost" data-do="menu" aria-label="履歴">${icon("menu")}</button>${brand}
 <div class="modes">${auth.roles.map(r=>btn("role:"+r,roles[r],auth.role===r?"active":"")).join("")}</div></div>
 <div class="row"><span class="badge desktop ${latched?"warn":"good"}"><i class="dot"></i>試験環境 · ${latched?"停止中":"運転中"}</span>
 ${user()?(latched?tag("停止中"):""):btn(stop,words[stop],"danger tiny")}
 <span class="user">${esc(auth.actor)}</span><button type="button" class="ghost" aria-label="ログアウト" data-do="logout">${icon("out")}</button></div></header>
 <div class="mobile"><div class="tabs">${btn("tab:talk","対話",tab==="talk"?"active":"","chat")}${btn("tab:side",editing(c)?"ドラフト":"契約・進捗",tab==="side"?"active":"","file")}</div></div>
 <div class="layout ${tab}"><nav>${btn("new","新しい相談","full primary","plus")}
 ${user()?btn("catalog","能力カタログ","ghost full","book"):""}
 <h3>${user()?"相談と注文":"相談と改善"}</h3>${threads}
 ${btn("refresh","状態を更新","full ghost")}</nav><main>${discussion(c)}</main><aside>${side(c)}</aside></div>`;
 const talk=$("#speak"), box=talk.querySelector("textarea");
 box.oninput=()=>typing=box.value;
 $("#speaker").onchange=e=>addressed=e.target.value;
 talk.onsubmit=e=>{
  e.preventDefault();
  if(!busy(c)&&!data.site.stopped&&box.value.trim()) act("chat",{message:box.value,addressed:$("#speaker").value},c);
 };
 box.onkeydown=e=>{if((e.metaKey||e.ctrlKey)&&e.key==="Enter"&&!e.isComposing)talk.requestSubmit()};
 $(".scroll").scrollTop=$(".scroll").scrollHeight;
 poll();
}
function sheet(title,contents,submit="",run=null){
 dlg.innerHTML=`<div class="spread"><h2>${esc(title)}</h2>${btn("close","閉じる","ghost","close")}</div>
 <form class="stack">${contents}${submit?`<div class="foot">${btn("close","戻る")}<button id="confirm" type="submit" class="primary">${esc(submit)}</button></div>`:""}</form>`;
 dlg.querySelector("form").onsubmit=e=>{
  e.preventDefault();
  const fields=Object.fromEntries(new FormData(e.target));
  dlg.close();if(run)run(fields);
 };
 dlg.showModal();dlg.scrollTop=0;
}
const area=(key,label,value="",required=false)=>`<label>${label}<textarea rows="2" name="${key}" maxlength="500" ${required?"required":""}>${esc(value)}</textarea></label>`;
function edit(c){
 const d=c.draft;
 const extra=user()?area("request","要求事項（Core が実行する範囲）",d.request)+area("excluded","対象外",d.excluded)+area("assumptions","仮定",d.assumptions)+area("open","未決事項（空欄で合意可能）",d.open)+
 `<label>生産予算（秒）<input name="seconds" type="number" value="${d.seconds}" required min="1" max="600"></label>
 <label>期限（任意・時差を明記）<input name="deadline" value="${esc(d.deadline)}" placeholder="2030-01-01T18:00:00+09:00"></label>`:"";
 sheet("ドラフトを編集",area("goal","目的・期待する価値",d.goal)+extra+area("note","検討メモ（参考）",d.note),"保存",fields=>{
  if(user())fields.seconds=Number(fields.seconds);
  act("save",{fields},c);
 });
}
function catalog(){
 const c=draft();
 const examples=Object.entries(data.samples).map(([k,t])=>btn("sample:"+k,t,"","file",!editing(c)||busy(c))).join("");
 sheet("能力カタログ",`<section class="box"><h3>発注例から始める</h3><p class="muted">選択した例の資料と要求事項でドラフトの該当欄を置き換えます。</p><div class="actions">${examples}</div></section>`+
 data.catalog.map(x=>`<section class="box"><div class="spread"><h3>${esc(x.title)}</h3><small>${esc(x.formats.join(" / "))}</small></div><p>${esc(x.description)}</p><dl>${pair("必要条件",x.limits.join(" ・ "))}${x.blocked.length?pair("受理不可",x.blocked.join(" ・ ")):""}</dl></section>`).join(""));
}
function reviewQueue(){
 if(!canReview()||data.site.stopped)return;
 const cards=data.rubrics;
 sheet("独立審査待ち",cards.map((card,i)=>`<section class="box">
  <h3>${esc(card.title)}</h3>
  <small>審査期限　${esc(new Date(card.until*1000).toLocaleString("ja-JP"))}　·　v${esc(card.rev)}</small>
  <div class="actions">${btn("rubric:"+i,"原文と候補を確認","full","arrow")}</div></section>`).join(""));
 // Bind the visible queue, even if the background refresh changes its order.
 dlg.querySelectorAll('[data-do^="rubric:"]').forEach((button,i)=>{
  button.onclick=event=>{
   event.stopPropagation();
   dlg.close();
   if(canReview()&&!data.site.stopped)attestation(cards[i]);
  };
 });
}
function reviewSources(card){
 const sources=new Map(card.sources.map(s=>[s.id,s]));
 const quote=id=>{
  const s=sources.get(id);
  return `<div class="note"><strong>${esc(id)}　${esc(s.origin)}</strong><p class="block">${esc(s.text)}</p></div>`;
 };
 const context=`<h3>${esc(card.title)}</h3><p class="block">${esc(card.request)}</p>
  <details><summary>全原文を参照（${sources.size}件）</summary>${card.sources.map(s=>quote(s.id)).join("")}</details>`;
 return {context,quote};
}
function vote(name,id,extra=""){
 return `<label>${esc(id)} はこの問いに直接答えますか
  <select name="${name}" data-source="${esc(id)}" ${extra} required>
   <option value="" disabled selected>判定してください</option>
   <option value="yes">はい、根拠になる</option>
   <option value="no">いいえ、または判断できない</option>
  </select>
 </label>`;
}
function batchReview(card){
 if(!canReview()||!card||data.site.stopped)return;
 const {context,quote}=reviewSources(card);
 const cards=card.members.map(m=>data.rubrics.find(r=>r.pin===m.pin && r.id===m.id));
 if(cards.some(c=>!c))return;
 const indices=cards.map((c,i)=>{
  const ids=c.sources.map(s=>card.sources.find(t=>t.origin===s.origin && t.text===s.text).id);
  return `<p>注文 ${i+1} の資料順（注文 1 の番号）　${ids.map(esc).join(" → ")}</p>
   <p>設問順　${c.sections.map(q=>esc(q.heading)).join(" → ")}</p>`;
 }).join("");
 const members=card.members.map((m,i)=>`<div class="note">
  <strong>注文 ${i+1}　v${esc(m.rev)}</strong>　${esc(m.id)}
  <p>審査期限　${esc(new Date(m.until*1000).toLocaleString("ja-JP"))}</p>
  <div class="code">${esc(m.pin)}</div></div>`).join("");
 const checks=card.checks.map((check,i)=>{
  const uses=check.uses.map(u=>`注文 ${esc(u.order)} の設問 ${esc(u.section)}（${esc(u.source)}）`);
  return `<section class="box"><h3>${i+1}. ${esc(check.heading)}</h3>
   <p class="block">${esc(check.question)}</p>${quote(check.source)}
   <p>判定の適用先　${uses.join("、")}</p>${vote("group-"+i,check.source)}</section>`;
 }).join("");
 sheet("引用候補の一括審査",`<section class="box">${context}
  <p>原文と候補は注文 1 の資料番号で表示します。適用先には各注文での設問と資料の番号を示します。</p>
  <details><summary>各注文の資料順と設問順を照合する</summary>${indices}</details>
  ${members}<small>一括審査の版</small><div class="code">${esc(card.pin)}</div></section>
  <p>各判定を記載の適用先すべてに使います。注文によって読み方が異なる場合や差し戻す場合は、閉じて「審査待ちを確認」から個別に審査してください。</p>
  <p>確定後は再回答できません。品質検査と出荷の判定は注文ごとに行います。</p>${checks}`,
  words.batch,fields=>{
   if(!canReview()||data.site.stopped)return;
   // The dialog is bound to the original members, regardless of queue refreshes.
   const flags=card.checks.map((_,i)=>fields["group-"+i]==="yes");
   act("batch",{pin:card.pin,members:card.members,flags});
  });
}
function attestation(card){
 const {context:sourceContext,quote}=reviewSources(card);
 const votes=[];
 const sections=card.sections.map((section,i)=>{
  const fixed=card.fixed[`q${i+1}`];
  let rows;
  if(fixed)rows=`<span class="badge good">検証済みの引用を継承</span>${quote(fixed.id)}`;
  else{
   const names=card.offers[i].map((id,j)=>`vote-${i}-${j}`);
   votes.push(names);
   rows=card.offers[i].map((id,j)=>quote(id)+vote(names[j],id,`data-section="${i}"`)).join("");
  }
  return `<section class="box"><h3>${i+1}. ${esc(section.heading)}</h3><p class="block">${esc(section.question)}</p>${rows}</section>`;
 }).join("");
 const context=`<section class="box">${sourceContext}
  <small>審査期限　${esc(new Date(card.until*1000).toLocaleString("ja-JP"))}　·　v${esc(card.rev)}</small>
  <div class="code">${esc(card.pin)}</div></section>`;
 sheet("引用候補の独立審査",context+
  "<p>対象・時期・決定の有無を確かめ、候補ごとに判定してください。複数が適合する場合はそれぞれ「はい」を選べます。確定後の再回答はできません。</p>"+
  sections+btn("returnQA","継承分を含め、注文全体を差し戻す","danger"),words.attest,fields=>{
   if(!canReview()||data.site.stopped)return;
   const flags=votes.map(row=>row.map(key=>fields[key]==="yes"));
   act("attest",{flags},card);
  });
 dlg.querySelector('[data-do="returnQA"]').onclick=event=>{
  event.stopPropagation();
  dlg.close();
  sheet("独立審査で差戻し",`<p>${esc(card.title)} の生産を止めます。この審査版を再開することはできません。</p>`,words.veto,()=>act("veto",{},card));
 };
}
function formal(cmd,c){
 const target=["stop","resume"].includes(cmd)?data.site:c;
 const help={go:"下記の要求事項・資料と完成条件を凍結し、実際にCoreへ発注します。目的や検討メモは追加の成果物を確約しません。",
  change:"元の合意を保ち、変更点を未決事項として別のドラフトを作ります。再度のGOが必要です。",
  cancel:"この注文だけを中止し、未確定物を提供対象から外します。",
  withdraw:"この注文の引用の再利用を停止し、これに依存する進行中の注文も止めます。依存する納品の再取得と検収はできなくなります。過去の記録は残ります。",
  review:"検収結果を記録します。不適合は同じ合意で再生産し、要求変更は別のドラフトを作ります。",
  experiment:"下記の改善契約で隔離実験と独立検証を開始します。採用と反映は別途承認します。",
  adopt:"検証結果を再照合して採用を確定します。まだ運転設定は変わりません。",
  apply:"この試験環境で、新規の開発票注文に反映します。既存の合意は保持します。",
  measure:"試験設定で同一の評価資料を再生産し、品質と設備消費を照合します。",
  rollback:"試験設定を元に戻し、元の方式で再生産して照合します。",
  stop:"全体の受注・生産・提供を停止し、処理中の案件を中断します。再開後の自動再実行はありません。",
  resume:"この試験環境の停止を解除します。中断済みの案件を別途確認してください。",
  reject:"今回の改善案を閉じます。運転設定は変更しません。"};
 if(!help[cmd])return;
 let extra="";
 if(cmd==="go"&&folio(c))extra=`<label class="box"><span><input type="checkbox" name="consent" required></span>
  独立審査のため、添付した依頼・設問・原文を審査権限のある管理者に開示することに同意します。
  <small>ご自身の注文が同時に審査待ちの場合、同じ依頼・資料に対する共通の設問と引用候補を同じ管理者がまとめて審査することがあります。最終検査は注文ごとに行い、この同意だけで将来の再利用は許可されません。</small>
  <small>会話や検討メモは開示しません。過去にご自身が許可した引用は、条件が一致する場合に限り利用します。審査待ちも予算時間に含みます。今回の引用の再利用は検収時に別途選べます。</small></label>`;
 if(cmd==="review"){
  const yesno={yes:"はい",no:"いいえ"};
  extra=`<label>結果<select name="outcome">${opts(outcomes)}</select></label>
   <label>完成条件に適合した<select name="fit">${opts(yesno)}</select></label>
   <label>目的を達成した<select name="useful">${opts(yesno)}</select></label>
   <label>満足度（5段階）<input name="score" type="number" min="1" max="5" required></label>`+area("note","理由・条件・変更点（受入以外は必須）");
  if(folio(c))extra+=c.shareable===false?
   '<small>継承した引用を含む納品からは、次の注文に引用を引き継げません。</small>':
   `<label class="box"><span><input type="checkbox" name="share"></span>
    この注文で検証した引用を、条件が一致する自分の次回以降の注文で再利用することを許可する（任意）
    <small>「受入」で、完成条件と目的達成がどちらも「はい」の場合に選べます。許可は後で撤回できます。</small></label>`;
 }else if(["change","reject"].includes(cmd))extra=area("note","理由・変更点","",true);
 const detail=["go","experiment","adopt","apply"].includes(cmd)?contract(c,true)+effects(c):target===c?
  `<dl>${pair("目的",c.draft.goal)}${pair("合意版",c.frozen)}${user()?pair("対象納品版",`${c.runs.length}　${c.runs.at(-1)?.sha256||"未確定"}`):effects(c)}</dl>`:"";
 sheet(words[cmd]+" の確認",`<p>${help[cmd]}</p><div class="box">${esc(auth.actor)} · ${roles[auth.role]}　${target.id}　v${target.rev}<div class="code">${esc(target.pin)}</div>${detail}</div>`+extra,words[cmd],f=>{
  if(cmd==="go"&&folio(c))f.consent=f.consent==="on";
  if(cmd==="review"){
   f.score=Number(f.score);f.fit=f.fit==="yes";f.useful=f.useful==="yes";
   if(folio(c))f.share=f.share==="on";
  }
  act(cmd,f,target);
 });
 if(cmd==="review"&&folio(c)&&c.shareable!==false){
  const fields=dlg.querySelector("form").elements;
  const update=()=>{
   fields.share.disabled=fields.outcome.value!=="accept"||fields.fit.value!=="yes"||fields.useful.value!=="yes";
   if(fields.share.disabled)fields.share.checked=false;
  };
  for(const key of ["outcome","fit","useful"])fields[key].onchange=update;
  update();
 }
}
async function dispatch(key){
 const [cmd,arg]=key.split(":"), c=draft();
 if(cmd==="close"){dlg.close();return}
 if(waiting||!c)return;
 if(cmd==="menu"){$("nav").classList.toggle("open");return}
 $("nav").classList.remove("open");
 if(cmd==="logout"){await api("logout",{});auth=null;login();return}
 if(cmd==="role"){
  if(arg!==auth.role){
   clearTimeout(timer);auth=await api("switch",{role:arg});clearSession();
  }
  return refresh();
 }
 if(cmd==="refresh"||cmd==="refreshQA")return refresh(c.id);
 if(cmd==="rubrics")return reviewQueue();
 if(cmd==="batch")return batchReview(data.batches?.[arg]);
 if(cmd==="tab"){tab=arg;return render()}
 if(cmd==="thread"){tab="talk";return refresh(arg)}
 if(cmd==="focus"){addressed=arg;$("#speaker").value=arg;$("#speak textarea").focus();return}
 if(cmd==="catalog")return catalog();
 if(cmd==="edit")return edit(c);
 if(cmd==="sample"){dlg.close();return act(cmd,{sample:arg},c)}
 if(cmd==="upload"){
  const file=$("#file");file.value="";
  file.onchange=async()=>{
   try{
    const f=file.files[0];if(!f)return;
    if(f.size>2000000)throw Error("資料は2 MB以内です");
    const bytes=new Uint8Array(await f.arrayBuffer());
    let s="";for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));
    await act("upload",{filename:f.name,data:btoa(s)},c);
   }catch(e){tell(e.message)}
  };
  file.click();return;
 }
 if(cmd==="download"){
  const resp=await api("download?id="+c.id+"&version="+c.runs.length,null,true);
  const a=document.createElement("a");a.href=URL.createObjectURL(resp);a.download=c.runs.at(-1).filename;a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),10000);return;
 }
 if(cmd==="use")return act(cmd,{index:Number(arg)});
 if(cmd==="future"||cmd==="candidate")return sheet("将来候補に保存",area("text","今回の生産対象から分けて記録",arg?c.chat[Number(arg)].text:"",true),"保存",f=>act("future",f,c));
 if(["check","new"].includes(cmd))return act(cmd);
 formal(cmd,c);
}
document.addEventListener("click",e=>{
 const key=e.target.closest("button[data-do]")?.dataset.do;
 if(key)dispatch(key).catch(err=>tell(err.message));
});
api("session").then(s=>{auth=s;return refresh()}).catch(()=>login());
