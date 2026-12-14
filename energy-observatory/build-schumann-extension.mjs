// Add a dated presentation layer without mutating the October evidence packet.
import {readdir,readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {join,relative} from 'node:path';
import {fileURLToPath} from 'node:url';
import {livePage,listenPage} from './schumann-extra-pages.mjs';

const out=fileURLToPath(new URL('./dist/',import.meta.url)), template=await readFile(join(out,'schumann.html'),'utf8');
const menu='<a href="schumann-live.html">Data &amp; gaps</a><a href="schumann-listen.html">Audio lab</a>';
const links='<a href="schumann-live.html">Live context &amp; missing data ↗</a><a href="schumann-listen.html">Listen &amp; edit sounds ↗</a>';
for(const [name,page,script] of [['schumann-live.html',livePage,'schumann-live-ui'],['schumann-listen.html',listenPage,'schumann-listen-ui']]){
 const main=`<main class="wrap" id="main"><div class="page-intro"><div><span class="eyebrow">${page.kicker}</span><h1>${page.heading}</h1></div><p>${page.lede}</p></div>${page.body}</main>`;
 const html=template.replace(/<title>[^<]*<\/title>/,`<title>${page.title} | Fieldwork</title>`)
 .replace(/<main class="wrap" id="main">[\s\S]*?<\/main>/,()=>main)
 .replaceAll(' aria-current="page"','')
 .replace('<script type="module" src="src/schumann-ui.mjs"></script>', '')
 .replace('</head>',`<link rel="stylesheet" href="src/schumann-extra.css"><script type="module" src="src/${script}.mjs"></script>${name==='schumann-listen.html'?'<script type="module" src="src/schumann-plates-ui.mjs"></script>':''}</head>`);
 await writeFile(join(out,name),html);
}
for(const e of await readdir(out,{withFileTypes:true})){
 if(!e.isFile()||!e.name.endsWith('.html'))continue;
 const path=join(out,e.name);let html=await readFile(path,'utf8');
 if(html.includes('aria-label="Research pages"')) html=html.replace('</nav>',menu+'</nav>');
 if(e.name==='schumann.html')html=html.replace('<nav class="sr-subnav" aria-label="Schumann sections">','<nav class="sr-subnav" aria-label="Schumann sections">'+links);
 if(['schumann-live.html','schumann-listen.html'].includes(e.name))html=html.replace(`href="${e.name}">`,`href="${e.name}" aria-current="page">`);
 await writeFile(path,html);
}
const p=join(out,'deployment.json'), data=JSON.parse(await readFile(p,'utf8'));
data.schumannExtension={kind:'station replay, estimates and space-weather context',live:'schumann-live.html',listen:'schumann-listen.html',newStationMeasurements:0};
await writeFile(p,JSON.stringify(data,null,2)+'\n');
const files={};
async function walk(dir){
 for(const e of await readdir(dir,{withFileTypes:true})){
  const p=join(dir,e.name), rel=relative(out,p);
  if(e.isDirectory())await walk(p);else if(rel!=='build-manifest.json')files[rel]=createHash('sha256').update(await readFile(p)).digest('hex');
 }
}
await walk(out);
await writeFile(join(out,'build-manifest.json'),JSON.stringify({commit:data.commit,files},null,2)+'\n');
console.log('Added Schumann data and audio explorer; original research receipt unchanged.');
