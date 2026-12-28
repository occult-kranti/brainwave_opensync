#include <cstdint>
#include <algorithm>
extern "C" void compose(const uint8_t* __restrict__ cache,const float* __restrict__ R,
 const float* __restrict__ fill,uint8_t* __restrict__ out,int n,float progress,
 const float* __restrict__ prev,const float* __restrict__ next) {
 float r=1.24f-1.55f*progress, reserve=1.f-progress;
 float d0=next[0]-prev[0],d1=next[1]-prev[1],d2=next[2]-prev[2];
 #pragma GCC ivdep
 for(int i=0;i<n;i++){
  float q=std::min(1.f,std::max(0.f,(R[i]-r)/.26f+.5f));
  q=q*q*(3.f-2.f*q);float b=.88f*q+.12f*progress;
  float f=cache[2*i+1]*(1.f/255.f),h=cache[2*i]*(1.f/255.f);
  float a=f*b+(1.f-f)*reserve;
  float x=fill[3*i]+h*(prev[0]+a*d0),y=fill[3*i+1]+h*(prev[1]+a*d1),z=fill[3*i+2]+h*(prev[2]+a*d2);
  out[3*i]=(uint8_t)(std::min(1.f,std::max(0.f,x))*255.f);
  out[3*i+1]=(uint8_t)(std::min(1.f,std::max(0.f,y))*255.f);
  out[3*i+2]=(uint8_t)(std::min(1.f,std::max(0.f,z))*255.f);
 }
}
