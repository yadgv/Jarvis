'use strict';
// Hikari Cosmos: the vault as a galaxy, plus a moving space backdrop and glass panels for all of Obsidian.
// Folders are solar systems, notes are planets, linked notes glow together, root notes circle the black hole.
// Raw WebGL2, no libraries, no network. Never writes to notes. Layout: data -> shaders -> Engine -> View -> Backdrop -> Plugin.
const { Plugin, ItemView, PluginSettingTab, Setting, FuzzySuggestModal, setIcon } = require('obsidian');

const VIEW = 'hikari-cosmos';
const STYLES = { galaxy: 'Galaxy', hud: 'HUD', real: 'Real' };
const MODE = { galaxy: 0, hud: 1, real: 2 };
const QUALITY = { low: { stars: 14000, gas: 260, msaa: 0 }, auto: { stars: 45000, gas: 620, msaa: 4 }, high: { stars: 110000, gas: 900, msaa: 4 } };
const DEFAULTS = {
  style: 'galaxy', skin: true, backdrop: true, backdropLight: 80, glass: 64, quality: 'auto', spin: 100,
  glow: 100, trails: 'off', labels: true, intro: true, openIn: 'split', startup: false, opens: {},
};

// ---------------------------------------------------------------- data (pure, tested by tests/test_cosmos_plugin.py)
function hash(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
function rng(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const ARM_B = 0.42, ARM_R0 = 150;
const armAngle = (r, arm, arms) => Math.log(r / ARM_R0) / ARM_B + (arm * 2 * Math.PI) / arms;

/** Which system a note belongs to: its top folder, or folder/subfolder when that top folder is split into subfolders. */
function systemOf(path, split) {
  const p = path.split('/');
  if (p.length === 1) return '';
  return split.has(p[0]) && p.length > 2 ? p[0] + '/' + p[1] : p[0];
}

/** notes: [{path, name, links:[path], updated(ms), opens}] -> {systems, planets, links, radius} */
function buildCosmos(notes) {
  const deep = {};
  for (const n of notes) { const p = n.path.split('/'); if (p.length > 2) (deep[p[0]] = deep[p[0]] || new Set()).add(p[1]); }
  const split = new Set(Object.keys(deep).filter((k) => deep[k].size > 1));
  const index = new Map(notes.map((n, i) => [n.path, i]));
  const degree = new Array(notes.length).fill(0), links = [], seen = new Set();
  notes.forEach((n, a) => {
    for (const to of n.links || []) {
      const b = index.get(to);
      if (b === undefined || b === a) continue;
      const k = a < b ? a + '-' + b : b + '-' + a;
      if (seen.has(k)) continue;
      seen.add(k); links.push([a, b]); degree[a]++; degree[b]++;
    }
  });
  const groups = new Map([['', []]]);
  notes.forEach((n, i) => { const s = systemOf(n.path, split); if (!groups.has(s)) groups.set(s, []); groups.get(s).push(i); });
  const weight = (i) => degree[i] + 2 * Math.sqrt(notes[i].opens || 0);
  const maxW = Math.max(1, ...notes.map((_, i) => weight(i)));
  const planets = new Array(notes.length), systems = [];
  for (const [key, ids] of groups) {
    const root = key === '', r = rng(hash(key || 'core'));
    ids.sort((a, b) => weight(b) - weight(a) || (notes[a].path < notes[b].path ? -1 : 1));
    const orbits = [];
    let k = 0;
    for (let o = 0; k < ids.length; o++) {
      const rad = (root ? 58 : 17) + o * 10.5, cap = Math.max(3, Math.floor((root ? 7 : 4) + o * 4.5));
      const here = ids.slice(k, k + cap); k += here.length;
      const phase = r() * 6.283, inc = (r() - 0.5) * 0.12, node = r() * 6.283;
      orbits.push({ r: rad, inc, node });
      here.forEach((id, j) => {
        const w = Math.sqrt(weight(id) / maxW);
        planets[id] = {
          id, sys: systems.length, orbit: o, r: rad, inc, node, phase: phase + (j / here.length) * 6.283 + (r() - 0.5) * 0.3,
          speed: 0.55 / Math.pow(rad / 10, 1.5), size: 0.9 + 2.5 * w, degree: degree[id], seed: (hash(notes[id].path) % 9973) / 9973,
          ring: w > 0.62, updated: notes[id].updated || 0, path: notes[id].path, name: notes[id].name,
        };
      });
    }
    const last = orbits.length ? orbits[orbits.length - 1].r : 30;
    systems.push({ key, name: root ? 'Core' : key.split('/').pop().replace(/^\d+\s+/, ''), count: ids.length, orbits, radius: last + 7, x: 0, y: 0, z: 0, tilt: root ? 0 : (r() - 0.5) * 0.5, tiltDir: r() * 6.283, seed: r(), sun: root ? 0 : 4.2 + Math.min(5, Math.sqrt(ids.length) * 0.5) });
  }
  // Place systems along the spiral arms, biggest first, never overlapping.
  const placed = [systems[0]];
  systems.slice(1).sort((a, b) => b.radius - a.radius || (a.key < b.key ? -1 : 1)).forEach((s, i) => {
    for (let rad = systems[0].radius + s.radius + 70, tries = 0; ; rad += 9, tries++) {
      const a = armAngle(rad, (i + tries) % 4, 4);
      const x = Math.cos(a) * rad, z = Math.sin(a) * rad;
      if (placed.every((p) => Math.hypot(p.x - x, p.z - z) > p.radius + s.radius + 85)) { s.x = x; s.z = z; s.y = (s.seed - 0.5) * 50; placed.push(s); break; }
    }
  });
  systems.forEach((s, i) => { s.hue = (i * 0.381966 + 0.02) % 1; });
  const radius = Math.max(620, ...systems.map((s) => Math.hypot(s.x, s.z) + s.radius + 90));
  return { systems, planets, links, radius };
}

/** World position of planet p at time t (seconds). */
function planetPos(p, s, t, out) {
  const a = p.phase + t * p.speed, x = Math.cos(a) * p.r, z = Math.sin(a) * p.r;
  let y = Math.sin(a - p.node) * p.r * Math.sin(p.inc);
  const c = Math.cos(s.tiltDir), n = Math.sin(s.tiltDir), u = x * c + z * n;
  y += u * Math.sin(s.tilt);
  out[0] = s.x + x; out[1] = s.y + y; out[2] = s.z + z;
  return out;
}

// ---------------------------------------------------------------- small maths
const V = {
  sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add: (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k],
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], len: (a) => Math.hypot(a[0], a[1], a[2]),
  norm: (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  mix: (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k],
};
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
function hsl(h, s, l) { const f = (n) => { const k = (n + h * 12) % 12; return l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1)); }; return [f(0), f(8), f(4)]; }
function mul(a, b) { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; }

// ---------------------------------------------------------------- shaders
const HEAD = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D; precision highp samplerCube;
`;
const NOISE = `
float h31(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yxz+33.33);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),
 mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p,int n){float s=0.,a=.5;for(int i=0;i<n;i++){s+=a*vn(p);p=p*2.03+vec3(1.7,9.2,3.1);a*=.5;}return s;}
`;
// The far sky as a function of direction; baked once per style into a cube map (galaxy view) or a flat texture (backdrop).
const SKY = NOISE + `
vec3 sky(vec3 d,int mode){
 vec3 q=vec3(fbm(d*1.7+3.,5),fbm(d*1.7+17.,5),fbm(d*1.7+31.,5));
 float n=fbm(d*2.4+q*2.2,7), m=fbm(d*1.3+q.zxy*1.6+9.,6), band=exp(-pow(dot(d,normalize(vec3(.35,.85,.2)))*2.6+(q.x-.5)*.9,2.));
 if(mode==1){ return vec3(.0012,.006,.011)+vec3(.0,.028,.045)*pow(smoothstep(.35,.85,n),2.); }
 if(mode==2){ float dust=smoothstep(.42,.72,fbm(d*5.+q*3.,7)); vec3 c=vec3(.0016,.0018,.0026);
  c+=band*mix(vec3(.05,.045,.042),vec3(.085,.066,.048),n)*(.35+n)*(1.-.88*dust); return (c+vec3(.02,.006,.008)*band*pow(smoothstep(.55,.8,m),2.))*vec3(.36,.36,.42); }
 vec3 c=vec3(.0035,.0025,.010);
 float a=pow(smoothstep(.36,.86,n),1.7), b=pow(smoothstep(.40,.84,m),1.8), dk=smoothstep(.45,.75,fbm(d*4.+q*4.,6));
 c+=vec3(.20,.045,.34)*a*(.45+band); c+=vec3(.015,.16,.26)*b*(.45+.8*q.y); c+=vec3(.42,.10,.13)*pow(a*b,1.1)*1.5; c+=vec3(.30,.15,.06)*pow(smoothstep(.62,.9,n*q.z*2.),2.)*.7;
 return c*(1.-.65*dk)*.72;
}`;
const QUADV = HEAD + `out vec2 uv;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2.-1.,0,1);}`;
const COMMON = `uniform mat4 uVP;uniform vec3 uEye,uRight,uUp,uFwd;uniform float uTime,uPx,uGlow;uniform int uMode;
`; // uPx: pixels per world unit at distance 1
const CORNER = `vec2 corner(){return vec2(gl_VertexID&1,(gl_VertexID>>1)&1)*2.-1.;}
`;
const SH = {
  bake: [QUADV, HEAD + SKY + `in vec2 uv;out vec4 o;uniform int uMode;uniform mat3 uFace;void main(){vec2 p=uv*2.-1.;o=vec4(sky(normalize(uFace*vec3(p,1.)),uMode),1.);}`],
  skybox: [HEAD + `uniform vec3 uRight,uUp,uFwd;uniform vec2 uTan;out vec3 d;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2)*2.-1.;d=-uFwd+uRight*p.x*uTan.x+uUp*p.y*uTan.y;gl_Position=vec4(p,.99999,1);}`,
    HEAD + `in vec3 d;out vec4 o;uniform samplerCube uSky;void main(){o=vec4(texture(uSky,d).rgb,1.);}`],
  star: [HEAD + COMMON + `layout(location=0) in vec4 aPos;layout(location=1) in vec4 aCol;uniform float uFar;out vec4 c;
void main(){float tw=.75+.25*sin(uTime*(1.+aCol.a*3.)+aCol.a*90.);
 if(uFar>.5){vec4 q=uVP*vec4(uEye+aPos.xyz*3000.,1.);gl_Position=q;float s=aPos.w*uPx/900.;gl_PointSize=clamp(s,1.6,6.);c=vec4(aCol.rgb*tw*min(1.,s/1.6),1.);return;}
 gl_Position=uVP*vec4(aPos.xyz,1.);float d=length(aPos.xyz-uEye);float s=aPos.w*uPx/d;float k=min(1.,s/1.5);
 gl_PointSize=clamp(s,1.5,7.);c=vec4(aCol.rgb*tw*k*k*smoothstep(25.,420.,d),1.);}`,
    HEAD + `in vec4 c;out vec4 o;void main(){vec2 p=gl_PointCoord*2.-1.;float r=dot(p,p);if(r>1.)discard;o=vec4(c.rgb*exp(-r*3.2)*1.5,0.);}`],
  gas: [HEAD + COMMON + CORNER + `layout(location=0) in vec4 aPos;layout(location=1) in vec4 aCol;out vec2 uv;out vec4 c;out float sd;
