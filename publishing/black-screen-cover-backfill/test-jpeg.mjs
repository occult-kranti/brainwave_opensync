import assert from 'node:assert/strict';
import {verifyJPEGSize} from './node-adapter.mjs';
const jpeg=(w,h)=>new Uint8Array([255,216,255,192,0,8,8,h>>8,h&255,w>>8,w&255,0]);
verifyJPEGSize(jpeg(1280,720),1280,720);
verifyJPEGSize(jpeg(320,180),320,180);
assert.throws(()=>verifyJPEGSize(jpeg(100,100),1280,720),/geometry/);
assert.throws(()=>verifyJPEGSize(new Uint8Array([1,2,3]),320,180),/invalid JPEG/);
assert.throws(()=>verifyJPEGSize(jpeg(320,180).slice(0,9),320,180),/invalid JPEG|truncated/);
console.log('5 JPEG header checks PASS; full image decoding remains independent QA.');
