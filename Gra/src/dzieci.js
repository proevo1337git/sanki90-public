import * as T from 'three';

// Sylwetki z dwóch instancjonowanych geometrii. Lokalny przód to +Z.
const V = T.Vector3, up = new V(0,1,0);
const ramp = (a,b,t) => T.MathUtils.smoothstep(t,a,b);
export function ekipa(scene, wys) {
  const mat = new T.MeshBasicMaterial({color:0xffffff});
  const group = new T.Group();
  group.name = 'Dzieci na górce';
  scene.add(group);
  function batch(geo) {
    const m = new T.InstancedMesh(geo,mat,128);
    m.frustumCulled = false;
    m.count = 0;
    m.instanceMatrix.setUsage(T.DynamicDrawUsage);
    group.add(m);
    return m;
  }
  const ball = batch(new T.SphereGeometry(.5,12,8)), box = batch(new T.BoxGeometry());
  const obj = new T.Object3D(), color = new T.Color(), frame = new T.Object3D();
  const local = (x,y,z) => new V(x,y,z).applyMatrix4(frame.matrix);
  function part(m,c,p,w,h,d,q=frame.quaternion) {
    obj.position.copy(p); obj.scale.set(w,h,d); obj.quaternion.copy(q); obj.updateMatrix();
    m.setMatrixAt(m.count,obj.matrix);
    m.setColorAt(m.count++,color.set(c).multiplyScalar(.50));
  }
  function oval(c,x,y,z,w,h,d=w) { part(ball,c,local(x,y,z),w,h,d); }
  function rod(c,a,b,width,m=ball) {
    const dir = b.clone().sub(a);
    part(m,c,a.clone().lerp(b,.5),width,dir.length()+(m===ball?width*.72:0),width,
      new T.Quaternion().setFromUnitVectors(up,dir.normalize()));
  }
  const navy=0x323751, boot=0x252239, cream=0xffefcb, wood=0xb46238;
  function actor(t,side,coat,cap) {
    // Zjazd, zatrzymanie, podejście poboczem i powrót na start.
    const down = ramp(1,6,t), back = ramp(7,23,t);
    const ride = ramp(0,1,t)-ramp(6,7,t);
    const turn = ramp(6,8,t)-ramp(22,24,t);
    const x = 19.1 + side*(1.15+2.25*turn) - 1.7*(down-back);
    const z = 12 + 15*(down-back);
    const yaw = -.113 + side*Math.PI*turn;
    const dx=Math.sin(yaw), dz=Math.cos(yaw);
    const slope=(a,b)=>Math.atan2(wys(a-.4*dx,b-.4*dz)-wys(a+.4*dx,b+.4*dz),.8);
    const pull = 1.12*(1-ride);
    const sx=x-dx*pull, sz=z-dz*pull;
    frame.position.set(sx,wys(sx,sz)+.045,sz);
    frame.rotation.set(slope(sx,sz),yaw,0,'YXZ'); frame.updateMatrix();
    const rope = local(0,.14,.43);
    for(const s of [-1,1]){
      part(box,navy,local(.16*s,0,0),.04,.045,.96);
      rod(wood,local(.16*s,0,.46),local(.16*s,.14,.53),.046,box);
      for(const a of [-.29,.29]) part(box,wood,local(.16*s,.08,a),.045,.16,.05);
    }
    for(let i=-1;i<=1;i++) part(box,0xe29b50,local(.123*i,.165,0),.112,.045,.84);
    frame.position.set(x,wys(x,z)+.045*ride,z);
    frame.rotation.set(slope(x,z)*ride,yaw,0,'YXZ');frame.updateMatrix();
    const walk = ramp(6,8,t)-ramp(22,24,t);
    const step = Math.sin(back*15*8)*walk;
    // Przy końcu zjazdu lekkie przechylenie i odzyskanie równowagi.
    const tilt = side*.48*Math.sin(Math.PI*ramp(5.5,6.85,t));
    frame.rotateZ(tilt); frame.updateMatrix();
    const y=.53-.25*ride+.026*Math.abs(step);
    oval(coat,0,y+.2,0,.44,.53,.34);
    oval(cap,0,y+.38,0,.43,.105,.36);
    oval(0xe4a680,0,y+.53,.025,.302,.325,.302);
    oval(cap,0,y+.65,0,.345,.22,.35);
    oval(cream,0,y+.745,0,.115,.115);
    for(const s of [-1,1]){
      oval(boot,.06*s,y+.534,.161,.026,.031);
      const stride=s*step;
      const knee=local(.105*s,y-.225+.303*ride,.075+.19*ride+.105*stride);
      const foot=local(.115*s,.08+.08*Math.max(0,stride)+.034*ride,.45*ride+.205*stride);
      rod(navy,local(.09*s,y,0),knee,.154);
      rod(navy,knee,foot,.136);
      part(ball,boot,foot.clone().addScaledVector(new V(dx,0,dz),.048),.157,.15,.247);
      let hand=local(.225*s,y+.035+.085*ride,.21*ride-.14*stride-.16*(1-ride));
      // Rzut na pobocze podczas powrotu.
      if(s===-1 && t>=13 && t<=15){
        const lift=ramp(13,13.55,t)-ramp(13.8,14.4,t);
        hand.lerp(local(-.34,y+.5,.25),lift);
        if(t<13.8) part(ball,0xf5fbff,hand.clone().add(new V(0,.08,0)),.115,.115,.115);
        else if(t<14.8){
          const f=t-13.8;
          const p=local(-.34,y+.58,.25);
          p.x+=side*3.2*f; p.z-=1.4*f;
          p.y+=2.6*f-4.905*f*f;
          if(p.y>wys(p.x,p.z)) part(ball,0xf5fbff,p,.115,.115,.115);
        }
      }
      rod(coat,local(.17*s,y+.32,0),hand,.151);
      part(ball,cap,hand,.135,.14,.145);
      if(s===1 && ride<.99) rod(wood,hand,rope,.012,box);
    }
  }
  let time=0;
  return (dt,widoczne=true)=>{
    group.visible=widoczne;
    if(!widoczne) return;
    time=(time+dt)%24;
    ball.count=box.count=0;
    actor(time,-1,0xe34334,0xffbb39);
    actor((time+12)%24,1,0x149e9e,0xff697e);
    for(const m of [ball,box]){
      m.instanceMatrix.needsUpdate=true;
      m.instanceColor.needsUpdate=true;
    }
  };
}
