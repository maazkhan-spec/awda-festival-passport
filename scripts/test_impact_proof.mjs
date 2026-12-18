// Exercises the exact Impact-page JS, translator, and CSV parser offline.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
const read = p => readFileSync(new URL("../site/" + p, import.meta.url), "utf8");
const impact=read("impact.html"), pitch=read("pitch.html"), app=read("assets/app.js"), lang=read("assets/i18n.js");
const executable = impact.match(/<script>([\s\S]+?)<\/script>/)[1];
const scope={window:{}};
vm.runInNewContext(lang,scope);
const strings=scope.window.AWDA_I18N;
const parseCSV=vm.runInNewContext("(" + app.slice(app.indexOf("  function parseCSV("),app.indexOf("  async function ledger(")).trim() + ")");
const header="date,type,producer,town,rafeeq,aed,evidence,note";
const syntheticRows=[
  "2035-12-18,reorder,P01,liwa,,20.50,synthetic-reorder.txt,\"fictional, test only\"",
  "2035-12-18,ticket_redeemed,P02,liwa,,0,synthetic-redemption.txt,fictional test only",
  "2035-12-18,keep,P03,liwa,,0,,fictional test only",
  "2035-12-18,rafeeq_joined,,liwa,R-2345,,,fictional test only"
];
const exercise=async reply=>{
  let locale="en";
  const targets=new Map(), listeners=new Map(), requests=[];
  const q=name=>{
    if(!targets.has(name)) targets.set(name,{textContent:"",innerHTML:""});
    return targets.get(name);
  };
  const AWDA={
    shell(){}, parseCSV,
    aed(v){return "AED " + v;},
    esc(v){return String(v);},
    town(v){return v;},
    t(key, values={}){
      let t=strings[locale][key];
      assert.notEqual(t,undefined,key);
      for(const [i,v] of Object.entries(values)) t=t.replaceAll("{"+i+"}",String(v));
      return t;
    }
  };
  // Model the initial HTML rather than letting an empty DOM hide a fake default zero.
  q("#v").textContent = "—";
  vm.runInNewContext(executable,{
    window:{AWDA},
    document:{querySelector:q,addEventListener:(type,fn)=>listeners.set(type,fn)},
    fetch(url,opts) { requests.push([url,opts.cache]); return Promise.resolve().then(reply); }
  });
  assert.equal(q("#field-state").textContent,strings.en["im.ledgerLoading"]);
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(requests,[["data/ledger.csv","no-cache"]]);
  return {q,switchLang(){
    locale="ar";
    listeners.get("awda:lang")();
    return q("#field-state").textContent;
  }};
};
const empty=await exercise(()=>({ok:true,text:()=>header+"\n"}));
assert.match(empty.q("#field-state").textContent,/reorders \(0\), redeemed tickets \(0\)/);
assert.match(empty.switchLang(),/إعادة الطلب \(0\)/);
assert.equal(empty.q("#v").textContent,"AED 0");
const synthetic=await exercise(()=>({ok:true,text:()=>header+"\r\n"+syntheticRows.join("\r\n")}));
assert.match(synthetic.q("#field-state").textContent,/reorders \(1\), redeemed tickets \(1\)/);
assert.equal(synthetic.q("#v").textContent,"AED 20.5");
for(const reply of [
  ()=>({ok:false,text:()=>header}),
  ()=>({ok:true,text:()=>"<html>unexpected response</html>"}),
  ...[
    "2035-12-18,reorder",
    "not-really-a-row",
    ",,,,,,,",
    "2035-12-18,not_an_event,P01,liwa,,,,",
    "2035-02-31,reorder,P01,liwa,,20.50,synthetic-reorder.txt,",
    "2035-12-18,reorder,,liwa,,20.50,synthetic-reorder.txt,",
    "2035-12-18,reorder,P01,liwa,,0,synthetic-reorder.txt,",
    "2035-12-18,reorder,P01,liwa,,20.50,,",
    "2035-12-18,reorder,P01,liwa,,20.50,synthetic-reorder.txt,,extra",
    '2035-12-18,reorder,P01,liwa,,20.50,synthetic-reorder.txt,"unfinished',
    '2035-12-18,reorder,P01,liwa,,20.50,synthetic-reorder.txt,"finished"broken'
  ].map(row=>()=>({ok:true,text:()=>header+"\n"+row})),
  ()=>{ throw new Error("offline"); }
]){
  const result=await exercise(reply);
  assert.equal(result.q("#field-state").textContent,strings.en["im.ledgerUnavailable"]);
  assert.equal(result.q("#v").textContent,"—");
  assert.equal(result.switchLang(),strings.ar["im.ledgerUnavailable"]);
}
assert.match(impact,/id="evidence"/);
assert.match(impact,/README\.md#L41-L45/);
assert.doesNotMatch(impact,/test_log\.csv|mailto:|wa\.me/);
assert.match(pitch,/<div class="nav"><a href="impact\.html#evidence">Evidence<\/a>/);
assert.match(pitch,/\.nav\{display:none\}/);
console.log("Impact evidence checks passed: exact script/CSV parser, empty and future synthetic counts, failure vs zero, Arabic update, scoped pitch and public aggregate links.");
