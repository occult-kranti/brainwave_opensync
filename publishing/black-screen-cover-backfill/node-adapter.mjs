import {createHash} from 'node:crypto';
import {backfillGate} from './backfill-gate.mjs';
function jpegSize(bytes){
 if(!(bytes instanceof Uint8Array)||bytes.length<10||bytes[0]!==255||bytes[1]!==216)throw Error('invalid JPEG bytes');
 let i=2;
 while(i<bytes.length){
  if(bytes[i++]!==255)throw Error('invalid JPEG marker');
  while(bytes[i]===255)i++;
  const m=bytes[i++];
  if(m===217||m===218)break;
  if(m===1||(m>=208&&m<=215))continue;
  if(i+2>bytes.length)throw Error('truncated JPEG');
  const n=bytes[i]*256+bytes[i+1];
  if(n<2||i+n>bytes.length)throw Error('invalid JPEG segment size');
  if([192,193,194,195,197,198,199,201,202,203,205,206,207].includes(m)){
   if(n<8)throw Error('truncated JPEG frame header');
   return {height:bytes[i+3]*256+bytes[i+4],width:bytes[i+5]*256+bytes[i+6]};
  }
  i+=n;
 }
 throw Error('missing JPEG frame header');
}
export function verifyJPEGSize(bytes,w,h){
 const result=jpegSize(bytes);
 if(result.width!==w||result.height!==h)throw Error('actual JPEG geometry mismatch');
}
// Production entry point. Hash bytes using Node's vetted SHA-256. Independent
// reviewer still must have decoded and visually reviewed both exact JPEGs.
export function validateBackfill(input){
 verifyJPEGSize(input.coverBytes,1280,720);
 verifyJPEGSize(input.mobileBytes,320,180);
 return backfillGate(input,{digest:bytes=>createHash('sha256').update(bytes).digest('hex'),decode:bytes=>new TextDecoder('utf-8',{fatal:true}).decode(bytes)});
}
