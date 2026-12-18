// Select timestamps by eye first. Input paths are local. Only video stream 0 is read.
import {execFileSync,spawnSync} from 'node:child_process'
import fs from 'node:fs'
import {dirname,resolve,join} from 'node:path'
const [file,out]=process.argv.slice(2)
if(!file||!out)throw Error('Use: node reference-frames.mjs cuts.json new-directory')
const data=JSON.parse(fs.readFileSync(file,'utf8'))
if(!data.cuts?.length)throw Error('Supply cuts[]')
function findEncoder(){
 const override=process.env.FFMPEG_BIN||process.env.FFMPEG
 if(override)return override
 if(spawnSync('ffmpeg',['-version'],{stdio:'ignore',windowsHide:true}).status===0)return 'ffmpeg'
 const child=spawnSync(process.env.INK_PYTHON||'python',['-c','import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'],{encoding:'utf8',windowsHide:true})
 if(child.status===0&&child.stdout.trim())return child.stdout.trim()
 throw Error('Provide FFMPEG_BIN, install FFmpeg on PATH or install imageio-ffmpeg for Python')
}
const ffmpeg=findEncoder()
const used=new Set(),index=[]
for(const cut of data.cuts){
 const {id,source,t,crop,scale}=cut
 if(!/^[A-Za-z0-9_-]+$/.test(id)||typeof id!=='string'||used.has(id.toLowerCase())||
    typeof source!=='string'||!Number.isFinite(t)||t<0)throw Error('Check cut: '+id)
 used.add(id.toLowerCase())
 const movie=resolve(dirname(file),source)
 if(!fs.statSync(movie).isFile())throw Error('Not a file: '+source)
 const args=[]
 if(crop){
   if(!Array.isArray(crop)||crop.length!==4||!crop.every(v=>Number.isSafeInteger(v)&&v>=0)||
      !crop[2]||!crop[3])throw Error('Use crop [x,y,w,h]')
   const [x,y,w,h]=crop
   args.push('crop='+[w,h,x,y].join(':'))
 }
 if(scale){
   if(!crop||!Array.isArray(scale)||scale.length!==2||!scale.every(v=>Number.isSafeInteger(v)&&v>0)||
      scale[0]*crop[3]!==scale[1]*crop[2])throw Error('Keep the crop aspect ratio: '+id)
   args.push('scale='+scale.join(':')+':flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt601')
 }
 const path=id+(scale?'.jpg':'.png')
 index.push({movie,filters:args.length?['-vf',args.join(',')]:[],info:{...cut,path}})
}
fs.mkdirSync(out)
for(const {movie,filters,info} of index){
 const dest=join(out,info.path)
 const pix=info.scale?['-pix_fmt','yuvj444p','-q:v','1']:['-pix_fmt','rgb24']
 execFileSync(ffmpeg,['-loglevel','error','-ss',String(info.t),'-threads',info.scale?'6':'5','-i',movie,
    '-map','0:v:0','-an','-frames:v','1',...filters,...pix,'-n',dest])
 if(!fs.existsSync(dest)||!fs.statSync(dest).size)throw Error('Missing frame '+info.id)
}
fs.writeFileSync(join(out,'index.json'),JSON.stringify(index.map(k=>k.info),null,2)+'\n',{flag:'wx'})