void main(){uv=corner();float d=length(aPos.xyz-uEye);c=aCol*smoothstep(aPos.w*.7,aPos.w*3.2,d);sd=aPos.x*.013+aPos.z*.017;
 gl_Position=c.r+c.g+c.b+c.a<.0004?vec4(2,2,2,1):uVP*vec4(aPos.xyz+(uRight*uv.x+uUp*uv.y)*aPos.w,1.);}`,
    HEAD + NOISE + `in vec2 uv;in vec4 c;in float sd;out vec4 o;void main(){float r=dot(uv,uv);if(r>1.)discard;float f=(1.-r)*(1.-r);f*=pow(smoothstep(.28,.78,fbm(vec3(uv*2.3+fbm(vec3(uv*1.6,sd+4.),3)*1.4,sd),5)),1.5);o=c*f*2.2;}`],
  hole: [HEAD + COMMON + CORNER + `uniform float uRs,uR;out vec3 wp;void main(){float D=length(uEye)/uRs;float k=uR/sqrt(max(.12,1.-uR*uR/(D*D)));wp=(uRight*corner().x+uUp*corner().y)*k*uRs;gl_Position=uVP*vec4(wp,1.);}`,
    HEAD + COMMON + NOISE + `in vec3 wp;out vec4 o;uniform float uRs,uR;uniform samplerCube uSky;
void main(){vec3 p=uEye/uRs,v=normalize(wp-uEye);float b=dot(p,v),D2=dot(p,p),imp=sqrt(max(0.,D2-b*b));if(imp>uR)discard;
 if(D2>uR*uR)p+=v*(-b-sqrt(max(0.,uR*uR-imp*imp)));
 vec3 h=cross(p,v);float h2=dot(h,h);vec3 col=vec3(0);float al=0.;bool cap=false;
 for(int i=0;i<110;i++){float r=length(p);if(r<1.02){cap=true;break;}if(r>uR*1.02&&dot(p,v)>0.)break;
  float dt=clamp(.11*r,.03,1.);vec3 q=p;v+=-1.5*h2*p/pow(r,5.)*dt;p+=v*dt;
  if(q.y*p.y<0.){vec3 c=mix(q,p,q.y/(q.y-p.y));float cr=length(c.xz);
   if(cr>2.4&&cr<9.5){float a=atan(c.z,c.x),w=uTime*1.6/pow(cr,1.5);float ca=cos(w),sa=sin(w);vec2 rot=mat2(ca,-sa,sa,ca)*c.xz;
    float n=fbm(vec3(rot*1.1,cr*2.4),4)*.75+.5*fbm(vec3(cr*5.,a*.0+3.,1.),3);
    float f=smoothstep(2.4,3.1,cr)*smoothstep(9.5,5.,cr)*(.25+1.3*n*n);
    vec3 vel=normalize(vec3(-c.z,0,c.x));float dop=pow(clamp(1.+.62*dot(vel,-normalize(v))/sqrt(cr*.45),.2,2.6),3.);
    vec3 hot=uMode==1?mix(vec3(.1,.75,1.),vec3(.7,1.,1.),smoothstep(6.,2.6,cr)):uMode==2?mix(vec3(1.,.55,.26),vec3(1.,.9,.76),smoothstep(7.,2.6,cr)):mix(vec3(1.,.28,.30),vec3(1.,.80,.52),smoothstep(7.,2.7,cr));
    col+=hot*f*dop*1.15*(1.-al);al+=(1.-al)*clamp(f*.9,0.,.92);}}}
 float e=smoothstep(uR,uR*.6,imp),k=cap?1.:smoothstep(6.5,3.2,imp);
 if(!cap)col+=textureLod(uSky,v,0.).rgb*(1.-al)*k;
 o=vec4(col*e,max(al,k)*e);}`],
  sun: [HEAD + COMMON + CORNER + `layout(location=0) in vec4 aPos;layout(location=1) in vec4 aCol;uniform float uK;out vec2 uv;out vec4 c;out float lod,cl;
void main(){uv=corner()*uK;c=aCol;float d=length(aPos.xyz-uEye),px=aPos.w*uPx/d;cl=smoothstep(5.,14.,d/aPos.w);float s=max(aPos.w,2.2*d/uPx);lod=smoothstep(3.,12.,px);gl_Position=uVP*vec4(aPos.xyz+(uRight*uv.x+uUp*uv.y)*s,1.);}`,
    HEAD + COMMON + NOISE + `in vec2 uv;in vec4 c;in float lod,cl;uniform float uK;out vec4 o;
void main(){float r=length(uv);float sd=c.a*50.;
 if(uK<1.5){if(r>1.)discard;vec3 n=vec3(uv,sqrt(1.-r*r));vec3 w=uRight*n.x+uUp*n.y+uFwd*n.z;
  if(uMode==1){float la=abs(fract(asin(clamp(w.y,-1.,1.))*4.)-.5),lo=abs(fract((atan(w.z,w.x)+uTime*.12)*2.55)-.5);float g=max(smoothstep(.44,.5,la),smoothstep(.45,.5,lo));o=vec4(c.rgb*(.25+g*1.7*lod+pow(1.-n.z,2.)*1.6+(1.-lod)),1.);return;}
  float t=uTime*.05;float f=fbm(w*3.2+vec3(t,sd,-t),5),g=fbm(w*9.+vec3(sd,t*2.,f*4.),4);float s=pow(f*1.25+g*.45,2.2);float limb=.45+.55*pow(n.z,.55);
  vec3 col=mix(c.rgb*1.1,mix(c.rgb,vec3(1.),.42)*2.1,clamp(s,0.,1.))*limb*.85;o=vec4(mix(c.rgb*2.1+.25,col,lod),1.);return;}
 float e=max(r-.92,0.);float a=atan(uv.y,uv.x);float ray=.72+.55*fbm(vec3(cos(a)*2.6,sin(a)*2.6,uTime*.06+sd),4);
 float fade=smoothstep(uK,uK*.35,r);float g=(.19/(1.+e*e*9.)*ray+.035/(1.+e*1.4))*fade;if(uMode==1){g=.05/(1.+e*3.)*fade;float R=r;
  g+=(smoothstep(.05,.0,abs(R-1.7))*step(.35,fract(a*1.2732+uTime*.06))+smoothstep(.035,.0,abs(R-2.1))*step(.55,fract(a*3.8197-uTime*.05)))*.5*lod*cl;}
 if(uMode==2)g*=.6;o=vec4(c.rgb*g*1.5*uGlow,0.);}`],
  planet: [HEAD + COMMON + CORNER + `layout(location=0) in vec4 aPos;layout(location=1) in vec4 aSun;layout(location=2) in vec4 aCol;layout(location=3) in vec4 aFx;
