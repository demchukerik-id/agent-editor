/* blackhole-bg.js - live WebGL2 port of blackhole.py (--plain) as a page background.
 *
 * All particle motion is closed-form in vertex shaders: the CPU sets ~30 uniforms and issues ~12 draws
 * per frame. Particles are 1-px points rendered into a character-grid framebuffer; the depth test on
 * -brightness reproduces the original "brightest particle wins the cell" splat. A cell pass adds the
 * horizon ring, hole, flash and shockwave; a pixel pass draws glyphs from a runtime font atlas; a
 * half-resolution blur adds the glow.
 *
 * API: BlackholeBg.mount(container, opts) -> handle | null (null: no WebGL2, nothing is added)
 *   opts: dim (1), fps (30; 48 is even at 240 Hz but costs ~2x CPU), speed (0.7 = the 30 s loop takes 43 s), scale (backing px per CSS px, 1), fontScale (1), start (loop second to open at, 3),
 *         time (fixed t, tests)
 *   handle: ready (Promise<boolean>), dispose(), pause(), resume(), setDim(x), zoomAt(factor, x, y), onWheel(e),
 *           zoom(), renderAt(t), stats()
 *   mount() itself is cheap: compiling and the particle set-up run afterwards in slices of at most ~6 ms.
 * Built by tools/build.py, which injects STREAM (the glyph text) below.
 */
