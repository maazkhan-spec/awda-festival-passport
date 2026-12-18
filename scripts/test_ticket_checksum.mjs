// Test real public sample code generation and legacy compatibility, without browser data.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
const source=readFileSync(new URL("../site/assets/app.js",import.meta.url),"utf8");
const ALPH="23456789ABCDEFGHJKLMNPQRSTUVWXYZ";
const dom={window:{crypto:{getRandomValues:a=>a.fill(0)}},navigator:{language:"en"},location:{protocol:"http:"}};
vm.runInNewContext(source,dom);
const A=dom.window.AWDA;

const state={stamps:[{id:"fixture1"},{id:"fixture2"},{id:"fixture3"},{id:"fixture1"}],tickets:[]};
assert.equal(A.syncTickets(state).length,1);
const fixed=state.tickets[0];
assert.equal(fixed.code,"AW-122222PM");
assert.equal(A.checkTicket(fixed.code)?.tier,0);
assert.equal(A.syncTickets(state).length,0);
assert.equal(state.tickets[0],fixed);

for(const [raw,tier] of [["AW-1ZZZZZ7Y",0],["AW-22222222",1],["AW-322222AE",2]]) {
  assert.equal(A.checkTicket(raw)?.tier,tier);
  assert.equal(A.checkTicket(raw.toLowerCase().replace("-"," - "))?.tier,tier);
  assert.equal(A.checkTicket(raw.replace("-",""))?.tier,tier);
}
for (const value of ["AW-122222NaN","AW-122222undefined","AW-122222undefinedP",
  "AW-122222P2","AW-123222PM","AW-122I22PM","AW-122O22PM","AW-422222PM","AW-122222PMZ","","NaN"]) {
  assert.equal(A.checkTicket(value),null,value);
}
const old={...fixed,code:"AW-122222NaN"}, local={stamps:state.stamps,tickets:[old]};
assert.equal(A.syncTickets(local).length,0);
assert.equal(local.tickets[0],old);
assert.equal(local.tickets[0].code,"AW-122222NaN");

function legacy(b){
  let s=0;
  for(let i=0;i<b.length;i++)s=(s*7+ALPH.indexOf(b[i])*(i+3))%1021;
  return ALPH[s%32]+ALPH[Math.floor(s/32)%32];
}
let seed=0xb463017a, legacyRejected=0, compatible=0;
dom.window.crypto.getRandomValues=a=>{
  for(let i=0;i<a.length;i++){seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;a[i]=seed>>>0;}
  return a;
};
for(let tier=0;tier<3;tier++)for(let i=0;i<10000;i++){
  const code=A.newTicket(tier).code;
  assert.match(code,/^AW-[1-3][2-9A-HJ-NP-Z]{7}$/);
  assert.equal(A.checkTicket(code)?.tier,tier);
  const body=code.slice(3,-2), old=legacy(body);
  if(typeof old==="string" && /^[2-9A-HJ-NP-Z]{2}$/.test(old)){
    assert.equal(code,"AW-"+body+old);
    compatible++;
  }else{
    assert.equal(tier,0);
    assert.equal(A.checkTicket("AW-"+body+old),null);
    legacyRejected++;
  }
}
assert.ok(legacyRejected>0 && compatible+legacyRejected===30000);
console.log(`30,000 deterministic new codes passed; ${compatible} exact prior valid suffixes unchanged; ${legacyRejected} malformed legacy variants refused.`);
