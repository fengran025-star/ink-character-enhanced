// Only the absolute cubic path notation used by the historical drawing sheets.
import fs from 'node:fs'
import assert from 'node:assert/strict'
const [input,out]=process.argv.slice(2)
if(!input||!out)throw Error("Use: node orbit.mjs drawing.svg drawing.json")
const source=fs.readFileSync(input,'utf8')
const labels=['aperture','brow','upper','lower','crease','profile-aperture','profile-upper','profile-crease']
let paths={}
for(const id of labels){
 const path=source.match(new RegExp('<path id="'+id+'" d="([^"]+)"'))[1]
 assert(/^M[.\d C-]+Z$/.test(path))
 const values=path.match(/-?[\d.]+/g).map(Number)
 assert(values.every(Number.isFinite),id)
 assert.equal(values.length,id==='lower'?14:26)
 paths[id]=values
}
let iris=[...source.split('<g id="iris">')[1].split('</g>')[0].matchAll(/<ellipse cx="([\d.]+)" cy="([\d.]+)" rx="([\d.]+)" ry="([\d.]+)"/g)].map(m=>m.slice(1,5).map(Number))
assert.equal(iris.length,6)
assert(iris.every(e=>e.every(Number.isFinite)&&e[2]>0&&e[3]>0))
fs.writeFileSync(out,JSON.stringify({...paths,iris},null,1)+'\n',{flag:'wx'})
