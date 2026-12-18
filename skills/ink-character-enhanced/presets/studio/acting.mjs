// Relative expression timing from the existing desk action. No camera, gaze IK or character assets.
import {ease as smooth} from './linework.mjs'
const sin=Math.sin, TAU=Math.PI*2
export const duration=16
export const chapter=(t)=>((t%duration)+duration)%duration
export function pulse(t,a,b,c,d){
  return smooth(a,b,t)*(1.-smooth(c,d,t))
}
function blink(t,times){
  let f=0
  for(let moment of times)f=Math.max(f,pulse(t,moment-.093,moment-.016,moment+.015,moment+.132))
  return f
}
const cycle=(t,a,b)=>sin(TAU*t*a/duration+b)
export function deskExpression(time){
 const t=chapter(time)
 const slow=cycle(t,2,.41),pause=cycle(t,1,.96)
 const read=pulse(t,2.245,2.83,4.678,5.163)
 const glance=pulse(t,1.98,2.161,4.456,4.66)
 const watch=pulse(t,4.579,4.972,5.638,6.28)
 const waiting=pulse(t,5.734,6.51,7.64,8.092)
 const laugh=pulse(t,7.532,7.889,8.312,8.783)
 const joy=pulse(t,7.64,7.889,8.315,8.701)
 const release=pulse(t,8.51,9.04,10.133,11.068)
 const away=pulse(t,10.079,10.312,11.18,11.384)
 const begin=pulse(t,14.56,15.32,16.2,16.59)+pulse(t,-.56,-.47,.118,.695)
 const say=.31*pulse(t,11.98,12.13,12.23,12.419)+.43*pulse(t,12.33,12.484,12.74,13.035)
 const crest=cycle(t,12,1.123)
 const smile=.533+.121*begin-.368*read-.372*watch+.316*waiting+.372*laugh+.221*release-.203*away+.026*slow+.043*pause
 const eyelid=.014-.12*watch+.318*read+.085*waiting+.047*release+.059*away
 const blush=.32+.33*waiting+.38*release+.53*laugh
 let face={s:smile,q:.164+.041*pause+.37*waiting-.143*read,b:.135+.262*watch-.112*read+.084*waiting+.08*begin+.031*slow,
    sl:eyelid,o:.394*begin+.096*watch+(.65+.081*crest)*laugh+say+.068*release,
    shut:Math.max(joy,blink(t,[1.461,4.864,7.079,10.12,13.724])),joy,worry:away*.165,flush:blush}
 return face
}