(function () {
  "use strict";
  /*@@STREAM@@*/

  // ---- timeline (seconds), same as blackhole.py ----
  const DURATION = 30, T_HOLE = 2.1, T_TENSE = 12.6, T_COLLAPSE = 16.6, T_FLASH = 16.9, T_BACK = 29.4;
  const BEATP = 0.672, BEATO = 0.084, T_RE = BEATO + 30 * BEATP, T_EAT = 27.9, T_GONE0 = 28.3, T_GONE1 = 28.9;
  const D0 = 4.0, F = D0, NSTAR = 900, RAYS = 28, ARMS = 5, MAX_ZOOM = 8, MAX_GLYPH = 128;
  const PAL = [[169, 183, 198], [204, 120, 50], [106, 135, 89], [104, 151, 187], [255, 198, 109]];

  const sstep = (a, b, x) => { const u = Math.min(1, Math.max(0, (x - a) / (b - a))); return u * u * (3 - 2 * u); };
  const lerp = (a, b, k) => a + (b - a) * k;
  const pmod = (a, n) => ((a % n) + n) % n;
  const pulse = (t) => Math.exp(-pmod(t - BEATO, BEATP) / 0.09);

  function rng(seed) { // mulberry32 + Box-Muller
    let a = seed >>> 0;
    const r = () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    r.normal = (s) => s * Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(6.283185307 * r());
    return r;
  }

  // ---- camera (CPU, a few dozen flops per frame) ----
  function zoom(t) {
    if (t < 1) return 3;
    if (t < 2.6) return lerp(3, 1, sstep(1, 2.6, t));
    if (t < T_TENSE) return lerp(1, 1.25, sstep(2.6, T_TENSE, t));
    if (t < T_FLASH) return lerp(1.25, 1.6, sstep(T_TENSE, T_COLLAPSE, t));
    if (t < T_BACK) {
      let z = lerp(1.6, 0.85, 1 - Math.pow(1 - Math.min(1, (t - T_FLASH) / 0.6), 3));
      z -= 0.05 * sstep(T_FLASH + 0.6, T_RE, t);
      return z + 0.55 * sstep(T_RE, T_GONE1, t);
    }
    return lerp(0.8, 3, sstep(T_BACK, DURATION, t));
  }
  const DEG = Math.PI / 180;
  function elev(t) {
    let e = 22 * sstep(2.4, 6.5, t) + 3 * Math.sin(t * 0.7) * sstep(4, 7, t);
    e += 8 * sstep(T_FLASH, T_BACK, t);
    return e * (1 - sstep(T_BACK, DURATION, t)) * DEG;
  }
  function azim(t) {
    const a = 24 * sstep(2.4, T_COLLAPSE, t) + 16 * sstep(T_COLLAPSE, T_RE, t) + 14 * sstep(T_RE, T_BACK, t);
    return a * (1 - sstep(T_BACK, DURATION, t)) * DEG;
  }
  function camera(t) {
    const D = D0 / zoom(t), el = elev(t), az = azim(t);
    let amp = 0.006 * sstep(T_TENSE, T_COLLAPSE, t);
    if (t >= T_FLASH) amp += 0.05 * Math.exp(-(t - T_FLASH) * 4);
    const T = [amp * (Math.sin(t * 71) + 0.5 * Math.sin(t * 113)), amp * (Math.sin(t * 83 + 1) + 0.5 * Math.sin(t * 131)), 0];
    const C = [T[0] + D * Math.sin(az) * Math.cos(el), T[1] + D * Math.sin(el), T[2] + D * Math.cos(az) * Math.cos(el)];
    const norm = (v) => { const l = Math.hypot(v[0], v[1], v[2]); return [v[0] / l, v[1] / l, v[2] / l]; };
    const f = norm([T[0] - C[0], T[1] - C[1], T[2] - C[2]]);
    const r = norm([-f[2], 0, f[0]]); // f x (0,1,0)
    const u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]];
    return { C, r, u, f };
  }
  function project(P, cam) {
    const d = [P[0] - cam.C[0], P[1] - cam.C[1], P[2] - cam.C[2]];
    const z = d[0] * cam.f[0] + d[1] * cam.f[1] + d[2] * cam.f[2], zz = Math.max(z, 1e-3);
    return [F * (d[0] * cam.r[0] + d[1] * cam.r[1] + d[2] * cam.r[2]) / zz, F * (d[0] * cam.u[0] + d[1] * cam.u[1] + d[2] * cam.u[2]) / zz, z];
  }

  // ---- shaders ----
  const HEAD = `#version 300 es
precision highp float;
precision highp int;
uniform float uT; uniform vec3 uC, uR, uU, uF; uniform vec2 uGridN; uniform vec4 uCell; uniform vec2 uView;
uniform float uU0; uniform vec2 uOff; uniform vec3 uHole; uniform float uRh, uRhs, uTens, uPl; uniform int uMode;
out vec4 vCol;
float sstep(float a, float b, float x){ float u=clamp((x-a)/(b-a),0.,1.); return u*u*(3.-2.*u); }
vec3 proj(vec3 P){ vec3 d=P-uC; float z=dot(d,uF); float zz=max(z,1e-3); return vec3(4.*dot(d,uR)/zz, 4.*dot(d,uU)/zz, z); }
float charFor(float dx, float dy){ if(dx==0. && dy==0.) return 13.; float a=mod(degrees(atan(dy,dx)),180.);
  return a<22.?13.: a<68.?15.: a<112.?92.: a<158.?60.:13.; }
void emit(float sx, float sy, float b, vec3 rgb, float g, vec2 off){
  vec2 p=uView*0.5+(vec2(sx,sy)-uOff)*uU0; vec2 c=floor((p-uCell.zw)/uCell.xy)+off;
  if(!(b>0.02) || c.x<0. || c.y<0. || c.x>=uGridN.x || c.y>=uGridN.y){ gl_Position=vec4(2.,2.,2.,1.); return; }
  gl_Position=vec4((c+0.5)/uGridN*2.-1., 1.-2.*clamp(b/16.,0.,1.), 1.); gl_PointSize=1.;
  vCol=vec4(rgb*min(b,1.4)/512., g/255.);
}
`;
  const VS_STAR = HEAD + `
in vec4 aS;
void main(){
  gl_Position=vec4(2.,2.,2.,1.); gl_PointSize=1.; vCol=vec4(0.);
  vec3 q=proj(vec3(aS.xy,-5.)); vec2 d=q.xy-uHole.xy; float rs=length(d)+1e-6; float rE=1.7*uRhs;
  vec2 s=uHole.xy+d*((rs+sqrt(rs*rs+4.*rE*rE))/2./rs);
  float sb=aS.z*(0.75+0.25*sin(uT*2.5+aS.w))*0.8*(1.-0.45*uTens)*(q.z>0.1?1.:0.);
  int j=gl_InstanceID;
  if(j==0){ emit(s.x,s.y,sb,vec3(230.),aS.z>0.6?10.:14.,vec2(0.)); return; }
  float qq=0.05*float(j)*uTens;
  emit(s.x+(uHole.x-s.x)*qq, s.y+(uHole.y-s.y)*qq, sb*pow(0.75,float(j))*2., vec3(230.), charFor((uHole.x-s.x)*uCell.y,(uHole.y-s.y)*uCell.x), vec2(0.));
}`;
  const VS_WALL = HEAD + `
in vec4 aA; in vec4 aB; in vec2 aC;
uniform float uWave[3];
const vec3 PAL[5]=vec3[5](vec3(169,183,198),vec3(204,120,50),vec3(106,135,89),vec3(104,151,187),vec3(255,198,109));
vec3 tempColor(float r){ float k=clamp((0.75-r)/0.65,0.,1.); vec3 far=vec3(170,40,150), mid=vec3(255,110,30), near=vec3(255,235,180);
  return k<0.5? far+(mid-far)*(k*2.) : mid+(near-mid)*(k*2.-1.); }
vec3 flyPos(float e){ float off=(1.-e)*0.5; float a=aB.y+(1.-e)*1.6; return vec3(aA.x+off*cos(a), aA.y+off*sin(a), (1.-e)*aB.z); }
void main(){
  gl_Position=vec4(2.,2.,2.,1.); gl_PointSize=1.; vCol=vec4(0.);
  float t=uT, TAU=aA.z, A=dot(aA.xy,aA.xy), R0=sqrt(A), k=(A-0.0036)/aA.w;
  bool rel=t>=TAU;
  float s=max(min(t,${T_COLLAPSE.toFixed(2)})-TAU,0.);
  float r=sqrt(max(A-k*s,0.));
  // theta = TH0 + 0.6 * integral of ramp * max(r,0.15)^-1.5, with r^2 linear in time (closed form)
  float H;
  if(A<=0.0225) H=17.2133*s;
  else { float sc=(A-0.0225)/k; H=(4./k)*(pow(A,0.25)-pow(max(A-k*min(s,sc),0.),0.25))+17.2133*max(s-sc,0.); }
  float sr=min(s,1.); H-=(sr-(sr*sr*sr-0.5*sr*sr*sr*sr))*pow(max(R0,0.15),-1.5);
  float th=atan(aA.y,aA.x)+0.6*H;
  float heat=sstep(TAU,TAU+1.5,t), flt=sstep(TAU,TAU+2.5,t), phi=flt*1.5707963;
  float rE=1.5*uRh;
  float rl=rel? r : (r+sqrt(r*r+4.*rE*rE))*0.5;
  float wave=0.;
  for(int i=0;i<3;i++){ float age=uWave[i]; if(age>=0.){ float z=(R0-(0.04+0.8*age))/0.06; wave+=exp(-age*1.6)*exp(-z*z); } }
  if(rel) wave=0.;
  rl+=0.02*wave;
  vec3 P=vec3(rl*cos(th), rl*sin(th)*cos(phi), -rl*sin(th)*sin(phi));
  vec3 base=PAL[int(aC.y)];
  vec3 rgb=base*(1.-heat)+tempColor(r)*heat;
  rgb+=(vec3(255,170,90)-rgb)*clamp(wave*0.6,0.,0.7);
  float b=(rel? 0.8+0.5*heat : 0.78)*(1.+0.8*wave);
  float v=clamp(t-aB.x,0.,1.);
  bool fly=v<1.;
  if(fly){ float e=1.-pow(1.-v,3.); P=flyPos(e); rgb=base+(vec3(120,90,230)-base)*(1.-e); b=0.78+0.5*(1.-e); }
  vec3 q=proj(P);
  bool vis=(t<aB.w) && q.z>0.08;
  float towards=-dot(vec3(-sin(th),0.,-cos(th)),uF);
  b*=(1.+0.55*towards*heat*flt)*(1.+0.25*uPl)*(1.-0.4*uTens*(rel?1.:0.));
  if(!vis || (q.z>uHole.z && length(q.xy-uHole.xy)<uRhs*1.05)) b=0.;
  int inst=gl_InstanceID;
  if(uMode==0){
    if(inst==0){ emit(q.x,q.y,b,rgb,aC.x,vec2(0.)); return; }
    if(rel || fly) return;
    vec2 off= inst==1? vec2(1.,0.) : inst==2? vec2(0.,-1.) : vec2(1.,-1.);
    emit(q.x,q.y,b*(inst==3?0.96:0.97),rgb,aC.x,off);
  } else if(uMode==1){
    if(!(vis && rel && flt>0.5 && r<0.7)) return;
    float rho=(uRh*1.3+0.3*(r-uRh))*4./uHole.z, st=sin(th);
    if(inst==0 && st>0.) emit(uHole.x+rho*cos(th), uHole.y+rho*st, b, rgb, aC.x, vec2(0.));
    if(inst==1 && st<=0.) emit(uHole.x+0.8*rho*cos(th), uHole.y-0.8*rho*abs(st), 0.35*b, rgb, aC.x, vec2(0.));
  } else {
    if(!(fly && v>0.)) return;
    float j=float(inst+1), vj=clamp(t-0.04*j-aB.x,0.,1.);
    vec3 qj=proj(flyPos(1.-pow(1.-vj,3.)));
    if(vj>0. && qj.z>0.08) emit(qj.x,qj.y,0.5*pow(0.7,j)*b,rgb,charFor((q.x-qj.x)*uCell.y,(q.y-qj.y)*uCell.x),vec2(0.));
  }
}`;
  const VS_GAL = HEAD + `
in vec4 aG; in vec4 aH; in vec2 aC;
uniform float uBp; uniform vec4 uNeb; // gw, gh, gridW px, gridH px
const float T_RE=${T_RE.toFixed(4)};
const vec3 E1=vec3(1.,0.,0.), E2=vec3(0.,${Math.sin(38 * DEG).toFixed(6)},${(-Math.cos(38 * DEG)).toFixed(6)}), EN=vec3(0.,${Math.cos(38 * DEG).toFixed(6)},${Math.sin(38 * DEG).toFixed(6)});
const vec3 ARM[5]=vec3[5](vec3(60,230,230),vec3(255,60,190),vec3(255,200,60),vec3(165,90,255),vec3(70,160,255));
vec3 gal(float tt, out float u, out bool alive, out float dist){
  float ang;
  if(tt<T_RE){ u=max(tt-aG.x,0.); dist=aG.y/0.35*(1.-exp(-0.35*u)); ang=aG.z+2.6*pow(dist,0.75)+0.5*u; alive=true; }
  else {
    float ur=max(T_RE-aG.x,0.), DR=aG.y/0.35*(1.-exp(-0.35*ur)), AR=aG.z+2.6*pow(DR,0.75)+0.5*ur;
    float v=tt-T_RE, ue=v-0.6*(1.-exp(-v/0.6)), K=aH.y;
    dist=sqrt(max(DR*DR-K*ue,0.)); ang=AR+0.5*v+0.6*(4./K)*(sqrt(DR)-sqrt(dist)); u=ur+v; alive=tt<aH.x;
  }
  return dist*cos(ang)*E1+dist*sin(ang)*E2+aG.w*(1.+dist)*EN;
}
void main(){
  gl_Position=vec4(2.,2.,2.,1.); gl_PointSize=1.; vCol=vec4(0.);
  float t=uT, u, dist; bool al;
  vec3 q=proj(gal(t,u,al,dist));
  bool born=t>=aG.x && q.z>0.08 && al;
  if(t>=T_RE) born=born && !(q.z>uHole.z && length(q.xy-uHole.xy)<uRhs*1.05);
  int arm=int(mod(aH.w,5.)); bool tw=aH.w>=5.;
  vec3 a0=ARM[arm], armc=a0+(ARM[(arm+1)%5]-a0)*(0.25*uBp);
  float hot=clamp(1.-dist/0.45,0.,1.)*clamp(1.-u/1.2,0.,1.);
  if(t>=T_RE) hot=max(hot, clamp(1.-dist/0.35,0.,1.)*sstep(T_RE,T_RE+1.,t));
  vec3 rgb=(armc+(vec3(255,245,235)-armc)*hot)*(1.-0.3*clamp((dist-1.)/1.2,0.,1.));
  float b=(1.25-0.35*clamp(u/2.2,0.,1.))*(born?1.:0.)*(1.+0.35*uBp);
  int inst=gl_InstanceID;
  if(uMode==1){ // nebula: add rgb*b into a coarse grid, out-of-range clamped to the border
    if(!(b>0.05)) return;
    vec2 p=uView*0.5+(q.xy-uOff)*uU0;
    vec2 c=clamp(floor((p-uCell.zw)/uNeb.zw*uNeb.xy),vec2(0.),uNeb.xy-1.);
    gl_Position=vec4((c+0.5)/uNeb.xy*2.-1.,0.,1.); vCol=vec4(rgb/255.*b,1.); return;
  }
  if(inst==0){ emit(q.x,q.y,b,rgb,aC.x,vec2(0.)); return; }
  if(inst==5){ float twv=pow(max(0.,sin(t*9.+aH.z)),16.);
    if(tw && born && twv>0.3 && u>0.25) emit(q.x,q.y,2.*twv,vec3(255.),10.,vec2(0.)); return; }
  float j=float(inst), uj, dj; bool aj;
  vec3 qj=proj(gal(t-0.05*j,uj,aj,dj));
  if(born && uj>0.) emit(qj.x,qj.y,0.55*pow(0.65,j)*b,rgb,charFor((q.x-qj.x)*uCell.y,(q.y-qj.y)*uCell.x),vec2(0.));
}`;
  const VS_RAY = HEAD + `
uniform vec2 uRay[${RAYS}]; uniform float uAge;
void main(){
  gl_Position=vec4(2.,2.,2.,1.); gl_PointSize=1.; vCol=vec4(0.);
  int id=gl_VertexID/40; float i=float(gl_VertexID-id*40);
  float a=uRay[id].x, L=uRay[id].y*(0.3+2.5*uAge), rr=0.04+(L-0.04)*i/39.;
  float rb=exp(-uAge*5.)*1.6*pow(max(1.-rr/L,0.),0.7);
  emit(uHole.x+rr*cos(a), uHole.y+rr*sin(a), rb, vec3(255,235,210), charFor(cos(a)*uCell.y, sin(a)*uCell.x)+128., vec2(0.));
}`;
  const FS_POINT = `#version 300 es
precision highp float; in vec4 vCol; out vec4 o; void main(){ o=vCol; }`;
  const VS_FULL = `#version 300 es
void main(){ vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2); gl_Position=vec4(p*2.-1.,0.,1.); }`;
  const FS_CELL = `#version 300 es
precision highp float;
uniform sampler2D uGrid, uDepth; uniform vec4 uCell; uniform vec2 uView, uOff; uniform float uU0; uniform vec3 uHole;
uniform float uRh, uRR, uRW, uRingAmp, uFl, uAgeF;
out vec4 o;
void main(){
  ivec2 c=ivec2(gl_FragCoord.xy);
  vec4 g=texelFetch(uGrid,c,0); float dep=texelFetch(uDepth,c,0).r;
  float bri=dep>=1.? -1. : (1.-dep)*16.;
  vec3 col=g.rgb*512.; float gi=floor(g.a*255.+0.5); bool ray=gi>=128.; if(ray) gi-=128.;
  if(bri<0.){ col=vec3(0.); gi=0.; }
  vec2 w=(vec2(c)*uCell.xy+uCell.zw+uCell.xy*0.5-uView*0.5)/uU0+uOff-uHole.xy;
  float d=length(w);
  if(uRh>0.003){
    float z=(d-uRR*1.06)/uRW, ring=exp(-z*z)*uRingAmp;
    if(ring>0.25){ col=max(col,vec3(255,200,120)*min(ring,1.3)); if(bri<0.) gi=10.; bri=max(bri,ring); }
    if(d<uRR){ col=vec3(0.); bri=-1.; }
  }
  if(uFl>0.){ if(!ray) col+=vec3(255,240,220)*min(2.5*uFl*exp(-d/(0.03+0.22*uFl)),1.6); if(bri<0.) gi=10.; }
  if(uAgeF>=0.){
    float a=uAgeF, rsw=1.7*a, k=exp(-a*1.2)*0.95;
    vec3 cs[3]=vec3[3](vec3(255,70,90),vec3(70,150,255),vec3(255,240,230)); float off[3]=float[3](0.,-0.05-0.03*a,-0.025);
    for(int i=0;i<3;i++){ float z=(d-(rsw+off[i]))/0.022, sw=exp(-z*z)*k; if(sw>0.15 && bri<sw){ col=cs[i]*sw; gi=14.; bri=sw; } }
  }
  bool has=bri>=0. || max(col.r,max(col.g,col.b))>20.;
  o=vec4(col, has? gi : -1.);
}`;
  const FS_PIX = `#version 300 es
precision highp float;
uniform sampler2D uCellT, uAtlas, uNebT; uniform vec4 uCell; uniform vec2 uGridN, uNebScale; uniform float uNebK;
out vec4 o;
void main(){
  vec2 rel=(gl_FragCoord.xy-uCell.zw)/uCell.xy; vec3 BG=vec3(14.,14.,18.);
  if(rel.x<0. || rel.y<0. || rel.x>=uGridN.x || rel.y>=uGridN.y){ o=vec4(BG/255.,1.); return; }
  ivec2 c=ivec2(rel);
  vec4 cc=texelFetch(uCellT,c,0);
  vec3 neb=uNebK>0.? texture(uNebT,(vec2(c)+0.5)/uGridN*uNebScale).rgb*uNebK : vec3(0.);
  float gc=0.;
  if(cc.a>=0.){ ivec2 lp=ivec2(gl_FragCoord.xy-uCell.zw)-c*ivec2(uCell.xy);
    gc=texelFetch(uAtlas, ivec2(int(cc.a)*int(uCell.x)+lp.x, int(uCell.y)-1-lp.y),0).r; }
  vec3 base=BG+0.1*cc.rgb+neb;
  o=vec4((base+gc*(cc.rgb-base))/255.,1.);
}`;
  const FS_DOWN = `#version 300 es
precision highp float; uniform sampler2D uImg; out vec4 o;
void main(){ ivec2 p=ivec2(gl_FragCoord.xy)*4, m=textureSize(uImg,0)-1; vec3 s=vec3(0.); // 4x4 box, clipped like img8
  for(int y=0;y<4;y++) for(int x=0;x<4;x++) s+=clamp(texelFetch(uImg,min(p+ivec2(x,y),m),0).rgb,0.,1.);
  o=vec4(s/16.,1.); }`;
  const FS_BLUR = `#version 300 es
precision highp float; uniform sampler2D uImg; uniform ivec2 uDir; uniform float uSig; uniform int uRad; out vec4 o;
void main(){ ivec2 p=ivec2(gl_FragCoord.xy), m=textureSize(uImg,0)-1; vec3 s=vec3(0.); float ws=0.;
  for(int i=-uRad;i<=uRad;i++){ float w=exp(-float(i*i)/(2.*uSig*uSig)); s+=w*texelFetch(uImg,clamp(p+uDir*i,ivec2(0),m),0).rgb; ws+=w; }
  o=vec4(s/ws,1.); }`;
  const FS_FINAL = `#version 300 es
precision highp float; uniform sampler2D uImg, uGlow; uniform float uDim, uMag; out vec4 o;
void main(){ vec2 n=vec2(textureSize(uImg,0)), uv=((gl_FragCoord.xy-n*0.5)/uMag+n*0.5)/n; // uMag in [1, 1.13): the fraction between glyph sizes
  o=vec4(clamp(texture(uImg,uv).rgb+texture(uGlow,uv).rgb,0.,1.)*uDim,1.); }`;
  const FS_NMAX = `#version 300 es
precision highp float; uniform sampler2D uAcc; out vec4 o;
void main(){ int y=int(gl_FragCoord.x), n=textureSize(uAcc,0).x; float m=0.; // one row per fragment
  for(int x=0;x<n;x++){ vec3 v=texelFetch(uAcc,ivec2(x,y),0).rgb; m=max(m,max(v.r,max(v.g,v.b))); }
  o=vec4(m); }`;
  const FS_NBLUR = `#version 300 es
precision highp float; uniform sampler2D uAcc, uMax; out vec4 o;
void main(){ ivec2 p=ivec2(gl_FragCoord.xy), m=textureSize(uAcc,0)-1; float mx=1e-6;
  for(int y=0;y<=m.y;y++) mx=max(mx,texelFetch(uMax,ivec2(y,0),0).r);
  vec3 s=vec3(0.); float ws=0.;
  for(int y=-7;y<=7;y++) for(int x=-7;x<=7;x++){ float w=exp(-float(x*x+y*y)/12.5); s+=w*texelFetch(uAcc,clamp(p+ivec2(x,y),ivec2(0),m),0).rgb; ws+=w; }
  o=vec4(s/ws/mx,1.); }`;

  // ---- glyph atlas from the system monospace font ----
  const FONT = (s) => `bold ${s}px Consolas, "Cascadia Mono", "DejaVu Sans Mono", monospace`;
  function glyphMetrics(s) {
    const cv = document.createElement("canvas"), x = cv.getContext("2d");
    x.font = FONT(s);
    const m = x.measureText("Mg");
    const asc = Math.ceil(m.fontBoundingBoxAscent || s * 0.8), desc = Math.ceil(m.fontBoundingBoxDescent || s * 0.25);
    return { cw: Math.max(1, Math.round(x.measureText("M").width)), ch: asc + desc + 1, asc };
  }
  function atlasPixels(s) {
    const { cw, ch, asc } = glyphMetrics(s), n = 95;
    const cv = document.createElement("canvas"); cv.width = cw * n; cv.height = ch;
    const x = cv.getContext("2d", { willReadFrequently: true });
    x.font = FONT(s); x.fillStyle = "#fff"; x.textBaseline = "alphabetic";
    for (let i = 0; i < n; i++) x.fillText(String.fromCharCode(32 + i), i * cw, asc);
    const src = x.getImageData(0, 0, cv.width, ch).data, out = new Uint8Array(cv.width * ch);
    for (let i = 0; i < out.length; i++) out[i] = Math.round(255 * Math.pow(Math.min(1, src[i * 4 + 3] / 255 * 1.25), 0.75));
    return { cw, ch, w: cv.width, data: out };
  }

  // ---- particles (one-time CPU init, deterministic) ----
  // A generator: it yields every few thousand items so mount() can spread the work over idle slices.
  function* buildScene(W, H, s0) {
    const { cw, ch } = glyphMetrics(s0), U0 = H / 2;
    const COLS = Math.floor(W / cw), ROWS = Math.floor(H / ch);
    const cells = [];
    const L = STREAM.length;
    for (let row = 0, i = 0; row < ROWS; row++) for (let x = 0; x < COLS; x++, i++) {
      if ((i & 8191) === 0) yield;
      const c = STREAM.charCodeAt(i % L);
      if (c !== 32) cells.push(row, x, c - 32, STREAM_C.charCodeAt(i % L) - 48);
    }
    const NP = cells.length / 4, R = rng(5);
    const A = new Float32Array(NP * 4), B = new Float32Array(NP * 4), Cc = new Float32Array(NP * 2);
    const G = new Float32Array(NP * 4), Hh = new Float32Array(NP * 4);
    const r2 = new Float64Array(NP), kk = new Float64Array(NP), tau = new Float64Array(NP), tE = new Float32Array(NP);
    let RMAX = 0;
    for (let p = 0; p < NP; p++) {
      if ((p & 4095) === 0) yield;
      const wx = (cells[p * 4 + 1] + 0.5 - COLS / 2) * cw / U0, wy = -(cells[p * 4] + 0.5 - ROWS / 2) * ch / U0 - 0.06;
      A[p * 4] = wx; A[p * 4 + 1] = wy; RMAX = Math.max(RMAX, Math.hypot(wx, wy));
      Cc[p * 2] = cells[p * 4 + 2]; Cc[p * 2 + 1] = cells[p * 4 + 3];
    }
    const DR = new Float64Array(NP);
    for (let p = 0; p < NP; p++) {
      if ((p & 4095) === 0) yield;
      const R0 = Math.hypot(A[p * 4], A[p * 4 + 1]);
      let TAU = 2.4 + 5.4 * Math.pow(R0 / RMAX, 1.3) + 0.5 * R(), DUR = 2.5 + 5 * (R0 / RMAX) + (R() * 0.6 - 0.3);
      if (R() < 0.09) { TAU = 7.5 + 2.5 * R(); DUR = (16.3 - TAU) * (0.75 + 0.25 * R()); } // late fallers
      A[p * 4 + 2] = TAU; A[p * 4 + 3] = DUR;
      tau[p] = TAU; r2[p] = R0 * R0; kk[p] = (R0 * R0 - 0.0036) / DUR; tE[p] = 1e9;
      B[p * 4] = 0.6 * R(); B[p * 4 + 1] = 6.283185 * R(); B[p * 4 + 2] = 1.6 + 1.4 * R();
      const exS = T_FLASH + 0.3 * R(), exV = 0.3 + 1.5 * Math.pow(R(), 1.3);
      let exA = Math.floor(R() * ARMS) * (2 * Math.PI / ARMS) + R.normal(0.1);
      if (R() < 0.1) exA = 2 * Math.PI * R();
      const arm = pmod(Math.round(exA / (2 * Math.PI / ARMS)), ARMS);
      G[p * 4] = exS; G[p * 4 + 1] = exV; G[p * 4 + 2] = exA; G[p * 4 + 3] = R.normal(0.03);
      Hh[p * 4 + 2] = R() * 6.28; Hh[p * 4 + 3] = arm + (R() < 0.08 ? 5 : 0);
      const u = Math.max(T_RE - exS, 0); DR[p] = exV / 0.35 * (1 - Math.exp(-0.35 * u));
    }
    // the hole: step the fall like Sim.step (dt 1/60) only to find when each letter is eaten
    const dt = 1 / 60, nSteps = Math.ceil(T_COLLAPSE / dt) + 1, frac = new Float32Array(nSteps + 1);
    const order = Array.from({ length: NP }, (_, i) => i).sort((a, b) => tau[a] - tau[b]);
    let eaten = 0, nRel = 0, active = [];
    for (let n = 0; n < nSteps; n++) {
      if ((n & 3) === 0) yield;
      const t = n * dt; frac[n] = eaten / NP;
      if (t >= T_COLLAPSE) break;
      while (nRel < NP && tau[order[nRel]] <= t) active.push(order[nRel++]);
      const thr = (0.055 * sstep(T_HOLE, T_HOLE + 1, t) + 0.075 * frac[n]) * (1 - sstep(T_COLLAPSE, T_COLLAPSE + 0.3, t)) * 1.02 + 0.004;
      const thr2 = thr * thr, keep = [];
      for (const p of active) {
        r2[p] = Math.max(r2[p] - kk[p] * dt, 0);
        if (r2[p] < thr2) { tE[p] = t + dt; eaten++; } else keep.push(p);
      }
      active = keep;
      frac[n + 1] = eaten / NP;
    }
    B.forEach((_, i) => { if (i % 4 === 3) B[i] = tE[(i - 3) / 4]; });
    // second hole: when each galaxy letter is eaten
    const sorted = Float64Array.from(DR).sort(), p98 = sorted[Math.floor(0.98 * (NP - 1))] || 1;
    const tEat2 = new Float32Array(NP);
    for (let p = 0; p < NP; p++) {
      if ((p & 4095) === 0) yield;
      const q = Math.min(1, Math.max(0, DR[p] / p98));
      let te = T_RE + 0.8 + (T_EAT - T_RE - 0.8) * (0.25 + 0.75 * Math.pow(q, 0.8)) + (R() * 0.4 - 0.2);
      te = Math.min(te, T_EAT + 0.2);
      Hh[p * 4] = te; tEat2[p] = te;
      Hh[p * 4 + 1] = (DR[p] * DR[p] - 0.004) / Math.max(te - T_RE - 0.6, 0.3);
    }
    tEat2.sort();
    const stars = new Float32Array(NSTAR * 4);
    for (let i = 0; i < NSTAR; i++) { stars[i * 4] = R() * 14 - 7; stars[i * 4 + 1] = R() * 14 - 7; stars[i * 4 + 2] = 0.25 + 0.6 * R() * R(); stars[i * 4 + 3] = R() * 6.28; }
    const rays = new Float32Array(RAYS * 2);
    for (let i = 0; i < RAYS; i++) { rays[i * 2] = R() * 2 * Math.PI; rays[i * 2 + 1] = 0.6 + 0.9 * R(); }
    return { NP, COLS, ROWS, U0, A, B, Cc, G, Hh, frac, tEat2, stars, rays };
  }

  // ---- GL plumbing ----
  // Starts compiling and linking without asking for the result, so the driver can work in the background
  // (KHR_parallel_shader_compile); checkProgram() asks once it is done.
  function compile(gl, vs, fs) {
    const p = gl.createProgram();
    p.sh = [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]].map(([type, src]) => {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s); return s;
    });
    gl.linkProgram(p);
    const loc = {};
    p.u = (n) => (n in loc ? loc[n] : (loc[n] = gl.getUniformLocation(p, n)));
    return p;
  }
  function checkProgram(gl, p) {
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      const log = p.sh.map((s) => gl.getShaderInfoLog(s)).join(" ") + gl.getProgramInfoLog(p);
      throw new Error("blackhole-bg shader: " + log);
    }
    p.sh.forEach((s) => { gl.detachShader(p, s); gl.deleteShader(s); }); p.sh = null;
  }
  function tex(gl, w, h, ifmt, fmt, type, filter, data) {
    const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, ifmt, w, h, 0, fmt, type, data || null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filter);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    t.w = w; t.h = h; return t;
  }
  function fbo(gl, color, depth) {
    const f = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, color, 0);
    if (depth) gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, depth, 0);
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error("blackhole-bg: framebuffer incomplete");
    f.w = color.w; f.h = color.h; return f;
  }

  function mount(container, opts) {
    opts = Object.assign({ dim: 1, fps: 30, speed: 0.7, scale: 1, fontScale: 1, time: null, start: 3 }, opts || {});
    const canvas = document.createElement("canvas");
    canvas.style.cssText = "position:absolute;inset:0;width:100%;height:100%;display:block;pointer-events:none;";
    const gl = canvas.getContext("webgl2", { alpha: false, antialias: false, depth: false, stencil: false, premultipliedAlpha: false, preserveDrawingBuffer: false, powerPreference: "low-power" });
    if (!gl || !gl.getExtension("EXT_color_buffer_float")) return null;
    const timer = gl.getExtension("EXT_disjoint_timer_query_webgl2");
    const par = gl.getExtension("KHR_parallel_shader_compile");
    const P = {
        star: compile(gl, VS_STAR, FS_POINT), wall: compile(gl, VS_WALL, FS_POINT), gal: compile(gl, VS_GAL, FS_POINT), ray: compile(gl, VS_RAY, FS_POINT),
        cell: compile(gl, VS_FULL, FS_CELL), pix: compile(gl, VS_FULL, FS_PIX), down: compile(gl, VS_FULL, FS_DOWN), blur: compile(gl, VS_FULL, FS_BLUR),
        fin: compile(gl, VS_FULL, FS_FINAL), nmax: compile(gl, VS_FULL, FS_NMAX), nblur: compile(gl, VS_FULL, FS_NBLUR),
    };
    canvas.style.opacity = "0"; canvas.style.transition = "opacity .6s ease"; // fades in with the first frame
    container.appendChild(canvas);

    let S = null, R = null, raf = 0, paused = false, onScreen = true, t0 = performance.now(), last = 0, disposed = false;
    const st = { frames: 0, cpuMs: 0, gpuMs: [], NP: 0, W: 0, H: 0 };
    // view zoom: z (1 = whole picture), ox/oy = view centre in picture units; eased toward the target
    const view = { z: 1, ox: 0, oy: 0, zT: 1, ax: 0, ay: 0, wx: 0, wy: 0, tPrev: 0 };
    function stepView(now) {
      const dt = Math.min(0.1, (now - (view.tPrev || now)) / 1000); view.tPrev = now;
      if (Math.abs(view.z - view.zT) < 1e-4) { view.z = view.zT; return false; }
      view.z += (view.zT - view.z) * (1 - Math.exp(-dt / 0.09));
      setCentre();
      return true;
    }
    function setCentre() { // keep the picture point under the anchor where it was; never show past the picture's edge
      const U = S ? S.U0 : 1, k = 1 - 1 / view.z;
      const mx = (st.W / 2 / U) * k, my = (st.H / 2 / U) * k;
      view.ox = Math.max(-mx, Math.min(mx, view.wx - view.ax / (U * view.z)));
      view.oy = Math.max(-my, Math.min(my, view.wy - view.ay / (U * view.z)));
    }
    let query = null;
    const atlases = new Map();
    const emptyVao = gl.createVertexArray();

    function buffers(scene) {
      const mk = (arr) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, arr, gl.STATIC_DRAW); return b; };
      const vao = (prog, attrs) => {
        const v = gl.createVertexArray(); gl.bindVertexArray(v);
        for (const [name, buf, n] of attrs) { const l = gl.getAttribLocation(prog, name); if (l < 0) continue; gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, n, gl.FLOAT, false, 0, 0); }
        gl.bindVertexArray(null); return v;
      };
      const bA = mk(scene.A), bB = mk(scene.B), bC = mk(scene.Cc), bG = mk(scene.G), bH = mk(scene.Hh), bS = mk(scene.stars);
      return { bufs: [bA, bB, bC, bG, bH, bS], wall: vao(P.wall, [["aA", bA, 4], ["aB", bB, 4], ["aC", bC, 2]]), gal: vao(P.gal, [["aG", bG, 4], ["aH", bH, 4], ["aC", bC, 2]]), gneb: vao(P.gal, [["aG", bG, 4], ["aH", bH, 4], ["aC", bC, 2]]), star: vao(P.star, [["aS", bS, 4]]) };
    }
    function freeResources(res = R) {
      if (!res) return;
      res.bufs.forEach((b) => gl.deleteBuffer(b)); [res.wall, res.gal, res.gneb, res.star].forEach((v) => gl.deleteVertexArray(v));
      res.texs.forEach((t) => gl.deleteTexture(t)); res.fbos.forEach((f) => gl.deleteFramebuffer(f));
      if (res === R) R = null;
    }
    function atlasFor(s) {
      if (!atlases.has(s) && atlases.size >= 24) { const [k, a] = atlases.entries().next().value; if (k !== S?.s0) { gl.deleteTexture(a.tex); atlases.delete(k); } }
      if (!atlases.has(s)) { const a = atlasPixels(s); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); a.tex = tex(gl, a.w, a.ch, gl.R8, gl.RED, gl.UNSIGNED_BYTE, gl.NEAREST, a.data); a.data = null; atlases.set(s, a); }
      return atlases.get(s);
    }

    // Size the scene to the element. The CPU part runs in slices of at most ~6 ms between other work; the
    // old scene keeps drawing until the new one is swapped in.
    let buildToken = 0;
    async function layout() {
      const rect = canvas.getBoundingClientRect();
      const W = Math.max(64, Math.round(rect.width * opts.scale)), H = Math.max(64, Math.round(rect.height * opts.scale));
      if (S && W === st.W && H === st.H) return true;
      const token = ++buildToken, s0 = Math.max(8, Math.round(9 * H / 1920 * opts.fontScale));
      const gen = buildScene(W, H, s0);
      let step;
      for (;;) {
        const a = performance.now();
        do step = gen.next(); while (!step.done && performance.now() - a < 6);
        if (step.done) break;
        await new Promise((res) => setTimeout(res, 0));
        if (disposed || token !== buildToken) return false;
      }
      if (disposed || token !== buildToken) return false;
      // GPU side in three slices (buffers, textures, swap); the old scene keeps drawing until the swap
      const scene = step.value; scene.s0 = s0;
      const tick = () => new Promise((res) => setTimeout(res, 0));
      const r = buffers(scene);
      await tick();
      atlasFor(s0);
      const S_ = scene;
      const gridC = tex(gl, S_.COLS, S_.ROWS, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, gl.NEAREST);
      const gridD = tex(gl, S_.COLS, S_.ROWS, gl.DEPTH_COMPONENT24, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, gl.NEAREST);
      const cellT = tex(gl, S_.COLS, S_.ROWS, gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT, gl.NEAREST);
      const gwM = Math.max(Math.floor(S_.COLS / 6), 4), ghM = Math.max(Math.floor(S_.ROWS / 6), 4);
      const nAcc = tex(gl, gwM, ghM, gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT, gl.NEAREST);
      const nMax = tex(gl, ghM, 1, gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT, gl.NEAREST);
      const nOut = tex(gl, gwM, ghM, gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT, gl.LINEAR);
      const img = tex(gl, W, H, gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT, gl.LINEAR);
      const hw = Math.ceil(W / 4), hh = Math.ceil(H / 4); // glow works at quarter resolution
      const h1 = tex(gl, hw, hh, gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT, gl.LINEAR), h2 = tex(gl, hw, hh, gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT, gl.LINEAR);
      const nr = Object.assign(r, {
        gridC, gridD, cellT, nAcc, nMax, nOut, img, h1, h2,
        fGrid: fbo(gl, gridC, gridD), fCell: fbo(gl, cellT), fAcc: fbo(gl, nAcc), fMax: fbo(gl, nMax), fNeb: fbo(gl, nOut), fImg: fbo(gl, img), fH1: fbo(gl, h1), fH2: fbo(gl, h2),
      });
      nr.texs = [gridC, gridD, cellT, nAcc, nMax, nOut, img, h1, h2];
      nr.fbos = [nr.fGrid, nr.fCell, nr.fAcc, nr.fMax, nr.fNeb, nr.fImg, nr.fH1, nr.fH2];
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      await tick();
      if (disposed || token !== buildToken) { freeResources(nr); return false; }
      freeResources(); R = nr; S = scene; st.NP = S.NP;
      canvas.width = W; canvas.height = H; st.W = W; st.H = H;
      return true;
    }

    const fracAt = (t) => S.frac[Math.min(S.frac.length - 1, Math.max(0, Math.floor(t * 60 + 1e-6)))];
    function eaten2(t) { let lo = 0, hi = S.NP; const a = S.tEat2; while (lo < hi) { const m = (lo + hi) >> 1; if (a[m] <= t) lo = m + 1; else hi = m; } return lo / S.NP; }

    function draw(t) {
      const W = st.W, H = st.H;
      const rh = t < T_FLASH
        ? (0.055 * sstep(T_HOLE, T_HOLE + 1, t) + 0.075 * fracAt(t)) * (1 - sstep(T_COLLAPSE, T_COLLAPSE + 0.3, t))
        : t < T_RE ? 0 : (0.05 * sstep(T_RE, T_RE + 0.6, t) + 0.07 * eaten2(t)) * (1 - sstep(T_GONE0, T_GONE1, t));
      const cam = camera(t), hole = project([0, 0, 0], cam), rhs = F * rh / hole[2];
      const zf = (t < 3 || t > T_BACK) ? zoom(t) : 1;
      // View zoom (zoomAt): glyphs are redrawn at the whole pixel size below the exact zoom, and the final pass
      // magnifies the small rest, so zooming is continuous and letters stay sharp at every size.
      const zx = S.s0 * zf * view.z, size = Math.min(MAX_GLYPH, Math.max(S.s0, Math.floor(zx))), mag = Math.max(1, zx / size);
      const U0r = S.U0 * view.z / mag;
      const at = atlasFor(size), cw = at.cw, ch = at.ch;
      const cols = Math.min(S.COLS, Math.floor(W / cw)), rows = Math.min(S.ROWS, Math.floor(H / ch));
      const x0 = Math.floor((W - cols * cw) / 2), y0 = Math.floor((H - rows * ch) / 2);
      const tens = sstep(T_TENSE, T_COLLAPSE - 0.1, t) * (t < T_FLASH ? 1 : 0);
      const pl = pulse(t) * (sstep(T_HOLE, T_HOLE + 0.4, t) * (t < T_COLLAPSE ? 1 : 0) + sstep(T_RE, T_RE + 0.4, t));
      const galaxy = t >= T_FLASH;
      const common = (p) => {
        gl.useProgram(p);
        gl.uniform1f(p.u("uT"), t); gl.uniform3fv(p.u("uC"), cam.C); gl.uniform3fv(p.u("uR"), cam.r); gl.uniform3fv(p.u("uU"), cam.u); gl.uniform3fv(p.u("uF"), cam.f);
        gl.uniform2f(p.u("uGridN"), cols, rows); gl.uniform4f(p.u("uCell"), cw, ch, x0, y0); gl.uniform2f(p.u("uView"), W, H);
        gl.uniform1f(p.u("uU0"), U0r); gl.uniform2f(p.u("uOff"), view.ox, view.oy); gl.uniform3fv(p.u("uHole"), hole); gl.uniform1f(p.u("uRh"), rh); gl.uniform1f(p.u("uRhs"), rhs);
        gl.uniform1f(p.u("uTens"), tens); gl.uniform1f(p.u("uPl"), pl);
      };
      // 1. particles -> character grid (depth = -brightness)
      gl.bindFramebuffer(gl.FRAMEBUFFER, R.fGrid); gl.viewport(0, 0, cols, rows);
      gl.clearColor(0, 0, 0, 0); gl.clearDepth(1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LESS); gl.disable(gl.BLEND);
      common(P.star); gl.bindVertexArray(R.star); gl.drawArraysInstanced(gl.POINTS, 0, NSTAR, tens > 0.05 ? 8 : 1);
      if (!galaxy) {
        common(P.wall); gl.bindVertexArray(R.wall);
        const ages = [-1, -1, -1];
        if (t > T_HOLE) { const k0 = Math.floor((t - BEATO) / BEATP); for (let i = 0; i < 3; i++) { const tb = BEATO + (k0 - 2 + i) * BEATP; if (tb >= T_HOLE && t - tb >= 0) ages[i] = t - tb; } }
        gl.uniform1fv(P.wall.u("uWave"), ages);
        gl.uniform1i(P.wall.u("uMode"), 0); gl.drawArraysInstanced(gl.POINTS, 0, S.NP, 4);
        if (t > T_HOLE) { gl.uniform1i(P.wall.u("uMode"), 1); gl.drawArraysInstanced(gl.POINTS, 0, S.NP, 2); }
        if (t < 1.7) { gl.uniform1i(P.wall.u("uMode"), 2); gl.drawArraysInstanced(gl.POINTS, 0, S.NP, 4); }
      } else {
        common(P.gal); gl.bindVertexArray(R.gal); gl.uniform1f(P.gal.u("uBp"), pulse(t)); gl.uniform1i(P.gal.u("uMode"), 0);
        gl.drawArraysInstanced(gl.POINTS, 0, S.NP, 6);
        const age = t - T_FLASH;
        if (age < 0.7) { common(P.ray); gl.bindVertexArray(emptyVao); gl.uniform2fv(P.ray.u("uRay"), S.rays); gl.uniform1f(P.ray.u("uAge"), age); gl.drawArrays(gl.POINTS, 0, RAYS * 40); }
      }
      gl.disable(gl.DEPTH_TEST);
      // 2. nebula (galaxy only): coarse additive grid -> max -> blur
      let nebK = 0;
      const gw = Math.max(Math.floor(cols / 6), 4), gh = Math.max(Math.floor(rows / 6), 4), ghM = R.nAcc.h;
      if (galaxy && t > T_FLASH + 0.2) {
        const left = t < T_RE ? 1 : 1 - eaten2(t);
        nebK = 255 * 0.7 * left * sstep(T_FLASH + 0.2, T_FLASH + 0.9, t) * (1 + 0.3 * pulse(t));
        gl.bindFramebuffer(gl.FRAMEBUFFER, R.fAcc); gl.viewport(0, 0, gw, gh); gl.clear(gl.COLOR_BUFFER_BIT);
        gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
        common(P.gal); gl.bindVertexArray(R.gneb); gl.uniform1i(P.gal.u("uMode"), 1); gl.uniform1f(P.gal.u("uBp"), pulse(t));
        gl.uniform4f(P.gal.u("uNeb"), gw, gh, cols * cw, rows * ch);
        gl.drawArrays(gl.POINTS, 0, S.NP);
        gl.disable(gl.BLEND); gl.bindVertexArray(emptyVao);
        gl.bindFramebuffer(gl.FRAMEBUFFER, R.fMax); gl.viewport(0, 0, ghM, 1);
        gl.useProgram(P.nmax); bindTex(P.nmax, "uAcc", R.nAcc, 0); gl.drawArrays(gl.TRIANGLES, 0, 3);
        gl.bindFramebuffer(gl.FRAMEBUFFER, R.fNeb); gl.viewport(0, 0, gw, gh);
        gl.useProgram(P.nblur); bindTex(P.nblur, "uAcc", R.nAcc, 0); bindTex(P.nblur, "uMax", R.nMax, 1); gl.drawArrays(gl.TRIANGLES, 0, 3);
      }
      gl.bindVertexArray(emptyVao);
      // 3. cell pass: ring, hole, flash, shockwave
      gl.bindFramebuffer(gl.FRAMEBUFFER, R.fCell); gl.viewport(0, 0, cols, rows);
      const c = P.cell; gl.useProgram(c);
      bindTex(c, "uGrid", R.gridC, 0); bindTex(c, "uDepth", R.gridD, 1);
      gl.uniform4f(c.u("uCell"), cw, ch, x0, y0); gl.uniform2f(c.u("uView"), W, H); gl.uniform1f(c.u("uU0"), U0r); gl.uniform2f(c.u("uOff"), view.ox, view.oy); gl.uniform3fv(c.u("uHole"), hole);
      gl.uniform1f(c.u("uRh"), rh);
      const eatenNow = t < T_FLASH ? fracAt(t) - fracAt(t - 1 / 60) : 0;
      gl.uniform1f(c.u("uRR"), rhs * (1 + 0.18 * pl) * (1 + 0.07 * tens * Math.sin(t * 53) * Math.sin(t * 31)));
      gl.uniform1f(c.u("uRW"), 0.006 + 0.006 * pl);
      gl.uniform1f(c.u("uRingAmp"), 0.9 + 1.4 * pl + 2 * Math.min(1, eatenNow * 400) + 0.9 * tens * Math.abs(Math.sin(t * 47)));
      gl.uniform1f(c.u("uFl"), sstep(T_COLLAPSE + 0.25, T_FLASH, t) * (1 - sstep(T_FLASH, T_FLASH + 0.45, t)));
      gl.uniform1f(c.u("uAgeF"), t >= T_FLASH ? t - T_FLASH : -1);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      // 4. glyphs -> full-resolution image
      gl.bindFramebuffer(gl.FRAMEBUFFER, R.fImg); gl.viewport(0, 0, W, H);
      const px = P.pix; gl.useProgram(px);
      bindTex(px, "uCellT", R.cellT, 0); bindTex(px, "uAtlas", at.tex, 1); bindTex(px, "uNebT", R.nOut, 2);
      gl.uniform4f(px.u("uCell"), cw, ch, x0, y0); gl.uniform2f(px.u("uGridN"), cols, rows); gl.uniform1f(px.u("uNebK"), nebK);
      gl.uniform2f(px.u("uNebScale"), gw / R.nOut.w, gh / R.nOut.h);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      if (opts.debugNoGlow) { gl.bindFramebuffer(gl.FRAMEBUFFER, R.fH1); gl.viewport(0, 0, R.h1.w, R.h1.h); gl.clear(gl.COLOR_BUFFER_BIT); } else {
      // 5. glow: quarter-res downsample + separable gaussian (sigma 5 px per 11 px base cell, like GaussianBlur(5))
      const sig = Math.sqrt(Math.max(0.1, Math.pow(5 * atlasFor(S.s0).ch / 11, 2) - 1.25)) / 4, rad = Math.min(24, Math.ceil(3 * sig));
      gl.viewport(0, 0, R.h1.w, R.h1.h);
      gl.bindFramebuffer(gl.FRAMEBUFFER, R.fH1); gl.useProgram(P.down); bindTex(P.down, "uImg", R.img, 0); gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.useProgram(P.blur); gl.uniform1f(P.blur.u("uSig"), sig); gl.uniform1i(P.blur.u("uRad"), rad);
      gl.bindFramebuffer(gl.FRAMEBUFFER, R.fH2); bindTex(P.blur, "uImg", R.h1, 0); gl.uniform2i(P.blur.u("uDir"), 1, 0); gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.bindFramebuffer(gl.FRAMEBUFFER, R.fH1); bindTex(P.blur, "uImg", R.h2, 0); gl.uniform2i(P.blur.u("uDir"), 0, 1); gl.drawArrays(gl.TRIANGLES, 0, 3);
      }
      // 6. compose + dim to the canvas
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, W, H);
      gl.useProgram(P.fin); bindTex(P.fin, "uImg", R.img, 0); bindTex(P.fin, "uGlow", R.h1, 1); gl.uniform1f(P.fin.u("uDim"), opts.dim); gl.uniform1f(P.fin.u("uMag"), mag);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    function bindTex(p, name, t, unit) { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u(name), unit); }

    // One wake-up per drawn frame: a timer waits until the next frame is due, then asks for one
    // animation frame. Asking for a frame on every display refresh would wake the browser at 60+ Hz.
    let timerId = 0;
    function frame(now) {
      raf = 0;
      if (disposed || paused || !onScreen || document.hidden || !R) return;
      const early = 1000 / opts.fps - 2 - (now - last);
      if (early > 0) { // arrived before the frame is due (fast display or no vsync): sleep the rest, then one rAF
        timerId = setTimeout(() => { timerId = 0; if (!raf) raf = requestAnimationFrame(frame); }, early);
        return;
      }
      last = now;
      const c0 = performance.now();
      stepView(now);
      if (timer && st.timing) {
        if (query && gl.getQueryParameter(query, gl.QUERY_RESULT_AVAILABLE)) {
          if (!gl.getParameter(timer.GPU_DISJOINT_EXT)) st.gpuMs.push(gl.getQueryParameter(query, gl.QUERY_RESULT) / 1e6);
          gl.deleteQuery(query); query = null;
        }
        if (!query) { query = gl.createQuery(); gl.beginQuery(timer.TIME_ELAPSED_EXT, query); draw(curT(now)); gl.endQuery(timer.TIME_ELAPSED_EXT); }
        else draw(curT(now));
      } else draw(curT(now));
      st.cpuMs += performance.now() - c0; st.frames++;
      if (st.frames === 1) canvas.style.opacity = "1";
      schedule();
    }
    function schedule() {
      if (raf || timerId || disposed || paused || !onScreen || document.hidden) return;
      const wait = 1000 / opts.fps - (performance.now() - last) - 4; // rAF lands on the next vsync
      if (wait <= 0) raf = requestAnimationFrame(frame);
      else timerId = setTimeout(() => { timerId = 0; schedule(); }, wait);
    }
    const curT = (now) => (opts.time != null ? opts.time : pmod((now - t0) / 1000 * opts.speed, DURATION));
    const kick = schedule;

    const onVis = () => kick();
    document.addEventListener("visibilitychange", onVis);
    const io = new IntersectionObserver((es) => { onScreen = es[es.length - 1].isIntersecting; kick(); });
    io.observe(canvas);
    let rzT = 0;
    const ro = new ResizeObserver(() => { clearTimeout(rzT); rzT = setTimeout(() => { if (!disposed && R) layout().then(kick); }, 200); });
    ro.observe(canvas);
    canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); paused = true; });

    const handle = {
      canvas,
      dispose() {
        if (disposed) return; disposed = true;
        cancelAnimationFrame(raf); clearTimeout(timerId); io.disconnect(); ro.disconnect(); clearTimeout(rzT);
        document.removeEventListener("visibilitychange", onVis);
        freeResources(); atlases.forEach((a) => gl.deleteTexture(a.tex)); atlases.clear();
        Object.values(P).forEach((p) => gl.deleteProgram(p)); gl.deleteVertexArray(emptyVao);
        gl.getExtension("WEBGL_lose_context")?.loseContext(); canvas.remove();
      },
      pause() { paused = true; cancelAnimationFrame(raf); clearTimeout(timerId); raf = 0; timerId = 0; },
      resume() { paused = false; kick(); },
      setDim(x) { opts.dim = x; },
      // zoom by factor toward the point (clientX, clientY); 1..MAX_ZOOM, redrawn sharp at every step
      zoomAt(factor, clientX, clientY) {
        if (!S) return;
        const rect = canvas.getBoundingClientRect(), U = S.U0;
        view.ax = (clientX - rect.left) * opts.scale - st.W / 2; view.ay = st.H / 2 - (clientY - rect.top) * opts.scale;
        view.wx = view.ox + view.ax / (U * view.z); view.wy = view.oy + view.ay / (U * view.z); // picture point under the pointer
        view.zT = Math.max(1, Math.min(MAX_ZOOM, view.zT * factor)); view.tPrev = performance.now();
        if (opts.time != null || paused) { view.z = view.zT; setCentre(); }
        kick();
      },
      // Alt + wheel helper for the host: handle.onWheel(event) zooms and returns true when it used the event
      onWheel(e) {
        if (!e.altKey || e.ctrlKey || e.deltaY === 0) return false;
        e.preventDefault(); e.stopPropagation();
        this.zoomAt(Math.exp(-Math.max(-300, Math.min(300, e.deltaY)) * 0.0015), e.clientX, e.clientY);
        return true;
      },
      zoom() { return view.zT; },
      renderAt(t) { if (!R) return false; draw(t); canvas.style.transition = "none"; canvas.style.opacity = "1"; return true; },
      stats(timing) { if (timing !== undefined) { st.timing = !!timing; st.gpuMs = []; st.frames = 0; st.cpuMs = 0; } return Object.assign({}, st, { gpuMs: st.gpuMs.slice() }); },
    };
    handle.ready = (async () => {
      try {
        // wait for the background compile without blocking (one cheap status poll per 16 ms)
        while (par && !Object.values(P).every((p) => gl.getProgramParameter(p, par.COMPLETION_STATUS_KHR))) {
          await new Promise((res) => setTimeout(res, 16));
          if (disposed) return false;
        }
        Object.values(P).forEach((p) => checkProgram(gl, p));
        // first use of each program once, one per slice, so the driver's last set-up is not paid in one frame
        const warm = tex(gl, 1, 1, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, gl.NEAREST), wf = fbo(gl, warm);
        gl.viewport(0, 0, 1, 1); gl.bindVertexArray(emptyVao);
        for (const [k, p] of Object.entries(P)) {
          await new Promise((res) => setTimeout(res, 0)); if (disposed) return false;
          gl.bindFramebuffer(gl.FRAMEBUFFER, wf); gl.useProgram(p); p.u("uT");
          gl.drawArrays(["star", "wall", "gal", "ray"].includes(k) ? gl.POINTS : gl.TRIANGLES, 0, k === "ray" ? 1 : 3);
        }
        gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.deleteFramebuffer(wf); gl.deleteTexture(warm);
        if (!(await layout())) return false;
        t0 = performance.now() - opts.start * 1000 / opts.speed; // open on the formed code wall, not the zoom-in intro
        kick();
        return true;
      } catch (e) { console.warn(e); handle.dispose(); return false; }
    })();
    return handle;
  }

  const api = { mount, version: "1.4.0" };
  if (typeof window !== "undefined") window.BlackholeBg = api;
  if (typeof module !== "undefined") module.exports = api;
})();