uniform float uK;out vec2 uv;flat out vec4 c,fx;flat out vec3 L;flat out float kind,lod;
void main(){uv=corner()*uK;c=aCol;fx=aFx;kind=aSun.w;L=normalize(aSun.xyz-aPos.xyz);float d=length(aPos.xyz-uEye),px=aPos.w*uPx/d;lod=smoothstep(1.5,5.,px);
 float s=max(aPos.w,1.35*d/uPx);if(uK>1.5&&fx.x+fx.y+fx.z<.01){gl_Position=vec4(2,2,2,1);return;}gl_Position=uVP*vec4(aPos.xyz+(uRight*uv.x+uUp*uv.y)*s,1.);
 if(uK<1.5){vec4 q=uVP*vec4(aPos.xyz+normalize(uEye-aPos.xyz)*aPos.w*.9,1.);gl_Position.z=q.z/q.w*gl_Position.w;}} // the depth of its near side, so orbits never cross its face`,
    HEAD + COMMON + NOISE + `in vec2 uv;flat in vec4 c,fx;flat in vec3 L;flat in float kind,lod;uniform float uK;out vec4 o;
void main(){float r=length(uv);
 if(uK>1.5){if(r<.97&&lod>.5)discard;float e=max(r-.9,0.);float g=exp(-e*2.1)*smoothstep(uK,1.,r);float pulse=.8+.2*sin(uTime*2.+c.a*40.);
  vec3 h=mix(c.rgb,vec3(1.),.25)*(fx.x*.38*pulse+fx.y*.42)*g;h+=vec3(1.,.95,.85)*fx.z*(g*1.6+smoothstep(.10,.0,abs(r-uK*(1.-fx.z)))*fx.z);o=vec4(h*uGlow,0.);return;}
 if(r>1.)discard;vec3 n=vec3(uv,sqrt(1.-r*r));vec3 w=normalize(uRight*n.x+uUp*n.y+uFwd*n.z);
 float a=uTime*(.05+c.a*.08)+c.a*40.,ca=cos(a),sa=sin(a);vec3 p=vec3(ca*w.x-sa*w.z,w.y,sa*w.x+ca*w.z),s3=p+c.a*77.;vec3 b=c.rgb;float aa=fwidth(r)*1.3,cov=1.-smoothstep(1.-aa,1.,r);
 if(uMode==1){float la=abs(fract(asin(clamp(p.y,-1.,1.))*3.1831+.5)-.5),lo=abs(fract(atan(p.z,p.x)*1.9099)-.5);float g=max(smoothstep(.05,.0,la),smoothstep(.05,.0,lo*(1.-abs(p.y)*.6)));
  float land=smoothstep(.5,.53,fbm(s3*2.2,5));vec3 col=b*(.10+land*.30+g*.8+pow(1.-n.z,2.2)*2.2);o=vec4(mix(b*1.7,col,lod)*cov,cov);return;}
 vec3 col;float em=0.;float sea=0.;
 if(kind<.5){float f=fbm(s3*2.6,6),g=fbm(s3*8.+f*2.,5);col=mix(b*.35,b*1.15,smoothstep(.3,.7,f))*(.55+.8*g);float cr=vn(s3*7.);col*=1.-.45*smoothstep(.72,.8,cr);}
 else if(kind<1.5){float f=fbm(vec3(s3.x*1.4,s3.y*6.,s3.z*1.4),5);float bd=sin((p.y*9.+f*2.6)*2.)*.5+.5;col=mix(b*.55,mix(b,vec3(1.,.93,.82),.55),bd);col*=.8+.45*fbm(vec3(s3.xz*3.,s3.y*22.+f*5.),4);
  vec2 sp=vec2(atan(p.z,p.x)-1.,p.y*2.6+.7);col=mix(col,b*vec3(1.1,.5,.4),smoothstep(.32,.18,length(sp*vec2(1.,1.4)))*.8);}
 else if(kind<2.5){float f=fbm(s3*2.1,7),land=smoothstep(.505,.53,f);vec3 water=mix(vec3(.01,.05,.16),vec3(.02,.18,.34),smoothstep(.38,.51,f));vec3 gr=mix(vec3(.10,.17,.06),vec3(.34,.27,.15),smoothstep(.54,.68,f));
  col=mix(water,mix(gr,b*.5,.25),land);sea=1.-land;col=mix(col,vec3(.85,.9,.95),smoothstep(.76,.86,abs(p.y)+(f-.5)*.5));float cl=smoothstep(.5,.74,fbm(s3*3.4+vec3(uTime*.012,0,0)+fbm(s3*2.,3)*1.3,6));col=mix(col,vec3(.92),cl*.85);sea*=1.-cl;}
 else if(kind<3.5){float f=fbm(s3*3.,6),k=abs(fbm(s3*4.5+f,5)-.5);col=mix(vec3(.62,.78,.9),b*.8+.25,smoothstep(.35,.7,f))*(.75+.4*f);col=mix(b*vec3(.3,.45,.75),col,smoothstep(.0,.05,k));}
 else{float f=fbm(s3*2.8,6),k=abs(fbm(s3*3.6+f*1.5,5)-.5);col=vec3(.09,.06,.055)*(.6+f);em=pow(smoothstep(.085,.0,k),1.6);}
 float nl=dot(w,L),lit=smoothstep(-.12,.9,nl);float rim=pow(1.-n.z,3.2);
 vec3 atm=kind>1.5&&kind<2.5?vec3(.25,.55,1.):mix(b,vec3(.6,.75,1.),.35);
 vec3 res=col*(lit*1.6+(uMode==2?.05:.20))+atm*rim*smoothstep(-.3,.6,nl)*(kind<.5?.35:1.15)+vec3(1.,.35,.08)*em*1.9;
 res+=vec3(1.,.93,.8)*sea*pow(max(dot(normalize(L+uFwd),w),0.),70.)*1.2*step(0.,nl);
 float f2=uMode==2?.9:1.7;res=mix(b*f2+.12,res,lod);if(uMode==2)res=mix(vec3(dot(res,vec3(.3,.59,.11))),res,.8);
 o=vec4(res*cov,cov);}`],
  ring: [HEAD + COMMON + CORNER + `layout(location=0) in vec4 aPos;layout(location=1) in vec4 aSun;layout(location=2) in vec4 aCol;layout(location=3) in vec4 aFx;out vec2 uv;out vec4 c;out float vis;out vec3 wp,ctr,sun;out float rad;
void main(){uv=corner();c=aCol;float t=aCol.a*6.28;vec3 N=normalize(vec3(cos(t)*.42,1.,sin(t)*.42)),X=normalize(cross(N,vec3(0,0,1))),Y=cross(N,X);float d=length(aPos.xyz-uEye);vis=smoothstep(3.,9.,aPos.w*uPx/d);wp=aPos.xyz+(X*uv.x+Y*uv.y)*aPos.w*2.5;ctr=aPos.xyz;sun=aSun.xyz;rad=aPos.w;
 gl_Position=aFx.w<.5||vis<=0.?vec4(2,2,2,1):uVP*vec4(wp,1.);}`,
    HEAD + COMMON + NOISE + `in vec2 uv;in vec4 c;in float vis;in vec3 wp,ctr,sun;in float rad;out vec4 o;void main(){float r=length(uv)*2.5;if(r<1.35||r>2.45)discard;float b=.35+.65*vn(vec3(r*17.,c.a*30.,0.));b*=1.-.85*smoothstep(.05,.0,abs(r-2.02));
 float e=smoothstep(1.35,1.5,r)*smoothstep(2.45,2.3,r);vec3 L=normalize(sun-ctr),q=wp-ctr;float al=dot(q,L);float sh=al<0.?smoothstep(.92,1.08,length(q-L*al)/rad):1.;
 if(uMode==1){float g=step(.5,fract(r*7.))*.7+.15;o=vec4(c.rgb*g*e*vis*.6,0.);return;}
 float a=b*e*vis*.8;o=vec4(mix(c.rgb,vec3(.95,.88,.78),.55)*a*(.08+.9*sh),a);}`],
  line: [HEAD + COMMON + `layout(location=0) in vec4 aPos;layout(location=1) in vec4 aCol;uniform float uFade;out vec4 c;flat out int k;out vec3 w;void main(){float d=length(aPos.xyz-uEye);c=aCol*(uFade>0.?smoothstep(uFade,uFade*.25,d):1.);w=aPos.xyz;gl_Position=uVP*vec4(aPos.xyz,1.);}`,
    HEAD + COMMON + `in vec4 c;in vec3 w;out vec4 o;uniform float uSweep;void main(){float s=1.;if(uSweep>.5){float a=fract((atan(w.z,w.x)-uTime*.25)/6.2832);s=.55+3.5*pow(a,14.);}o=vec4(c.rgb*c.a*s,0.);}`],
  link: [HEAD + COMMON + `layout(location=0) in vec4 aL;uniform sampler2D uPos;uniform float uFocus,uBase;out float t,sd,hi;out vec3 col;
vec4 at(float i){int k=int(i);return texelFetch(uPos,ivec2(k&255,k>>8),0);}
void main(){vec4 a=at(aL.x),b=at(aL.y);t=aL.z;sd=aL.w;hi=(uFocus>=0.&&(abs(aL.x-uFocus)<.5||abs(aL.y-uFocus)<.5))?1.:0.;float D=distance(a.xyz,b.xyz);
 vec3 m=(a.xyz+b.xyz)*.5+vec3(0,D*.22+2.,0);vec3 p=mix(mix(a.xyz,m,t),mix(m,b.xyz,t),t);if(uFocus>=0.&&abs(aL.y-uFocus)<.5)t=1.-t;
 float g=a.w*(1.-t)+b.w*t;col=.55+.45*cos(6.2832*(g+vec3(.0,.33,.67)));gl_Position=uVP*vec4(p,1.);}`,
    HEAD + COMMON + `in float t,sd,hi;in vec3 col;uniform float uBase,uHi;out vec4 o;void main(){float x=fract(t-uTime*(.10+sd*.08)-sd);float pl=pow(x,22.)+.6*pow(x,90.);
 vec3 c=uMode==1?mix(vec3(.1,.7,1.),vec3(1.,.62,.15),hi):uMode==2?vec3(.75,.82,.95):mix(col,vec3(.75,.85,1.),.35);
 float a=uBase*(.05+pl*.55)+hi*(.30+pl*2.2)*uHi;if(uMode==2)a*=.55;o=vec4(c*a,0.);}`],
  down: [QUADV, HEAD + `in vec2 uv;out vec4 o;uniform sampler2D uTex;uniform vec2 uPxl;uniform float uFirst;void main(){vec3 s=vec3(0);for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){float w=(x==0?2.:1.)*(y==0?2.:1.);s+=min(texture(uTex,uv+vec2(x,y)*uPxl*1.2).rgb,vec3(24.))*w;}s/=16.;
 if(uFirst>.5){float l=max(s.r,max(s.g,s.b));s*=smoothstep(.45,1.5,l);}o=vec4(s,1.);}`],
  up: [QUADV, HEAD + `in vec2 uv;out vec4 o;uniform sampler2D uTex;uniform vec2 uPxl;void main(){vec3 s=vec3(0);for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){float w=(x==0?2.:1.)*(y==0?2.:1.);s+=texture(uTex,uv+vec2(x,y)*uPxl).rgb*w;}o=vec4(s/16.*.82,0.);}`],
  post: [QUADV, HEAD + NOISE + `in vec2 uv;out vec4 o;uniform sampler2D uTex,uBloom;uniform vec2 uRes;uniform float uTime,uGlow;uniform int uMode;
void main(){vec2 p=uv-.5;float r2=dot(p,p);float ab=(uMode==1?.0035:.0016)*r2*4.;vec3 c=vec3(texture(uTex,uv+p*ab).r,texture(uTex,uv).g,texture(uTex,uv-p*ab).b);vec3 bl=texture(uBloom,uv).rgb;
 c+=bl*(uMode==2?.32:uMode==1?.5:.40)*uGlow;c*=uMode==2?1.12:1.18;
 if(uMode==1){float l=dot(c,vec3(.3,.55,.15));float warm=smoothstep(.02,.35,c.r-c.b);c=mix(l*vec3(.28,1.02,1.32),c,.30+warm*.7);c*=.94+.06*sin(uv.y*uRes.y*1.5708);}
 c*=1.-(uMode==2?.9:1.15)*r2;c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);c=pow(clamp(c,0.,1.),vec3(1./2.2));
 c+=(h31(vec3(gl_FragCoord.xy,fract(uTime)*61.))-.5)*(uMode==2?.026:.014);o=vec4(c,1.);}`],
  back: [QUADV, HEAD + NOISE + `in vec2 uv;out vec4 o;uniform sampler2D uTex;uniform vec2 uRes;uniform float uTime,uLight;uniform int uMode;
float h21(vec2 p){return h31(vec3(p,7.));}
vec3 layer(vec2 p,float sc,float dens,float sp){p*=sc;p+=vec2(uTime*sp,uTime*sp*.35);vec2 i=floor(p),f=fract(p)-.5;float h=h21(i);if(h>dens)return vec3(0);vec2 of=vec2(h21(i+3.1),h21(i+7.7))-.5;
 float d=length(f-of*.7),t=h/dens;float tw=.65+.35*sin(uTime*(.6+t*2.)+t*60.);float s=(.034+.06*pow(t,8.));vec3 c=mix(vec3(.62,.76,1.),vec3(1.,.84,.66),h21(i+11.));return c*(smoothstep(s,.0,d)+.05*s/(d*d*9.+.02)*step(.9,t))*tw;}
void main(){float as=uRes.x/uRes.y;vec2 p=vec2(uv.x*as,uv.y);vec2 dr=vec2(sin(uTime*.011),cos(uTime*.013))*.045;vec3 c=texture(uTex,(uv-.5)*.88+.5+dr).rgb;c=pow(c*(uMode==2?4.2:1.55),vec3(1./2.2));
 if(uMode==1){vec2 g=abs(fract(p*14.+vec2(uTime*.02,0.))-.5);float px=14./uRes.y;c+=vec3(.05,.42,.60)*(smoothstep(.5-px*1.3,.5,max(g.x,g.y)))*.30;vec2 q=p-vec2(as*.80,.30);float r=length(q),a=atan(q.y,q.x);
  for(int i=0;i<4;i++){float R=.13+.075*float(i);float dir=mod(float(i),2.)<.5?1.:-1.;c+=vec3(.08,.65,.85)*smoothstep(.0026,.0,abs(r-R))*step(.32,fract(a*(.4775+.3183*float(i))+uTime*.02*dir*(1.+float(i)*.4)))*.55;}
  c+=vec3(.0,.35,.5)*pow(fract((a-uTime*.3)/6.2832),9.)*step(r,.355)*.35;c+=vec3(.0,.10,.14)*pow(fract(uv.y+uTime*.035),40.);c+=layer(p,16.,.10,.015)*.5;}
 else{c+=layer(p,46.,.30,.012)*.9+layer(p+3.,26.,.22,.018)*1.3+layer(p+9.,13.,.16,.026)*1.7;if(uMode==2)c+=layer(p+5.,70.,.30,.008)*.6;
  float k=floor(uTime/11.),t=fract(uTime/11.)*11.;if(t<1.1){vec2 s=vec2(h21(vec2(k,1.))*as,.55+.45*h21(vec2(k,2.))),v=normalize(vec2(h21(vec2(k,5.))-.5,-.45));vec2 q=p-s-v*t*.75;float al=dot(q,-v),pe=length(q+v*al);c+=vec3(.8,.9,1.)*smoothstep(.0022,.0,pe)*smoothstep(.22,.0,al)*step(0.,al)*sin(t/1.1*3.1416);}}
 c*=uLight*(1.-.35*dot(uv-.5,uv-.5)*2.);c+=(h21(gl_FragCoord.xy+fract(uTime)*17.)-.5)/200.;o=vec4(c,1.);}`],
};

