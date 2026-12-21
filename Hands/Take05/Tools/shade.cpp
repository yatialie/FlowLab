#include <cmath>
#include <vector>
#include <algorithm>
struct V {float x,y,z;
 V operator+(V b)const{return{x+b.x,y+b.y,z+b.z};}
 V operator-(V b)const{return{x-b.x,y-b.y,z-b.z};}
 V operator*(float a)const{return{x*a,y*a,z*a};}
 float dot(V b)const{return x*b.x+y*b.y+z*b.z;}
 V cross(V b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
 V unit()const{return *this*(1.f/sqrtf(dot(*this)+1.e-18f));}
};
struct Tri {int a,b,c;};
extern "C" __declspec(dllexport) void raster(int width,int height,int nv,int nf,V* screen,V* pos,Tri* f,V* col,V* out,float* depth){
 std::vector<V> n(nv),lit(nv);
 for(int i=0;i<nf;i++){
  auto [a,b,c]=f[i];V normal=(pos[b]-pos[a]).cross(pos[c]-pos[a]).unit();
  n[a]=n[a]+normal;n[b]=n[b]+normal;n[c]=n[c]+normal;
 }
 for(int i=0;i<nv;i++){
  V u=n[i].unit();
  float m=.53f+.45f*std::max(0.f,u.dot(V{-.52f,-.33f,.785f}))+.15f*u.z+.19f*std::max(0.f,u.x+.4f*u.y);
  lit[i]=col[i]*m;
 }
 for(int i=0;i<nf;i++){
  auto [a,b,c]=f[i];V p=screen[a],u=screen[b],v=screen[c];
  int l=std::max(0,(int)std::floor(std::min(p.x,std::min(u.x,v.x)))),r=std::min(width-1,(int)std::ceil(std::max(p.x,std::max(u.x,v.x))));
  int t=std::max(0,(int)std::floor(std::min(p.y,std::min(u.y,v.y)))),b0=std::min(height-1,(int)std::ceil(std::max(p.y,std::max(u.y,v.y))));
  u=u-p;v=v-p;float det=u.x*v.y-u.y*v.x;
  if(fabsf(det)<1.e-7f)continue;
  float inv=1.f/det;
  for(int y=t;y<=b0;y++)for(int x=l;x<=r;x++){
   float rx=x-p.x,ry=y-p.y,aa=(rx*v.y-ry*v.x)*inv,bb=(ry*u.x-rx*u.y)*inv;
   if(aa<0||bb<0||aa+bb>1.000001f)continue;
   float z=p.z+aa*u.z+bb*v.z;int k=y*width+x;
   if(z>depth[k]){depth[k]=z;out[k]=lit[a]*(1-aa-bb)+lit[b]*aa+lit[c]*bb;}
  }
 }
}