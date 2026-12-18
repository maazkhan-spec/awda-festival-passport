// Verify exact historic sample recovery, explicit storage behavior, and refusal boundaries.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
const source=readFileSync(new URL("../site/assets/app.js",import.meta.url),"utf8");
const key="awda.v1";
const ids=["demo-honey","demo-dates","demo-sadu"];
function state(code="AW-122222NaN"){
  return {
    visitor:"local-fixture", stamps:ids.map((id,i)=>({id,t:i+1,p:{id,demo:i===1?true:1,n:"Sample"}})),
    tickets:[{tier:0,t:23,opens:31,closes:71,code,unknown:["preserve"]},{tier:1,t:71,opens:92,closes:94,code:"AW-2ZZZZZJC"}],
    orders:[{id:"historic-fixture",ref:"keep-order"}], kept:[{id:"earlier-fixture"}],
    city:"private fixture", drafts:{unsent:"do not touch"}, extra:[0,null,{a:"unchanged"}]
  };
}
function harness(value){
  const data=new Map(), writes=[];
  data.set(key,JSON.stringify(value));data.set("other-fixture","untouched");
  const controls={throwOnRead:false,throwOnWrite:false,ignoreWrite:false,changedRead:0,reads:0};
  const localStorage={
    getItem(k){
      if(controls.throwOnRead)throw Error("closed");
      if(k===key && ++controls.reads===controls.changedRead){const p=JSON.parse(data.get(k));p.changed="other tab";data.set(k,JSON.stringify(p));}
      return data.get(k)??null;
    },
    setItem(k,v){
      if(controls.throwOnWrite)throw Error("closed");
      writes.push([k,v]);
      if(!controls.ignoreWrite)data.set(k,v);
    }
  };
  const c={window:{crypto:{getRandomValues:a=>a.fill(31)}},navigator:{language:"en"},location:{protocol:"http:"},localStorage};
  vm.runInNewContext(source,c);
  return {A:c.window.AWDA,data,writes,controls};
}
const mappings=[["AW-122222NaN","AW-122222PM"],["AW-1222232undefined","AW-122223XM"],["AW-132222undefined2","AW-132222R2"]];
for(const [legacy,valid] of mappings){
  const existing=state(legacy), h=harness(existing), plan=h.A.planSampleCodeRepair(existing);
  assert.equal(plan?.before,legacy); assert.equal(plan?.after,valid);
  assert.equal(h.A.checkTicket(legacy),null);
  assert.equal(h.writes.length,0);
  assert.equal(h.A.repairStoredSampleCode(legacy).status,"repaired");
  const expected=structuredClone(existing);expected.tickets[0].code=valid;
  assert.deepEqual(JSON.parse(h.data.get(key)),expected);
  assert.equal(h.data.get("other-fixture"),"untouched");
  assert.equal(h.A.checkTicket(valid)?.tier,0);
  assert.equal(h.writes.length,1);
  assert.equal(h.A.repairStoredSampleCode(legacy).status,"changed");
  assert.equal(h.writes.length,1);
}
const alterations=[
  s=>s.stamps.pop(),
  s=>{s.stamps[1]={...s.stamps[0]};},
  s=>s.stamps.push({...s.stamps[0]}),
  s=>{s.stamps[1].p.id="other-stall";},
  s=>{s.stamps[1].p.demo=0;},
  s=>{s.stamps[1].p.demo="1";},
  s=>{s.tickets[0].tier="0";},
  s=>{s.tickets[0].tier=2;},
  s=>s.tickets.push({...s.tickets[0]}),
  s=>{s.tickets[0].t="not a stored timestamp";},
  s=>{s.tickets[0].opens=80;},
];
for(const change of alterations){
  const input=state();change(input);
  const h=harness(input);
  assert.equal(h.A.planSampleCodeRepair(input),null);
  assert.equal(h.A.repairStoredSampleCode("AW-122222NaN").status,"changed");
  assert.equal(h.writes.length,0);
}
for(const code of ["AW-1ZZZZZNaN","AW-1222222undefined","AW-132222NaN","AW-122223NaN",
  "AW-1ZZZZZ7Y","AW-122222PM","AW-122222QQ","AW-222222NaN","aw-122222NaN","AW-122222NaN\n"]){
  const input=state(code),h=harness(input);
  assert.equal(h.A.planSampleCodeRepair(input),null,code);
  assert.equal(h.A.repairStoredSampleCode(code).status,"changed",code);
  assert.equal(h.writes.length,0,code);
}
const late=harness(state());
const newer=state();newer.orders.push({ref:"concurrent order"});newer.city="newer draft";
late.data.set(key,JSON.stringify(newer));
assert.equal(late.A.repairStoredSampleCode("AW-122222NaN").status,"repaired");
newer.tickets[0].code="AW-122222PM";
assert.deepEqual(JSON.parse(late.data.get(key)),newer);

const changed=harness(state("AW-1222232undefined"));
assert.equal(changed.A.repairStoredSampleCode("AW-122222NaN").status,"changed");
assert.equal(changed.writes.length,0);
for(const property of ["throwOnRead","throwOnWrite","ignoreWrite"]){
  const h=harness(state());h.controls[property]=true;
  assert.equal(h.A.repairStoredSampleCode("AW-122222NaN").status,"failed");
  assert.equal(JSON.parse(h.data.get(key)).tickets[0].code,"AW-122222NaN");
}
const race=harness(state());race.controls.changedRead=2;
assert.equal(race.A.repairStoredSampleCode("AW-122222NaN").status,"changed");
assert.equal(race.writes.length,0);
assert.equal(JSON.parse(race.data.get(key)).changed,"other tab");
const invalid=harness(state());invalid.data.set(key,"invalid JSON fixture");
assert.equal(invalid.A.repairStoredSampleCode("AW-122222NaN").status,"failed");
assert.equal(invalid.writes.length,0);
console.log("Sample-code repair: exact old variants, strict stamp/ticket scope, unchanged other data, invalid/tampered refusal, storage denial and race passed.");