// ---------------------------------------------------------------- WebGL helpers
class GL {
  constructor(canvas, opts) {
    const gl = (this.gl = canvas.getContext('webgl2', Object.assign({ alpha: false, antialias: false, depth: false, powerPreference: 'high-performance' }, opts)));
    if (!gl) throw new Error('WebGL2 is not available');
    this.hdr = !!gl.getExtension('EXT_color_buffer_float') || !!gl.getExtension('EXT_color_buffer_half_float');
    gl.getExtension('OES_texture_float_linear');
    this.programs = {}; this.empty = gl.createVertexArray();
  }
  use(name) {
    const gl = this.gl;
    let p = this.programs[name];
    if (!p) {
      const id = gl.createProgram();
      SH[name].forEach((src, i) => {
        const s = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER);
        gl.shaderSource(s, src); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(name + ': ' + gl.getShaderInfoLog(s));
        gl.attachShader(id, s);
      });
      gl.linkProgram(id);
      if (!gl.getProgramParameter(id, gl.LINK_STATUS) && !gl.isContextLost()) throw new Error(name + ': ' + gl.getProgramInfoLog(id));
      p = this.programs[name] = { id, u: {} };
    }
    gl.useProgram(p.id); this.cur = p;
    return this;
  }
  set(values) {
    const gl = this.gl, p = this.cur;
    for (const k in values) {
      if (!(k in p.u)) p.u[k] = gl.getUniformLocation(p.id, k);
      const l = p.u[k], v = values[k];
      if (l === null) continue;
      if (k === 'uMode' || (v && v.tex)) {
        if (k === 'uMode') gl.uniform1i(l, v);
        else { gl.activeTexture(gl.TEXTURE0 + v.unit); gl.bindTexture(v.cube ? gl.TEXTURE_CUBE_MAP : gl.TEXTURE_2D, v.tex); gl.uniform1i(l, v.unit); }
      } else if (typeof v === 'number') gl.uniform1f(l, v);
      else if (v.length === 2) gl.uniform2fv(l, v); else if (v.length === 3) gl.uniform3fv(l, v); else if (v.length === 9) gl.uniformMatrix3fv(l, false, v); else if (v.length === 16) gl.uniformMatrix4fv(l, false, v);
    }
    return this;
  }
  /** A VAO over one interleaved buffer of vec4s. */
  mesh(data, vec4s, instanced, dynamic) {
    const gl = this.gl, vao = gl.createVertexArray(), buf = gl.createBuffer();
    gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, data, dynamic ? gl.DYNAMIC_DRAW : gl.STATIC_DRAW);
    for (let i = 0; i < vec4s; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, vec4s * 16, i * 16); if (instanced) gl.vertexAttribDivisor(i, 1); }
    gl.bindVertexArray(null);
    return { vao, buf, n: data.length / (vec4s * 4) };
  }
  free(m) { if (m) { this.gl.deleteVertexArray(m.vao); this.gl.deleteBuffer(m.buf); } }
  points(m, n) { const gl = this.gl; gl.bindVertexArray(m.vao); gl.drawArrays(gl.POINTS, 0, Math.min(m.n, n || m.n)); }
  lines(m) { const gl = this.gl; gl.bindVertexArray(m.vao); gl.drawArrays(gl.LINES, 0, m.n); }
  quads(m) { const gl = this.gl; gl.bindVertexArray(m.vao); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, m.n); }
  screen() { const gl = this.gl; gl.bindVertexArray(this.empty); gl.drawArrays(gl.TRIANGLES, 0, 3); }
  strip() { const gl = this.gl; gl.bindVertexArray(this.empty); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); }
  target(w, h) {
    const gl = this.gl, tex = gl.createTexture(), fb = gl.createFramebuffer();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    if (this.hdr) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.HALF_FLOAT, null); else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    return { tex, fb, w, h };
  }
  drop(t) { if (t) { this.gl.deleteTexture(t.tex); this.gl.deleteFramebuffer(t.fb); } }
  lose() { const e = this.gl.getExtension('WEBGL_lose_context'); if (e) e.loseContext(); }
}

