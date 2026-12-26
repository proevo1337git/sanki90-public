// Blask fajerwerku na osiedlu: łuna w zawiesinie nad dachami i odbicie na śniegu i ścianach, dokładane w przebiegu mgły. Same iskry rysuje fajerwerki.js.
import * as THREE from 'three';
export const FAJ_U = { uFaP: { value: new THREE.Vector3(0, 60, 120) }, uFaK: { value: new THREE.Vector3() } };
const wst = (t, a, f) => t.includes(a) ? t.replace(a, () => f(a)) : (console.warn('blask: brak miejsca', a.slice(0, 50)), t);
export const zBlaskM = (f) => wst(wst(f, 'void main(){', (a) => 'uniform vec3 uFaP,uFaK;\n' + a), 'o=vec4(c,1.); }', (a) => /* glsl */`
  if(uFaK.r+uFaK.g+uFaK.b>0.){ vec3 l=uFaP-uCam; float an=max(1.-dot(d,normalize(l)),0.),ha=(1.3*exp(-an*260.)+.55*exp(-an*30.)+.07)*(.75+.5*n); vec3 P=uCam+d*T,nw=cross(dFdx(P),dFdy(P)); float s=0.;
    if(z<1.){ ha*=(1.-tr)*.8; vec3 q=uFaP-P; float r2=dot(q,q); nw/=length(nw)+1e-9; if(dot(nw,d)>0.) nw=-nw; s=max(dot(nw,q),0.)/sqrt(r2)*min(1e4/r2,2.5); }
    c+=uFaK*(ha+s*(.12+.62*c/(max(c.r,max(c.g,c.b))+.06))); }
  ` + a);
