// Packs the Human Reference Atlas brain into small quantised, deflated files. Run: node scripts/pack-atlas.mjs <glb> <asct-b.csv>
import {NodeIO} from '@gltf-transform/core';import {ALL_EXTENSIONS} from '@gltf-transform/extensions';
import {MeshoptSimplifier as S} from 'meshoptimizer';import {deflateSync} from 'fflate';import fs from 'fs';
await S.ready;const [glb,csv]=process.argv.slice(2);
const d=await new NodeIO().registerExtensions(ALL_EXTENSIONS).read(glb);
// ontology ids and hierarchy from the published ASCT+B table
const rows=[];{let q=false,c='',r=[];for(const ch of fs.readFileSync(csv,'utf8')){if(ch==='"')q=!q;else if(ch===','&&!q){r.push(c);c=''}else if(ch==='\n'&&!q){r.push(c);rows.push(r);r=[];c=''}else if(ch!=='\r')c+=ch}}
const hi=rows.findIndex(r=>r[0]==='AS/1'),H=rows[hi];const tree={};
for(const r of rows.slice(hi+1)){const path=[];for(let k=1;k<=12;k++){const i=H.indexOf(`AS/${k}`);if(i<0||!r[i])continue;path.push([r[i].trim(),(r[H.indexOf(`AS/${k}/ID`)]||'').trim()])}
 path.forEach((p,i)=>{const key=p[0].toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();tree[key]??={id:p[1],path:path.slice(0,i+1).map(x=>x[0])}})}
const src=[];for(const n of d.getRoot().listNodes()){const m=n.getMesh();if(!m)continue;const e=n.getExtras();const name=n.getName().replace(/^Allen_/,'');const side=/_L$/.test(name)?'L':/_R$/.test(name)?'R':'M';const base=name.replace(/_[LR]$/,'');
 const P=[],I=[];for(const p of m.listPrimitives()){const a=p.getAttribute('POSITION').getArray(),ix=p.getIndices()?.getArray()??Uint32Array.from({length:a.length/3},(_,i)=>i);const o=P.length/3;for(const v of a)P.push(v);for(const i of ix)I.push(i+o)}
 // weld by position
 const map=new Map(),V=[],re=[];for(let i=0;i<P.length;i+=3){const k=P[i].toFixed(6)+P[i+1].toFixed(6)+P[i+2].toFixed(6);let j=map.get(k);if(j===undefined){j=V.length/3;map.set(k,j);V.push(P[i],P[i+1],P[i+2])}re.push(j)}
 let J=Uint32Array.from(I,i=>re[i]);J=J.filter((_,t)=>{const a=t-t%3;return J[a]!==J[a+1]&&J[a+1]!==J[a+2]&&J[a]!==J[a+2]});
 src.push({base,side,label:e.label&&e.label!=='-'?e.label:null,oid:e.ontologyid&&e.ontologyid!=='-'?e.ontologyid:null,V:Float32Array.from(V),J})}
const am=' of the amygdala';const NICE={'VH M optic chiasm':'Optic chiasm','Lateral nucleus':'Lateral nucleus'+am,'Medial nucleus':'Medial nucleus'+am,'Central nuclear group':'Central nuclear group'+am,'Basolateral nucleus basal nucleus':'Basal nucleus'+am,'Basomedial nucleus accessory basal nucleus':'Accessory basal nucleus'+am,'Anterior cortical nucleus':'Anterior cortical nucleus'+am,'Posterior cortical nucleus':'Posterior cortical nucleus'+am,'Reuniens nucleus medioventral nucleus of thalamus':'Nucleus reuniens','Cerebral peduncle crus cerebri':'Cerebral peduncle','Superior cerebellar peduncle brachium conjunctivum':'Superior cerebellar peduncle','Occipitotemporal fusiform gyrus temporal part':'Fusiform gyrus, temporal part','Lateral occipitotemporal fusiform gyrus occipital part':'Fusiform gyrus, occipital part','Lingual gyrus medial occipitotemporal gyrus':'Lingual gyrus','Gyrus rectus straight gyrus':'Gyrus rectus','Transverse temporal gyrus Heschls gyrus':'Heschl gyrus','Supraparietal lobule':'Superior parietal lobule','Perirhinal gyrus rostral part of FuGt':'Perirhinal gyrus','Subcallosal gyrus parolfactory gyrus':'Subcallosal gyrus','Cingulate gyrus rostral anterior part':'Cingulate gyrus, anterior part','Cingulate gyrus caudal posterior part':'Cingulate gyrus, posterior part','Hypothalamus':'Hypothalamus, remaining part','Inferior frontal gyrus triangular part':'Inferior frontal gyrus, triangular part','Inferior frontal gyrus opercular part':'Inferior frontal gyrus, opercular part'};
// The brain faces +z with +y up, so in a right-handed frame the person's left is +x. The source names the -x side "L".
// Synaptik goes by the geometry: sides are swapped here, and each part takes the identifier of its true side.
{const id=new Map(src.map(s=>[s.base+s.side,s.oid]));const f={L:'R',R:'L',M:'M'};for(const s of src){const t=f[s.side];s.oid=id.get(s.base+t)??s.oid;s.side=t}}
// This mesh lies above the corpus callosum, where no putamen can be, so its name in the source is wrong. It is left out.
for(let i=src.length-1;i>=0;i--)if(/posteroventral_putamen/i.test(src[i].base))src.splice(i,1);
const c=[0,.83,0],scale=.1;// metres around the brain centre, +-0.1 m maps to int16
const deepRe=/hippocamp|amygd|fornix|ventric|thalam|caudate|putamen|globus|accumb|claustr|septal|basal_fore|nucle|habenul|pineal|incerta|HTH|commissure|callosum|mammill|optic_tract|tegment|collicul|substantia|red_|pons|medulla|midbrain|olfact|stria|subthal|geniculate|pretect|periaq|raphe|olive|peduncle|deep/i;
const out={deep:[],cortex:[],outline:[]};
{const V=[],J=[];for(const l of fs.readFileSync('scripts/work/outline.obj','utf8').split('\n')){const q=l.trim().split(/\s+/);if(q[0]==='v')V.push(+q[1],+q[2],+q[3]);else if(q[0]==='f')J.push(...q.slice(1,4).map(x=>parseInt(x)-1))}
 const F=Float32Array.from(V),[K]=S.simplify(Uint32Array.from(J),F,3,16000*3,.05);const m=new Map(),vv=[];const jj=Array.from(K,i=>{let k=m.get(i);if(k===undefined){k=vv.length/3;m.set(i,k);vv.push(F[i*3],F[i*3+1],F[i*3+2])}return k});out.outline.push({name:'Outline',side:'M',oid:null,path:null,v:vv,j:jj})}