// ---------------------------------------------------------------- the galaxy renderer
class Engine {
  constructor(canvas, opts) {
    this.canvas = canvas; this.o = opts; this.g = new GL(canvas); this.scale = 1;
    this.cam = { target: [0, 0, 0], dist: 1500, yaw: 0.6, pitch: 0.62 };
    this.focus = -1; this.hover = -1; this.active = -1; this.flash = new Map(); this.slow = 0; this.avg = 16;
  }
  load(cosmos) {
    const g = this.g;
    this.c = cosmos;
    this.pos = new Float32Array(Math.max(1, cosmos.planets.length) * 3);
    const rows = Math.max(1, Math.ceil(cosmos.planets.length / 256));
    this.posTexData = new Float32Array(256 * rows * 4); this.posRows = rows;
    const gl = g.gl;
    if (!this.posTex) this.posTex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, this.posTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, 256, rows, 0, gl.RGBA, gl.FLOAT, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    this.planetData = new Float32Array(cosmos.planets.length * 16);
    ['planets', 'links'].forEach((k) => { g.free(this['m_' + k]); });
    this.m_planets = g.mesh(this.planetData, 4, true, true);
    const SEG = 28, L = new Float32Array(cosmos.links.length * SEG * 2 * 4);
    let k = 0;
    cosmos.links.forEach(([a, b], i) => { const s = (i * 0.618) % 1; for (let j = 0; j < SEG; j++) for (const e of [j, j + 1]) { L[k++] = a; L[k++] = b; L[k++] = e / SEG; L[k++] = s; } });
    this.m_links = g.mesh(L, 1);
    this.near = cosmos.planets.map(() => new Set());
    cosmos.links.forEach(([a, b]) => { this.near[a].add(b); this.near[b].add(a); });
    this.restyle();
  }
  /** Everything that depends on the style: colours, sky, stars, gas, orbits. */
  restyle() {
    const g = this.g, gl = g.gl, c = this.c, mode = MODE[this.o.style], q = QUALITY[this.o.quality] || QUALITY.auto, R = c.radius, r = rng(7);
    const gauss = () => (r() + r() + r() - 1.5) / 1.5;
    for (const s of c.systems) {
      s.col = mode === 1 ? [[0.12, 0.78, 1], [0.12, 0.95, 0.85], [1, 0.62, 0.16]][s.key === '' ? 0 : hash(s.key) % 7 === 0 ? 2 : hash(s.key) % 2] : mode === 2 ? [[1, 0.93, 0.82], [1, 0.8, 0.55], [0.75, 0.85, 1], [1, 0.62, 0.38]][hash(s.key) % 4] : hsl(s.hue, 0.95, 0.62);
    }
    for (const p of c.planets) {
      const s = c.systems[p.sys], h = p.seed;
      p.kind = p.ring && h < 0.75 ? 1 : [2, 0, 3, 1, 4, 2, 0, 1][Math.floor(h * 8)];
      p.col = mode === 1 ? s.col : mode === 2 ? [[0.55, 0.42, 0.33], [0.78, 0.62, 0.45], [0.55, 0.58, 0.62], [0.72, 0.42, 0.28]][Math.floor(h * 97) % 4] : hsl((s.hue + (((h * 13) % 1) - 0.5) * 0.62 + 1) % 1, 0.72, 0.58);
    }
    // stars
    const st = new Float32Array(q.stars * 8);
    for (let i = 0; i < q.stars; i++) {
      const o = i * 8, bulge = i % 9 === 0;
      let rad, a, y;
      if (bulge) { rad = 48 + Math.pow(r(), 2.2) * R * 0.3; a = r() * 6.283; y = gauss() * 60 * Math.exp(-rad / (R * 0.16)); }
      else { rad = 90 + Math.pow(r(), 0.72) * (R * 1.12 - 90); const arm = Math.floor(r() * 4); const w = (arm % 2 ? 0.34 : 0.24) + 30 / rad; a = r() < 0.2 ? r() * 6.283 : armAngle(rad, arm, 4) + gauss() * w + 0.05; y = gauss() * (9 + 22 * Math.exp(-rad / 260)); }
      st[o] = Math.cos(a) * rad; st[o + 1] = y; st[o + 2] = Math.sin(a) * rad;
      const big = Math.pow(r(), 14), t = r();
      st[o + 3] = 0.75 + big * 4.2;
      let col = bulge ? [1, 0.78, 0.52] : t < 0.55 ? [0.62, 0.76, 1] : t < 0.8 ? [1, 0.95, 0.88] : [1, 0.68, 0.45];
      if (mode === 0 && !bulge) col = V.mix(col, hsl((0.62 + (rad / R) * 0.32 + gauss() * 0.06 + 1) % 1, 0.9, 0.66), 0.55);
      if (mode === 1) col = [0.2, 0.75, 1];
      const b = (mode === 1 ? 0.5 : mode === 2 ? 0.72 : 0.62) * (0.4 + r() * 0.8) * (1 + big * 3) * (rad > R ? 0.45 : 1);
      st[o + 4] = col[0] * b; st[o + 5] = col[1] * b; st[o + 6] = col[2] * b; st[o + 7] = r();
    }
    // far stars on the sky sphere
    const fn = 5200, ff = new Float32Array(fn * 8);
    for (let i = 0; i < fn; i++) {
      const o = i * 8, z = r() * 2 - 1, a = r() * 6.283, w = Math.sqrt(1 - z * z), big = Math.pow(r(), 22), b = 0.12 + r() * 0.35 + big * 2.4, t = r();
      ff.set([w * Math.cos(a), z, w * Math.sin(a), 0.9 + big * 3, ...(mode === 1 ? [0.35, 0.8, 1] : t < 0.6 ? [0.72, 0.83, 1] : [1, 0.86, 0.7]).map((x) => x * b * (mode === 1 ? 0.5 : 1)), r()], o);
    }
    // glowing gas along the arms, dark dust on their inner edge
    const gn = mode === 1 ? 0 : q.gas, ga = new Float32Array(gn * 8);
    for (let i = 0; i < gn; i++) {
      const o = i * 8, dark = i % 3 === 0, rad = 120 + Math.pow(r(), 0.85) * (R * 0.95 - 120), arm = Math.floor(r() * 4), a = armAngle(rad, arm, 4) + gauss() * 0.22 + (dark ? -0.2 : 0.03);
      const size = 45 + r() * 95, k = 0.045 + r() * 0.05;
      let col = mode === 2 ? V.mix([0.36, 0.52, 0.95], [0.95, 0.42, 0.42], r() < 0.22 ? 0.85 : 0.08 + 0.3 * r()) : hsl((0.52 + (rad / R) * 0.34 + gauss() * 0.16 + (r() < 0.12 ? 0.28 : 0) + 1) % 1, 0.85, 0.5);
      col = col.map((x) => x * k * (mode === 2 ? 0.3 : 0.62));
      ga.set([Math.cos(a) * rad, gauss() * 12, Math.sin(a) * rad, size, ...(dark ? [0.004, 0.0025, 0.004, mode === 2 ? 0.34 : 0.24] : [...col, 0])], o);
    }
    // orbits, and the HUD's polar grid
    const ob = [], gr = [];
    for (const s of c.systems) {
      const n = 112, p = [0, 0, 0];
      s.orbits.forEach((orb) => {
        const pts = [];
        for (let i = 0; i <= n; i++) { planetPos({ phase: (i / n) * 6.28319, speed: 0, r: orb.r, inc: orb.inc, node: orb.node }, s, 0, p); pts.push([...p]); }
        const k = mode === 1 ? 0.34 : mode === 2 ? 0.1 : 0.2;
        for (let i = 0; i < n; i++) { if (mode === 1 && i % 4 === 3) continue; for (const e of [pts[i], pts[i + 1]]) ob.push(...e, s.key === '' ? 1 : 0, ...V.mix(s.col, [1, 1, 1], 0.25), k); }
      });
    }
    if (mode === 1) {
      const add = (x, z, a) => gr.push(x, -14, z, 0, 0.1, 0.62, 0.9, a);
      for (let q2 = 100; q2 <= R + 60; q2 += 100) for (let i = 0; i < 180; i++) { const a = (i / 180) * 6.28319, b = ((i + 1) / 180) * 6.28319, al = q2 % 500 === 0 ? 0.2 : 0.085; add(Math.cos(a) * q2, Math.sin(a) * q2, al); add(Math.cos(b) * q2, Math.sin(b) * q2, al); }
      for (let i = 0; i < 72; i++) { const a = (i / 72) * 6.28319, major = i % 6 === 0, r0 = major ? 60 : R + 40; for (let k = 0, m = major ? 16 : 1; k < m; k++) { const x = r0 + ((R + 60 - r0) * k) / m, y = r0 + ((R + 60 - r0) * (k + 1)) / m; add(Math.cos(a) * x, Math.sin(a) * x, 0.1); add(Math.cos(a) * y, Math.sin(a) * y, 0.1); } }
    }
    const suns = [];
    for (const s of c.systems) if (s.sun) suns.push(s.x, s.y, s.z, s.sun, ...s.col, s.seed);
    const make = { stars: [st, 2], far: [ff, 2], gas: [ga, 2, true], orbits: [new Float32Array(ob), 2], grid: [new Float32Array(gr), 2], suns: [new Float32Array(suns), 2, true] };
    for (const k in make) { g.free(this['m_' + k]); this['m_' + k] = g.mesh(...make[k]); }
    // bake the sky
    const S = 512, F = [[0, 0, -1, 0, -1, 0, 1, 0, 0], [0, 0, 1, 0, -1, 0, -1, 0, 0], [1, 0, 0, 0, 0, 1, 0, 1, 0], [1, 0, 0, 0, 0, -1, 0, -1, 0], [1, 0, 0, 0, -1, 0, 0, 0, 1], [-1, 0, 0, 0, -1, 0, 0, 0, -1]];
    if (this.sky) gl.deleteTexture(this.sky);
    this.sky = gl.createTexture(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_CUBE_MAP, this.sky);
    for (let i = 0; i < 6; i++) gl.texImage2D(gl.TEXTURE_CUBE_MAP_POSITIVE_X + i, 0, g.hdr ? gl.RGBA16F : gl.RGBA8, S, S, 0, gl.RGBA, g.hdr ? gl.HALF_FLOAT : gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_CUBE_MAP, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_CUBE_MAP, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.viewport(0, 0, S, S); gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST);
    for (let i = 0; i < 6; i++) { gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_CUBE_MAP_POSITIVE_X + i, this.sky, 0); g.use('bake').set({ uMode: mode, uFace: new Float32Array(F[i]) }).screen(); }
    gl.deleteFramebuffer(fb);
  }
  resize(w, h, dpr) {
    this.cssW = w; this.cssH = h;
    const W = Math.max(2, Math.round(w * dpr * this.scale)), H = Math.max(2, Math.round(h * dpr * this.scale));
    if (this.W === W && this.H === H) return;
    const g = this.g, gl = g.gl;
    this.W = W; this.H = H; this.canvas.width = W; this.canvas.height = H;
    if (this.scene) { g.drop(this.scene); this.bloom.forEach((b) => g.drop(b)); gl.deleteFramebuffer(this.ms); gl.deleteRenderbuffer(this.rbC); gl.deleteRenderbuffer(this.rbD); }
    this.scene = g.target(W, H); this.bloom = [];
    for (let i = 0, a = W >> 1, b = H >> 1; i < 6 && a > 4 && b > 4; i++, a >>= 1, b >>= 1) this.bloom.push(g.target(a, b));
    const n = g.hdr ? Math.min((QUALITY[this.o.quality] || QUALITY.auto).msaa, ...gl.getInternalformatParameter(gl.RENDERBUFFER, gl.RGBA16F, gl.SAMPLES).slice(0, 1), 4) || 0 : 0;
    this.ms = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, this.ms);
    this.rbC = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, this.rbC); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, n, g.hdr ? gl.RGBA16F : gl.RGBA8, W, H); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, this.rbC);
    this.rbD = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, this.rbD); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, n, gl.DEPTH_COMPONENT24, W, H); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, this.rbD);
  }
  /** Lower the render size when frames are slow, raise it again when there is room. */
  adapt(ms) {
    if (this.o.quality === 'high' || ms > 250) return;
    this.avg += (ms - this.avg) * 0.05;
    if (++this.slow < 60) return;
    if (this.avg > 24 && this.scale > 0.5) { this.scale = Math.max(0.5, this.scale - 0.125); this.slow = 0; }
    else if (this.avg < 13 && this.scale < 1 && this.slow > 600) { this.scale = Math.min(1, this.scale + 0.125); this.slow = 0; }
  }
  camera() {
    const c = this.cam, cp = Math.cos(c.pitch), fwd = [cp * Math.sin(c.yaw), Math.sin(c.pitch), cp * Math.cos(c.yaw)]; // target -> eye
    const eye = V.add(c.target, fwd, c.dist), right = V.norm(V.cross([0, 1, 0], fwd)), up = V.cross(fwd, right);
    const fov = 0.86, tan = Math.tan(fov / 2), asp = this.W / this.H, near = clamp(c.dist * 0.02, 0.05, 20), far = 9000;
    const view = new Float32Array([right[0], up[0], fwd[0], 0, right[1], up[1], fwd[1], 0, right[2], up[2], fwd[2], 0, -V.dot(right, eye), -V.dot(up, eye), -V.dot(fwd, eye), 1]);
    const proj = new Float32Array([1 / (tan * asp), 0, 0, 0, 0, 1 / tan, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, (2 * far * near) / (near - far), 0]);
    Object.assign(this, { eye, right, up, fwd, tan, asp, vp: mul(proj, view), px: this.H / 2 / tan });
  }
  /** World -> CSS pixels; null when behind the camera. */
  project(p) {
    const m = this.vp, w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15];
    if (w <= 0.01) return null;
    const x = (m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12]) / w, y = (m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13]) / w;
    return { x: (x * 0.5 + 0.5) * this.cssW, y: (0.5 - y * 0.5) * this.cssH, w, k: this.cssH / 2 / this.tan / w };
  }
  ray(x, y) { const a = ((x / this.cssW) * 2 - 1) * this.tan * this.asp, b = (1 - (y / this.cssH) * 2) * this.tan; return V.norm(V.add(V.add(V.sub([0, 0, 0], this.fwd), this.right, a), this.up, b)); }
  planetAt(i) { return [this.pos[i * 3], this.pos[i * 3 + 1], this.pos[i * 3 + 2]]; }
  move(t) {
    const c = this.c, tmp = [0, 0, 0], now = Date.now(), lit = this.hover >= 0 ? this.hover : this.focus, friends = lit >= 0 ? this.near[lit] : null;
    c.planets.forEach((p, i) => {
      const s = c.systems[p.sys]; planetPos(p, s, t, tmp);
      this.pos.set(tmp, i * 3);
      this.posTexData.set([tmp[0], tmp[1], tmp[2], s.hue], i * 4);
      const d = i * 16, D = this.planetData, days = (now - p.updated) / 864e5;
      const f = this.flash.get(p.path); let fl = 0;
      if (f !== undefined) { fl = 1 - (now - f) / 2600; if (fl <= 0) { this.flash.delete(p.path); fl = 0; } }
      D[d] = tmp[0]; D[d + 1] = tmp[1]; D[d + 2] = tmp[2]; D[d + 3] = p.size;
      D[d + 4] = s.x; D[d + 5] = s.y; D[d + 6] = s.z; D[d + 7] = p.kind;
      D[d + 8] = p.col[0]; D[d + 9] = p.col[1]; D[d + 10] = p.col[2]; D[d + 11] = p.seed;
      D[d + 12] = days < 7 ? 1 - days / 8 : 0; D[d + 13] = i === this.hover || i === this.focus ? 1 : friends && friends.has(i) ? 0.8 : i === this.active ? 0.6 : 0; D[d + 14] = fl; D[d + 15] = p.ring ? 1 : 0;
    });
  }
  /** t: seconds of real time (twinkle), ot: orbit time. */
  draw(t, ot) {
    const g = this.g, gl = g.gl, mode = MODE[this.o.style], glow = this.o.glow / 100, c = this.c;
    if (!c || !this.scene || gl.isContextLost()) return;
    this.move(ot); this.camera();
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.posTex); gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 256, this.posRows, gl.RGBA, gl.FLOAT, this.posTexData);
    if (c.planets.length) { gl.bindBuffer(gl.ARRAY_BUFFER, this.m_planets.buf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.planetData); }
    const U = { uVP: this.vp, uEye: this.eye, uRight: this.right, uUp: this.up, uFwd: this.fwd, uTime: t % 3600, uPx: this.px, uGlow: glow, uMode: mode }, dist = this.cam.dist;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.ms); gl.viewport(0, 0, this.W, this.H); gl.depthMask(true); gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND);
    const sky = { tex: this.sky, unit: 0, cube: true };
    g.use('skybox').set(U).set({ uTan: [this.tan * this.asp, this.tan], uSky: sky }).screen();
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    g.use('star').set(U).set({ uFar: 1 }).points(this.m_far);
    gl.enable(gl.DEPTH_TEST);
    const quads = (name, m, extra) => { if (m.n) g.use(name).set(U).set(extra || {}).quads(m); };
    // solid things first, so everything see-through is hidden behind them
    const RS = 4.4, HR = 15;
    quads('sun', this.m_suns, { uK: 1 });
    quads('planet', this.m_planets, { uK: 1 });
    gl.depthMask(false);
    quads('gas', this.m_gas);
    g.use('star').set(U).set({ uFar: 0 }).points(this.m_stars);
    if (V.len(this.eye) > RS * 3) g.use('hole').set(U).set({ uRs: RS, uR: HR, uSky: sky }).strip();
    if (this.m_grid.n) g.use('line').set(U).set({ uFade: 0, uSweep: 1 }).lines(this.m_grid);
    g.use('line').set(U).set({ uFade: Math.max(700, 0), uSweep: 0 }).lines(this.m_orbits);
    const lit = this.hover >= 0 ? this.hover : this.focus >= 0 ? this.focus : this.active;
    if (this.o.trails !== 'off' && this.m_links.n) g.use('link').set(U).set({ uPos: { tex: this.posTex, unit: 1 }, uFocus: lit, uHi: lit >= 0 ? 1 / (1 + c.planets[lit].degree / 14) : 1, uBase: this.o.trails === 'all' ? clamp(dist / 1900, 0.10, 0.6) : 0 }).lines(this.m_links);
    quads('ring', this.m_planets);
    quads('planet', this.m_planets, { uK: 4 });
    quads('sun', this.m_suns, { uK: 7 });
    gl.depthMask(true); gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, this.ms); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, this.scene.fb); gl.blitFramebuffer(0, 0, this.W, this.H, 0, 0, this.W, this.H, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    let src = this.scene;
    this.bloom.forEach((b, i) => { gl.bindFramebuffer(gl.FRAMEBUFFER, b.fb); gl.viewport(0, 0, b.w, b.h); g.use('down').set({ uTex: { tex: src.tex, unit: 0 }, uPxl: [1 / src.w, 1 / src.h], uFirst: i ? 0 : 1 }).screen(); src = b; });
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
    for (let i = this.bloom.length - 1; i > 0; i--) { const a = this.bloom[i], b = this.bloom[i - 1]; gl.bindFramebuffer(gl.FRAMEBUFFER, b.fb); gl.viewport(0, 0, b.w, b.h); g.use('up').set({ uTex: { tex: a.tex, unit: 0 }, uPxl: [1 / a.w, 1 / a.h] }).screen(); }
    gl.disable(gl.BLEND);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, this.W, this.H);
    g.use('post').set({ uTex: { tex: this.scene.tex, unit: 0 }, uBloom: { tex: (this.bloom[0] || this.scene).tex, unit: 2 }, uRes: [this.W, this.H], uTime: t % 3600, uGlow: glow, uMode: mode }).screen();
  }
}

