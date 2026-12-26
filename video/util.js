// Small maths helpers: easing, monotone interpolation, seeded random.
export const cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),lerp=(a,b,t)=>a+(b-a)*t,D2R=Math.PI/180;
export const ss=(a,b,x)=>{const t=cl((x-a)/(b-a));return t*t*t*(t*(6*t-15)+10)};
export const out=(a,b,x)=>1-Math.pow(1-cl((x-a)/(b-a)),3);
export function pchip(k){ // monotone cubic through [[x,y],...], constant outside
  const n=k.length,h=[],d=[],m=[];for(let i=0;i<n-1;i++){h[i]=k[i+1][0]-k[i][0];d[i]=(k[i+1][1]-k[i][1])/h[i]}
  m[0]=n>1?d[0]:0;m[n-1]=n>1?d[n-2]:0;
  for(let i=1;i<n-1;i++){if(d[i-1]*d[i]<=0)m[i]=0;else{const a=2*h[i]+h[i-1],b=h[i]+2*h[i-1];m[i]=(a+b)/(a/d[i-1]+b/d[i])}}
  return x=>{if(x<=k[0][0])return k[0][1];if(x>=k[n-1][0])return k[n-1][1];let i=0;while(x>k[i+1][0])i++;
    const t=(x-k[i][0])/h[i],u=t*t,v=u*t;return (2*v-3*u+1)*k[i][1]+(v-2*u+t)*h[i]*m[i]+(3*u-2*v)*k[i+1][1]+(v-u)*h[i]*m[i+1]}}
export function rng(s){return()=>{s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
export const halton=(i,b)=>{let f=1,r=0;while(i>0){f/=b;r+=f*(i%b);i=Math.floor(i/b)}return r};