for(const s of src){const deep=deepRe.test(s.base)&&!/gyrus|parahippocampal/i.test(s.base);let J=s.J,V=s.V;const tris=J.length/3;
 const target=deep?(tris>3000?.45:1):(/white_matter/.test(s.base)?.14:tris>1500?.3:.6);
 if(target<1)[J]=S.simplify(J,V,3,Math.floor(J.length*target/3)*3,.02);
 const m=new Map(),vv=[];const jj=Array.from(J,i=>{let k=m.get(i);if(k===undefined){k=vv.length/3;m.set(i,k);vv.push(V[i*3],V[i*3+1],V[i*3+2])}return k});
 const key=s.base.replace(/[^A-Za-z0-9]+/g,' ').toLowerCase().trim();const t=tree[key]||tree[(s.label||'').toLowerCase()];
 const pretty=NICE[Object.keys(NICE).find(k=>k.toLowerCase()===s.base.replace(/_/g,' ').toLowerCase())]??s.base.replace(/_/g,' ').replace(/^ingulo /,'cingulo-').replace(/\bHTH\b/,'hypothalamus').replace(/ area (Fl|Tl)$/,'');
 out[deep?'deep':'cortex'].push({name:pretty[0].toUpperCase()+pretty.slice(1),side:s.side,oid:s.oid||t?.id||null,path:t?.path??null,v:vv,j:jj})}
for(const [k,list] of Object.entries(out)){const nv=list.reduce((a,s)=>a+s.v.length/3,0),nj=list.reduce((a,s)=>a+s.j.length,0);const pos=new Int16Array(nv*3),idx=new Uint16Array(nj);let a=0,b=0;const meta=[];
 for(const s of list){meta.push({n:s.name,s:s.side,o:s.oid,p:s.path,v:[a/3,s.v.length/3],i:[b,s.j.length]});const lp=[0,0,0];for(let i=0;i<s.v.length;i++){const q=Math.round((s.v[i]-c[i%3])/scale*32767);pos[a++]=q-lp[i%3];lp[i%3]=q}let l=0;for(const j of s.j){idx[b++]=(j-l)&65535;l=j}if(s.v.length/3>65535)throw s.name}
 const h=new TextEncoder().encode(JSON.stringify({centre:c,scale,parts:meta}));const head=new Uint32Array([0x53594e41,h.length,pos.length,idx.length]);const pad=(2-h.length%2)%2;const buf=new Uint8Array(16+h.length+pad+pos.byteLength+idx.byteLength);buf.set(new Uint8Array(head.buffer));buf.set(h,16);buf.set(new Uint8Array(pos.buffer),16+h.length+pad);buf.set(new Uint8Array(idx.buffer),16+h.length+pad+pos.byteLength);
 const z=deflateSync(buf,{level:9});fs.writeFileSync(`public/data/atlas-${k}.bin`,z);console.log(k,list.length,'parts',nj/3,'triangles',(z.length/1e6).toFixed(2),'MB; no id:',list.filter(s=>!s.oid).length,'no path',list.filter(s=>!s.path).length)}