// ---------------------------------------------------------------- the galaxy tab
class CosmosView extends ItemView {
  constructor(leaf, plugin) { super(leaf); this.plugin = plugin; this.navigation = false; }
  getViewType() { return VIEW; }
  getDisplayText() { return 'Hikari Cosmos'; }
  getIcon() { return 'orbit'; }
  get s() { return this.plugin.settings; }

  async onOpen() {
    const el = this.contentEl; el.empty(); el.addClass('cosmos-view');
    this.canvas = el.createEl('canvas', { cls: 'cosmos-gl' });
    this.over = el.createEl('canvas', { cls: 'cosmos-over' });
    this.card = el.createDiv({ cls: 'cosmos-card' });
    const bar = el.createDiv({ cls: 'cosmos-bar' });
    this.styleBtns = {};
    for (const k in STYLES) { const b = (this.styleBtns[k] = bar.createEl('button', { text: STYLES[k] })); b.addEventListener('click', () => this.plugin.setStyle(k)); }
    bar.createDiv({ cls: 'cosmos-sep' });
    const icon = (name, label, fn) => { const b = bar.createEl('button', { cls: 'cosmos-icon', attr: { 'aria-label': label } }); setIcon(b, name); b.addEventListener('click', fn); return b; };
    icon('search', 'Fly to a note', () => new FlyModal(this.app, this).open());
    icon('home', 'Whole galaxy', () => this.home());
    this.tourBtn = icon('play', 'Autopilot', () => this.tour(!this.touring));
    this.t0 = performance.now(); this.orbit = 0; this.mouse = null; this.last = this.t0; this.idle = this.t0;
    try { this.engine = new Engine(this.canvas, this.s); this.reload(); } catch (e) { console.error('[Hikari Cosmos]', e); this.engine = null; el.createDiv({ cls: 'cosmos-error', text: 'The galaxy needs WebGL2 (hardware acceleration in Obsidian settings). ' + e.message }); return; }
    this.input();
    this.canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); this.lost = true; });
    this.canvas.addEventListener('webglcontextrestored', () => { const cam = this.engine.cam; this.engine = new Engine(this.canvas, this.s); this.engine.cam = cam; this.lost = false; this.reload(); });
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (this.s.intro && !still) { Object.assign(this.engine.cam, { dist: 5200, yaw: 2.4, pitch: 1.25 }); this.home(3.6); } else this.home(0);
    const win = this.containerEl.win || window;
    const loop = (now) => { this.raf = win.requestAnimationFrame(loop); this.tick(now); };
    this.raf = win.requestAnimationFrame(loop); this.win = win;
  }
  async onClose() { if (this.win) this.win.cancelAnimationFrame(this.raf); if (this.engine) { this.engine.g.lose(); this.engine = null; } }

  reload() {
    if (!this.engine || this.lost) return;
    const keep = this.engine.c && this.engine.focus >= 0 ? this.engine.c.planets[this.engine.focus].path : null;
    this.engine.load(buildCosmos(this.plugin.notes()));
    this.engine.focus = keep ? this.indexOf(keep) : -1; this.engine.hover = -1;
    this.setActive(); this.syncBar();
  }
  indexOf(path) { return this.engine.c.planets.findIndex((p) => p.path === path); }
  setActive() { const f = this.app.workspace.getActiveFile(); if (this.engine && this.engine.c) this.engine.active = f ? this.indexOf(f.path) : -1; }
  syncBar() { for (const k in this.styleBtns) this.styleBtns[k].toggleClass('is-on', k === this.s.style); this.contentEl.dataset.style = this.s.style; }

  // --- camera
  fly(to, sec = 1.6) {
    const c = this.engine.cam, from = { target: [...c.target], dist: c.dist, yaw: c.yaw, pitch: c.pitch };
    let yaw = to.yaw === undefined ? c.yaw : to.yaw; yaw = from.yaw + ((((yaw - from.yaw + Math.PI) % 6.28319) + 6.28319) % 6.28319) - Math.PI;
    this.flight = { from, to: { target: to.target, planet: to.planet, dist: to.dist, yaw, pitch: to.pitch === undefined ? c.pitch : to.pitch }, t: 0, sec: Math.max(0.001, sec) };
  }
  home(sec = 2) { this.engine.focus = -1; this.fly({ target: [0, 0, 0], dist: this.engine.c.radius * 1.75, pitch: 0.62 }, sec); }
  flySystem(i, sec) { const s = this.engine.c.systems[i]; this.engine.focus = -1; this.fly({ target: [s.x, s.y, s.z], dist: s.radius * 2.5, pitch: 0.5 }, sec); }
  flyPlanet(i, sec) {
    const e = this.engine, p = e.c.planets[i], s = e.c.systems[p.sys]; e.focus = i;
    const at = e.planetAt(i), out = Math.atan2(at[0] - s.x, at[2] - s.z); // look from the sunlit side
    this.fly({ planet: i, target: at, dist: p.size * 9 + 5, yaw: out + Math.PI * 0.68, pitch: 0.24 }, sec);
  }
  flyPath(path) { const i = this.indexOf(path); if (i >= 0) this.flyPlanet(i, 2.4); }
  tour(on) { this.touring = on; this.tourAt = 0; setIcon(this.tourBtn, on ? 'pause' : 'play'); this.tourBtn.toggleClass('is-on', on); if (!on) this.idle = performance.now(); }

  input() {
    const c = this.over;
    let drag = null;
    const xy = (e) => { const r = c.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
    const stop = () => { this.flight = null; this.idle = performance.now(); if (this.touring) this.tour(false); };
    c.addEventListener('pointerdown', (e) => { c.setPointerCapture(e.pointerId); drag = { ...xy(e), moved: 0, pan: e.button !== 0 || e.shiftKey, button: e.button }; });
    c.addEventListener('pointermove', (e) => {
      const p = xy(e); this.mouse = p;
      if (!drag) return;
      const dx = p.x - drag.x, dy = p.y - drag.y; drag.x = p.x; drag.y = p.y; drag.moved += Math.abs(dx) + Math.abs(dy);
      if (drag.moved < 5) return;
      stop();
      const E = this.engine, cam = E.cam;
      if (drag.pan) { E.focus = -1; const k = (cam.dist * E.tan * 2) / E.cssH; cam.target = V.add(V.add(cam.target, E.right, -dx * k), E.up, dy * k); }
      else { cam.yaw -= dx * 0.005; cam.pitch = clamp(cam.pitch + dy * 0.005, -1.5, 1.5); this.spinV = -dx * 0.005; }
    });
    c.addEventListener('pointerup', (e) => { const d = drag; drag = null; if (d && d.moved < 5 && d.button === 0) { this.idle = performance.now(); this.click(e); } });
    c.addEventListener('pointercancel', () => { drag = null; });
    c.addEventListener('pointerleave', () => { this.mouse = null; });
    c.addEventListener('contextmenu', (e) => e.preventDefault());
    c.addEventListener('dblclick', (e) => { if (!this.pick(xy(e))) this.home(); });
    c.addEventListener('wheel', (e) => {
      e.preventDefault(); stop();
      const E = this.engine, cam = E.cam, f = Math.exp(clamp(e.deltaY * (e.deltaMode ? 30 : 1), -240, 240) * 0.0016), m = xy(e);
      const min = E.focus >= 0 ? E.c.planets[E.focus].size * 2.2 : 6, d = clamp(cam.dist * f, min, E.c.radius * 4), k = 1 - d / cam.dist;
      if (E.focus < 0) {
        if (k > 0) { // zoom towards what is under the cursor
          const h = this.pick(m), ray = E.ray(m.x, m.y); let P = null;
          if (h) P = h.planet !== undefined ? E.planetAt(h.planet) : [E.c.systems[h.system].x, E.c.systems[h.system].y, E.c.systems[h.system].z];
          else if (Math.abs(ray[1]) > 0.05) { const t = (cam.target[1] - E.eye[1]) / ray[1]; if (t > 0 && t < cam.dist * 3) P = V.add(E.eye, ray, t); }
          if (P) cam.target = V.mix(cam.target, P, Math.min(1, k * (h ? 1.6 : 1)));
        } else cam.target = V.mix(cam.target, [0, 0, 0], clamp((d / E.c.radius - 0.4) * 0.12, 0, 0.3));
      } else if (k < 0 && d > 90) E.focus = -1;
      cam.dist = d;
    }, { passive: false });
    this.contentEl.tabIndex = -1;
    this.contentEl.addEventListener('keydown', (e) => { if (e.key === 'Escape') this.home(); else if (e.key === '/') { e.preventDefault(); new FlyModal(this.app, this).open(); } });
  }
  pick(m) {
    const E = this.engine; let best = null, bd = 1e9;
    E.c.planets.forEach((p, i) => {
      const q = E.project(E.planetAt(i)); if (!q) return;
      const R = Math.max(p.size * q.k, 1.5), d = Math.hypot(q.x - m.x, q.y - m.y); if (d < R + (q.w < 600 ? 9 : 3) && d - R + q.w * 0.001 < bd) { bd = d - R + q.w * 0.001; best = { planet: i }; }
    });
    if (best) return best;
    E.c.systems.forEach((s, i) => { const q = E.project([s.x, s.y, s.z]); if (!q || E.cam.dist < s.radius * 3) return; const d = Math.hypot(q.x - m.x, q.y - m.y); if (d < Math.max(16, s.radius * q.k) && d < bd) { bd = d; best = { system: i }; } });
    return best;
  }
  click(e) {
    const r = this.over.getBoundingClientRect(), h = this.pick({ x: e.clientX - r.left, y: e.clientY - r.top });
    this.contentEl.focus({ preventScroll: true });
    if (!h) return;
    if (h.system !== undefined) return this.flySystem(h.system);
    this.flyPlanet(h.planet); this.openNote(this.engine.c.planets[h.planet].path, e.ctrlKey || e.metaKey);
  }
  async openNote(path, tab) {
    const f = this.app.vault.getAbstractFileByPath(path), ws = this.app.workspace; if (!f) return;
    let leaf = null;
    if (!tab && this.s.openIn === 'split') { ws.iterateRootLeaves((l) => { if (!leaf && l !== this.leaf && l.parent !== this.leaf.parent && l.view.getViewType() === 'markdown' && !l.pinned) leaf = l; }); leaf = leaf || ws.createLeafBySplit(this.leaf, 'vertical'); }
    await (leaf || ws.getLeaf('tab')).openFile(f);
  }

  // --- every frame
  tick(now) {
    const E = this.engine, w = this.contentEl.clientWidth, h = this.contentEl.clientHeight;
    if (!E || this.lost || !w || !h || this.contentEl.doc?.hidden || !this.contentEl.isShown()) { this.last = now; return; }
    const ms = now - this.last, dt = Math.min(0.05, ms / 1000); this.last = now; E.adapt(ms);
    const dpr = Math.min(this.win ? this.win.devicePixelRatio : 1, 2);
    E.resize(w, h, dpr);
    this.step(dt, now); E.draw((now - this.t0) / 1000, this.orbit);
    this.overlay(w, h, dpr, (now - this.t0) / 1000);
  }
  step(dt, now) {
    const E = this.engine, cam = E.cam; this.orbit += (dt * this.s.spin) / 100;
    if (!E.eye) E.camera();
    if (this.touring && !this.flight && now > (this.tourAt || 0)) {
      const c = E.c, r = Math.random(); this.tourAt = now + 7000;
      if (r < 0.15) this.home(4); else if (r < 0.5) this.flySystem(Math.floor(Math.random() * c.systems.length), 4); else if (c.planets.length) this.flyPlanet(Math.floor(Math.random() * c.planets.length), 4);
      this.tourAt += 4000;
    }
    const f = this.flight;
    if (f) {
      f.t = Math.min(1, f.t + dt / f.sec);
      const k = ease(f.t), to = f.to.planet !== undefined ? E.planetAt(f.to.planet) : f.to.target, hop = clamp(V.len(V.sub(to, f.from.target)) / Math.max(f.from.dist, f.to.dist) - 0.6, 0, 6);
      cam.target = V.mix(f.from.target, to, k); cam.dist = Math.exp(Math.log(f.from.dist) + (Math.log(f.to.dist) - Math.log(f.from.dist)) * k) * (1 + hop * 0.35 * Math.sin(Math.PI * k));
      cam.yaw = f.from.yaw + (f.to.yaw - f.from.yaw) * k; cam.pitch = f.from.pitch + (f.to.pitch - f.from.pitch) * k;
      if (f.t >= 1) { this.flight = null; }
    } else {
      if (E.focus >= 0) cam.target = V.mix(cam.target, E.planetAt(E.focus), Math.min(1, dt * 12));
      if (this.spinV) { cam.yaw += this.spinV; this.spinV *= Math.exp(-dt * 6); if (Math.abs(this.spinV) < 1e-5) this.spinV = 0; }
      if (this.touring || now - this.idle > 4000) cam.yaw += dt * 0.022 * (this.s.spin / 100);
    }
    const h = this.mouse && !f ? this.pick(this.mouse) : null;
    E.hover = h && h.planet !== undefined ? h.planet : -1; this.hoverSys = h && h.system !== undefined ? h.system : -1;
    this.over.style.cursor = h ? 'pointer' : 'grab';
    this.info(E.hover >= 0 ? E.hover : E.focus);
  }
  info(i) {
    if (i === this.shown) return; this.shown = i;
    const p = i >= 0 ? this.engine.c.planets[i] : null; this.card.toggleClass('is-on', !!p); if (!p) return;
    this.card.empty();
    this.card.createDiv({ cls: 'cosmos-card-top', text: p.path.includes('/') ? p.path.slice(0, p.path.lastIndexOf('/')) : 'Core' });
    this.card.createDiv({ cls: 'cosmos-card-name', text: p.name });
    const sum = this.plugin.summary(p.path); if (sum) this.card.createDiv({ cls: 'cosmos-card-sum', text: sum });
    const d = Math.floor((Date.now() - p.updated) / 864e5);
    this.card.createDiv({ cls: 'cosmos-card-meta', text: `${p.degree} link${p.degree === 1 ? '' : 's'} · ${d <= 0 ? 'edited today' : d === 1 ? 'edited yesterday' : `edited ${d} days ago`}` });
  }
  overlay(w, h, dpr, t) {
    const E = this.engine, o = this.over, W = Math.round(w * dpr), H = Math.round(h * dpr);
    if (o.width !== W || o.height !== H) { o.width = W; o.height = H; }
    const x = o.getContext('2d'); x.setTransform(dpr, 0, 0, dpr, 0, 0); x.clearRect(0, 0, w, h);
    const hud = this.s.style === 'hud', real = this.s.style === 'real', font = hud ? '"Cascadia Mono", Consolas, monospace' : '"Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif';
    x.textAlign = 'center'; x.lineJoin = 'round';
    const text = (s, X, Y, size, a, col, weight = 500) => { x.font = `${weight} ${size}px ${font}`; x.shadowColor = 'rgba(0,0,0,.9)'; x.shadowBlur = 6; x.fillStyle = col; x.globalAlpha = a; x.fillText(s, X, Y); x.shadowBlur = 0; };
    const ink = hud ? '#9fe9ff' : real ? '#e6e6e6' : '#f2ecff', boxes = [];
    const free = (X, Y, a, b) => { if (boxes.some((q) => Math.abs(q[0] - X) < (q[2] + a) / 2 && Math.abs(q[1] - Y) < (q[3] + b) / 2)) return false; boxes.push([X, Y, a, b]); return true; };
    if (this.s.labels) {
      const near = [];
      E.c.systems.forEach((s, i) => {
        const q = E.project([s.x, s.y, s.z]); if (!q || q.x < -80 || q.x > w + 80) return;
        const R = s.radius * q.k, a = i === this.hoverSys ? 1 : clamp((q.w - s.radius * 1.6) / (s.radius * 1.5), 0, 0.85); if (a <= 0.02) return;
        const Y = q.y - Math.max(14, Math.min(R * 0.62, 120)) - 8, name = hud || !real ? s.name.toUpperCase() : s.name, size = clamp(10 + s.radius * q.k * 0.045, 11, 17);
        x.letterSpacing = hud ? '2px' : real ? '0.5px' : '3px';
        if (i !== this.hoverSys && !free(q.x, Y, name.length * (size * 0.72 + 3) + 14, size * 2.6)) return;
        text(name, q.x, Y, size, a, ink, 600); x.letterSpacing = '0px'; text(`${s.count} note${s.count === 1 ? '' : 's'}`, q.x, Y + size * 0.95, 10, a * 0.6, ink);
        if (hud) { x.globalAlpha = a * 0.5; x.strokeStyle = '#38c8ff'; x.lineWidth = 1; x.beginPath(); x.moveTo(q.x, Y + size * 0.95 + 5); x.lineTo(q.x, q.y - 6); x.stroke(); }
      });
      x.letterSpacing = '0px';
      E.c.planets.forEach((p, i) => { const q = E.project(E.planetAt(i)); if (q && q.x > 0 && q.x < w && q.y > 0 && q.y < h && (q.w < 260 || i === E.hover || i === E.active)) near.push([i, q, p]); });
      near.sort((a, b) => (b[0] === E.hover) - (a[0] === E.hover) || (b[0] === E.focus) - (a[0] === E.focus) || b[2].size / b[1].w - a[2].size / a[1].w);
      near.slice(0, 60).forEach(([i, q, p]) => { const on = i === E.hover || i === E.focus || i === E.active, a = on ? 1 : clamp((260 - q.w) / 120, 0, 0.75), Y = q.y + p.size * q.k + 15; if (a > 0.03 && (free(q.x, Y, p.name.length * 6.4, 15) || i === E.hover)) text(p.name, q.x, Y, on ? 13 : 11.5, a, ink, on ? 600 : 450); });
    }
    // reticles: hovered / focused planet, and the open note
    const mark = (i, col) => {
      const q = i >= 0 && E.project(E.planetAt(i)); if (!q) return; const R = Math.max(9, E.c.planets[i].size * q.k * 1.35 + 5); if (R > h * 0.45) return;
      x.globalAlpha = 0.9; x.strokeStyle = col; x.lineWidth = 1.4;
      for (let k = 0; k < (hud ? 4 : 3); k++) { const n = hud ? 4 : 3, a = t * (hud ? 0.7 : 0.35) + (k * 6.283) / n; x.beginPath(); x.arc(q.x, q.y, R, a, a + (hud ? 0.9 : 1.5)); x.stroke(); }
      if (hud) { x.globalAlpha = 0.5; x.beginPath(); x.arc(q.x, q.y, R + 6, -t, -t + 4); x.setLineDash([2, 5]); x.stroke(); x.setLineDash([]); }
    };
    if (E.active !== E.hover) mark(E.active, hud ? '#ffae3b' : '#8fd9b6');
    mark(E.hover >= 0 ? E.hover : E.focus, hud ? '#6fe3ff' : '#ffffff');
    if (hud) this.frame2d(x, w, h, t);
    x.globalAlpha = 1;
  }
  /** The HUD's frame: brackets, heading tape, readouts. */
  frame2d(x, w, h, t) {
    const E = this.engine, m = 14, L = 34, cam = E.cam; x.globalAlpha = 0.75; x.strokeStyle = '#38c8ff'; x.lineWidth = 1.5;
    for (const [X, Y, sx, sy] of [[m, m, 1, 1], [w - m, m, -1, 1], [m, h - m, 1, -1], [w - m, h - m, -1, -1]]) { x.beginPath(); x.moveTo(X + sx * L, Y); x.lineTo(X + sx * 8, Y); x.lineTo(X, Y + sy * 8); x.lineTo(X, Y + sy * L); x.stroke(); }
    x.font = '10px "Cascadia Mono", Consolas, monospace'; x.fillStyle = '#8fe6ff'; x.textAlign = 'center';
    const deg = (((-cam.yaw * 57.2958) % 360) + 360) % 360, half = Math.min(170, w * 0.22);
    for (let d = -40; d <= 40; d++) { const v = Math.round(deg) + d, X = w / 2 + ((v - deg) / 40) * half; if (v % 5 || Math.abs(X - w / 2) > half) continue; x.globalAlpha = 0.7 * (1 - Math.abs(X - w / 2) / half); const big = v % 15 === 0; x.beginPath(); x.moveTo(X, h - 22); x.lineTo(X, h - (big ? 32 : 27)); x.stroke(); if (big) x.fillText(String((v + 360) % 360).padStart(3, '0'), X, h - 37); }
    x.globalAlpha = 0.65; x.textAlign = 'right';
    [`SYSTEMS ${E.c.systems.length}`, `NOTES ${E.c.planets.length}`, `LINKS ${E.c.links.length}`, `RANGE ${cam.dist.toFixed(cam.dist < 100 ? 1 : 0)}`].forEach((s, i) => x.fillText(s, w - 26, h - 78 + i * 14));
    const cx = w - 62, cy = 74; x.globalAlpha = 0.6;
    for (let i = 0; i < 3; i++) { const a = t * (0.5 - i * 0.35) + i; x.beginPath(); x.arc(cx, cy, 16 + i * 8, a, a + 3.4 - i * 0.6); x.stroke(); }
  }
}

