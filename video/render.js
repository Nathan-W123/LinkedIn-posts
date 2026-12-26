// node render.js --from 0 --to 1799 --scale 1 --passes 14 --out out/frames [--frames 1,50,90] [--force]   Skips frames that exist, so it can resume.
const {chromium}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path');
const a={};process.argv.slice(2).forEach((v,i,l)=>{if(v.startsWith('--'))a[v.slice(2)]=l[i+1]&&!l[i+1].startsWith('--')?l[i+1]:true});
const root=path.resolve(__dirname,'..'),out=path.resolve(__dirname,a.out||'out/frames'),N=+(a.passes||14),scale=+(a.scale||1);fs.mkdirSync(out,{recursive:true});
const list=a.frames?String(a.frames).split(',').map(Number):Array.from({length:+(a.to??1799)-+(a.from||0)+1},(_,i)=>+(a.from||0)+i);
const file=n=>path.join(out,'f'+String(n).padStart(5,'0')+'.jpg'),mime={'.html':'text/html','.js':'text/javascript','.json':'application/json','.otf':'font/otf'};
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]));if(!f.startsWith(root)||!fs.existsSync(f)){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':mime[path.extname(f)]||'application/octet-stream'});fs.createReadStream(f).pipe(r)});
srv.listen(0,'127.0.0.1',async()=>{const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});let p,done=0,bad=0;
  const open=async()=>{if(p)await p.close();p=await b.newPage({viewport:{width:200,height:200}});p.on('console',m=>{if(/ReadPixels/.test(m.text()))return;if(m.type()==='error'||m.type()==='log'||/GL_|THREE/.test(m.text()))console.log('[page]',m.text().slice(0,600))});p.on('pageerror',e=>{console.log('[error]',e.stack||e);process.exit(1)});await p.goto(`http://127.0.0.1:${srv.address().port}/video/index.html?scale=${scale}`);await p.waitForFunction('window.ready',null,{timeout:120000})};
  try{await open();const t0=Date.now();for(const n of list){if(fs.existsSync(file(n))&&!a.force)continue;const r=await p.evaluate(([n,N,x])=>renderFrame(n,N,x),[n,N,!!a.notext]);fs.writeFileSync(file(n)+'.tmp',Buffer.from(r.url.split(',')[1],'base64'));fs.renameSync(file(n)+'.tmp',file(n));done++;
    if(a.verbose||done%50===0)console.log(n,Math.round(r.ms)+'ms','avg',((Date.now()-t0)/done/1000).toFixed(2)+'s');if(done%400===0)await open()}
    console.log('done',done,'frames',((Date.now()-t0)/1000).toFixed(0)+'s')}catch(e){console.log('FAILED',e.message);bad=1}
  await b.close();srv.close();process.exit(bad)});
