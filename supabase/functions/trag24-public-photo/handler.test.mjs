import test from 'node:test';
import assert from 'node:assert/strict';
import {makeHandler} from './handler.mjs';
const id='43ff54fa-df4d-44e4-8b86-3103e79eb206';
const base='https://example.test';
const req=new Request(base+'/?id='+id);
const bytes=new Uint8Array([255,216,255,217]);
const mocks=(path,contentType='image/jpeg')=>{
 const calls=[];
 const handler=makeHandler({base,serviceKey:'test-placeholder',request:async(url,opts)=>{
  calls.push({url,opts});
  return calls.length===1?Response.json(path):new Response(bytes,{headers:{'Content-Type':contentType}});
 }});
 return {calls,handler};
};
test('approved publication returns exact crop bytes without a redirect or private path',async()=>{
 const {calls,handler}=mocks(id+'/'+id+'.jpg');
 const response=await handler(req);
 assert.equal(response.status,200);
 assert.equal(response.headers.get('content-type'),'image/jpeg');
 assert.equal(response.headers.get('location'),null);
 assert.equal(response.headers.get('authorization'),null);
 assert.deepEqual(new Uint8Array(await response.arrayBuffer()),bytes);
 assert.equal(calls.length,2);
});
test('no publication photo returns 404 and never opens private storage',async()=>{
 const {calls,handler}=mocks(null);
 assert.equal((await handler(req)).status,404);
 assert.equal(calls.length,1);
});
test('invalid publication ID is rejected before calling the database',async()=>{
 const {calls,handler}=mocks(null);
 assert.equal((await handler(new Request(base+'/?id=not-an-id'))).status,404);
 assert.equal(calls.length,0);
});
test('path outside allowed format never reaches storage',async()=>{
 const {calls,handler}=mocks('../not-a-crop');
 assert.equal((await handler(req)).status,404);
 assert.equal(calls.length,1);
});
test('unexpected content type is not served publicly',async()=>{
 const {handler}=mocks(id+'/'+id+'.jpg','text/html');
 assert.equal((await handler(req)).status,503);
});
for (const ext of ['png','webp']) {
 test('approved '+ext+' is served with matching content type',async()=>{
  const {handler}=mocks(id+'/'+id+'.'+ext,'image/'+ext);
  const r=await handler(req);assert.equal(r.status,200);assert.equal(r.headers.get('content-type'),'image/'+ext);
 });
}
test('valid image MIME must match file extension',async()=>{
 const {handler}=mocks(id+'/'+id+'.png','image/jpeg');assert.equal((await handler(req)).status,503);
});