class FlyModal extends FuzzySuggestModal {
  constructor(app, view) { super(app); this.view = view; this.setPlaceholder('Fly to a note…'); }
  getItems() { return this.view.engine.c.planets; }
  getItemText(p) { return p.name; }
  onChooseItem(p) { this.view.flyPath(p.path); }
}

// ---------------------------------------------------------------- the moving backdrop behind all of Obsidian
class Backdrop {
  constructor(settings) { this.s = settings; this.t0 = performance.now(); this.last = 0; }
  start() {
    if (this.canvas) return;
    this.canvas = document.body.createEl('canvas', { cls: 'cosmos-backdrop' }); document.body.prepend(this.canvas);
    try { this.g = new GL(this.canvas, { powerPreference: 'low-power' }); } catch (e) { console.error('[Hikari Cosmos]', e); this.canvas.remove(); this.canvas = null; return; }
    this.canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); this.lost = true; });
    this.canvas.addEventListener('webglcontextrestored', () => { this.g = new GL(this.canvas); this.tex = null; this.w = 0; this.lost = false; });
    const still = window.matchMedia('(prefers-reduced-motion: reduce)');
    const loop = (now) => { this.raf = requestAnimationFrame(loop); if (this.lost || document.hidden || now - this.last < 32) return; const changed = this.fit(); if (!changed && (still.matches || !document.hasFocus())) return; this.last = now; this.draw((now - this.t0) / 1000 + 40); };
    this.raf = requestAnimationFrame(loop);
  }
  stop() { if (!this.canvas) return; cancelAnimationFrame(this.raf); this.g.lose(); this.canvas.remove(); this.canvas = null; this.g = null; this.tex = null; this.w = 0; }
  /** Match the window and re-bake the nebula after a resize or a style change; true when something changed. */
  fit() {
    const w = Math.max(2, window.innerWidth), h = Math.max(2, window.innerHeight), key = this.s.style + this.s.backdropLight;
    if (this.w === w && this.h === h && this.key === key) return false;
    this.w = w; this.h = h; this.key = key; this.canvas.width = w; this.canvas.height = h;
    const g = this.g, gl = g.gl; g.drop(this.tex); this.tex = g.target(Math.max(2, w >> 1), Math.max(2, h >> 1)); gl.viewport(0, 0, this.tex.w, this.tex.h);
    const a = (w / h) * 0.62, b = 0.62; g.use('bake').set({ uMode: MODE[this.s.style], uFace: new Float32Array([a, 0, 0.25, 0, b, 0, -0.3, 0.1, 1]) }).screen();
    return true;
  }
  draw(t) { const g = this.g, gl = g.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, this.w, this.h); g.use('back').set({ uTex: { tex: this.tex.tex, unit: 0 }, uRes: [this.w, this.h], uTime: t, uLight: this.s.backdropLight / 100, uMode: MODE[this.s.style] }).screen(); }
}

// ---------------------------------------------------------------- plugin
class CosmosPlugin extends Plugin {
  async onload() {
    this.settings = Object.assign({}, DEFAULTS, await this.loadData()); this.settings.opens = Object.assign({}, this.settings.opens);
    if (!STYLES[this.settings.style]) this.settings.style = DEFAULTS.style;
    this.registerView(VIEW, (leaf) => new CosmosView(leaf, this));
    this.backdrop = new Backdrop(this.settings);
    this.addRibbonIcon('orbit', 'Open Hikari Cosmos', () => this.openView());
    const st = this.addStatusBarItem(); st.addClass('cosmos-status', 'mod-clickable'); st.setText('✦ Cosmos'); st.setAttr('aria-label', 'Open the galaxy'); st.addEventListener('click', () => this.openView());
    this.addCommand({ id: 'open', name: 'Open the galaxy', callback: () => this.openView() });
    this.addCommand({ id: 'next-style', name: 'Next style (Galaxy, HUD, Real)', callback: () => { const k = Object.keys(STYLES); this.setStyle(k[(k.indexOf(this.settings.style) + 1) % k.length]); } });
    for (const k in STYLES) this.addCommand({ id: 'style-' + k, name: 'Style: ' + STYLES[k], callback: () => this.setStyle(k) });
    this.addCommand({ id: 'fly-current', name: 'Fly to the open note', callback: async () => { const f = this.app.workspace.getActiveFile(); const v = await this.openView(); if (f && v && v.engine) v.flyPath(f.path); } });
    this.addCommand({ id: 'toggle-skin', name: 'Turn the space look for Obsidian on or off', callback: () => { this.settings.skin = !this.settings.skin; this.save(); } });
    this.addSettingTab(new CosmosSettings(this.app, this));
    this.app.workspace.onLayoutReady(() => {
      this.apply();
      let timer = 0; const soon = () => { window.clearTimeout(timer); timer = window.setTimeout(() => this.views((v) => v.reload()), 1500); }; this.register(() => window.clearTimeout(timer));
      const isNote = (f) => f && f.extension === 'md', flash = (f) => { if (isNote(f)) this.views((v) => v.engine && v.engine.flash.set(f.path, Date.now())); };
      this.registerEvent(this.app.metadataCache.on('resolved', soon));
      this.registerEvent(this.app.vault.on('create', (f) => { if (isNote(f)) { soon(); window.setTimeout(() => flash(f), 1800); } }));
      this.registerEvent(this.app.vault.on('delete', soon)); this.registerEvent(this.app.vault.on('rename', soon));
      this.registerEvent(this.app.vault.on('modify', flash));
      this.registerEvent(this.app.workspace.on('file-open', (f) => { if (isNote(f)) { this.settings.opens[f.path] = (this.settings.opens[f.path] || 0) + 1; this.saveSoon(); } this.views((v) => v.setActive()); }));
      if (this.settings.startup) this.openView();
    });
  }
  onunload() { window.clearTimeout(this.saver); this.backdrop.stop(); this.clear(); }
  views(fn) { this.app.workspace.getLeavesOfType(VIEW).forEach((l) => { if (l.view instanceof CosmosView) fn(l.view); }); }
  async openView() {
    const ws = this.app.workspace; let leaf = ws.getLeavesOfType(VIEW)[0];
    if (!leaf) { leaf = ws.getLeaf('tab'); await leaf.setViewState({ type: VIEW, active: true }); }
    ws.revealLeaf(leaf); return leaf.view;
  }
  /** What the galaxy is made of. Edit dates come from the note's `updated` property, since git resets file times. */
  notes() {
    const mc = this.app.metadataCache;
    return this.app.vault.getMarkdownFiles().map((f) => {
      const fm = (mc.getFileCache(f) || {}).frontmatter, d = fm && fm.updated ? Date.parse(String(fm.updated) + (String(fm.updated).length === 10 ? 'T00:00:00' : '')) : NaN;
      return { path: f.path, name: f.basename, links: Object.keys(mc.resolvedLinks[f.path] || {}), updated: Number.isNaN(d) ? f.stat.mtime : d, opens: this.settings.opens[f.path] || 0 };
    });
  }
  summary(path) { const f = this.app.vault.getAbstractFileByPath(path), c = f && this.app.metadataCache.getFileCache(f); return (c && c.frontmatter && c.frontmatter.summary && String(c.frontmatter.summary)) || ''; }
  setStyle(k) { this.settings.style = k; this.save(); this.views((v) => { if (v.engine && !v.lost) { v.engine.restyle(); v.syncBar(); } }); }
  saveSoon() { window.clearTimeout(this.saver); this.saver = window.setTimeout(() => this.saveData(this.settings), 4000); }
  async save() { this.apply(); await this.saveData(this.settings); }
  clear() { document.body.classList.remove('cosmos', ...Object.keys(STYLES).map((k) => 'cosmos-' + k)); document.body.style.removeProperty('--cosmos-glass'); }
  apply() {
    this.clear(); const s = this.settings;
    if (s.skin) { document.body.classList.add('cosmos', 'cosmos-' + s.style); document.body.style.setProperty('--cosmos-glass', s.glass + '%'); }
    if (s.skin && s.backdrop) this.backdrop.start(); else this.backdrop.stop();
  }
}

class CosmosSettings extends PluginSettingTab {
  constructor(app, plugin) { super(app, plugin); this.plugin = plugin; }
  display() {
    const { containerEl: el, plugin: P } = this, s = P.settings; el.empty();
    const row = (name, desc) => new Setting(el).setName(name).setDesc(desc);
    const toggle = (k, name, desc) => row(name, desc).addToggle((c) => c.setValue(s[k]).onChange((v) => { s[k] = v; P.save(); }));
    const slider = (k, name, desc, a, b) => row(name, desc).addSlider((c) => c.setLimits(a, b, 1).setValue(s[k]).setDynamicTooltip().onChange((v) => { s[k] = v; P.save(); }));
    row('Style', 'Changes the galaxy and the rest of Obsidian.').addDropdown((c) => c.addOptions(STYLES).setValue(s.style).onChange((v) => P.setStyle(v)));
    new Setting(el).setName('All of Obsidian').setHeading();
    toggle('skin', 'Space look', 'Glass panels and colours for the whole app (dark mode).');
    toggle('backdrop', 'Moving backdrop', 'Stars and nebulas behind your notes. Pauses when Obsidian is in the background.');
    slider('backdropLight', 'Backdrop brightness', '', 10, 100);
    slider('glass', 'Panel darkness', 'Higher is easier to read, lower shows more space.', 30, 100);
    new Setting(el).setName('Galaxy').setHeading();
    row('Quality', 'Auto lowers the resolution when frames are slow.').addDropdown((c) => c.addOptions({ low: 'Low', auto: 'Auto', high: 'High' }).setValue(s.quality).onChange((v) => { s.quality = v; P.save(); P.views((w) => { if (w.engine && !w.lost) { w.engine.W = 0; w.engine.scale = 1; w.engine.restyle(); } }); }));
    slider('glow', 'Glow', '', 0, 200); slider('spin', 'Motion speed', '', 0, 300);
    row('Link lines', 'Lines between linked notes. When off, linked planets glow when you point at one.').addDropdown((c) => c.addOptions({ off: 'Off', near: 'Only for the planet I point at', all: 'All' }).setValue(s.trails).onChange((v) => { s.trails = v; P.save(); })); toggle('labels', 'Names', 'Folder and note names.'); toggle('intro', 'Fly-in', 'Fly in from deep space when the galaxy opens.');
    row('Open notes', 'Where a clicked planet opens. Ctrl+click always uses a new tab.').addDropdown((c) => c.addOptions({ split: 'Beside the galaxy', tab: 'In a new tab' }).setValue(s.openIn).onChange((v) => { s.openIn = v; P.save(); }));
    toggle('startup', 'Open at startup', 'Show the galaxy when Obsidian starts.');
  }
}

module.exports = CosmosPlugin;
module.exports.testing = { buildCosmos, planetPos, systemOf, CosmosView, Backdrop, SH };
