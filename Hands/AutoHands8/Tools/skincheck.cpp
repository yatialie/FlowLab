// CPU validation of linear skinning. Per-digit refit BVHs, excluding web transitions.
// All dimensions in cm. Each output row is one interacting pair of mesh regions.
#include <cmath>
#include <algorithm>
#include <vector>
#include <memory>
#include <array>
#include <numeric>
#include <thread>
#include <atomic>
#include <cstdint>
using namespace std;
struct V{
 float x,y,z;
 float operator[](int i)const{return (&x)[i];}
 V operator+(V o)const{return {x+o.x,y+o.y,z+o.z};}
 V operator-(V o)const{return {x-o.x,y-o.y,z-o.z};}
 V operator*(float s)const{return {x*s,y*s,z*s};}
 float dot(V o)const{return x*o.x+y*o.y+z*o.z;}
 V cross(V o)const{return {y*o.z-z*o.y,z*o.x-x*o.z,x*o.y-y*o.x};}
 float len()const{return sqrtf(dot(*this));}
};
struct M{ float m[12]; V apply(V p)const{
 return {p.x*m[0]+p.y*m[1]+p.z*m[2]+m[3],p.x*m[4]+p.y*m[5]+p.z*m[6]+m[7],p.x*m[8]+p.y*m[9]+p.z*m[10]+m[11]};}
};
struct Tri{int a,b,c,r;};
struct Box{
 float a=1e5f,b=1e5f,c=1e5f,d=-1e5f,e=-1e5f,f=-1e5f;
 void add(V p){a=min(a,p.x);b=min(b,p.y);c=min(c,p.z);d=max(d,p.x);e=max(e,p.y);f=max(f,p.z);}
 void include(const Box& q){a=min(a,q.a);b=min(b,q.b);c=min(c,q.c);d=max(d,q.d);e=max(e,q.e);f=max(f,q.f);}
 float extent()const{return d-a+e-b+f-c;}
 bool touch(const Box& q)const{return a<=q.d&&b<=q.e&&c<=q.f&&d>=q.a&&e>=q.b&&f>=q.c;}
 int axis()const{return d-a>e-b?(d-a>f-c?0:2):(e-b>f-c?1:2);}
};
struct Node{int a,b,l=-1,r=-1;};
struct Weight{int k;float w;};
struct Topo{
 const V* v;const Tri* t;int nv,nt;
 vector<int> ids,ptr;vector<Weight>w;vector<V> mid;
 vector<Node> nodes;int roots[8];
 int build(int a,int b){
  if(a==b)return -1;
  int n=int(nodes.size());nodes.push_back({a,b});
  if(b-a>6){
   Box bb;for(int i=a;i<b;i++)bb.add(mid[ids[i]]);int ax=bb.axis(),m=(a+b)/2;
   nth_element(ids.begin()+a,ids.begin()+m,ids.begin()+b,[&](int u,int v){return mid[u][ax]<mid[v][ax];});
   int l=build(a,m),r=build(m,b);nodes[n].l=l;nodes[n].r=r;
  }return n;
 }
 Topo(int nv0,int nt0,const V* v0,const float* wt,const Tri* t0):v(v0),t(t0),nv(nv0),nt(nt0),mid(nt0){
  for(int i=0;i<nv;i++){ptr.push_back(int(w.size()));for(int k=0;k<33;k++)if(wt[i*33+k]>.00001f)w.push_back({k,wt[i*33+k]});}
  ptr.push_back(int(w.size()));
  for(int i=0;i<nt;i++)mid[i]=(v[t[i].a]+v[t[i].b]+v[t[i].c])*(1.f/3);
  for(int j=0;j<8;j++){
   int a=int(ids.size());for(int i=0;i<nt;i++)if(t[i].r==j)ids.push_back(i);
   roots[j]=build(a,int(ids.size()));
  }
 }
};
struct Hand{
 const Topo& top; vector<V>x;vector<Box>tr,bb;
 Hand(const Topo& t):top(t),x(t.nv),tr(t.nt),bb(t.nodes.size()){}
 void update(const M*m){
  for(int i=0;i<top.nv;i++){
   V p=top.v[i],b={0,0,0};for(int k=top.ptr[i];k<top.ptr[i+1];k++){auto s=top.w[k];b=b+m[s.k].apply(p)*s.w;}x[i]=b;
  }
  for(int j=int(bb.size())-1;j>=0;j--){
   auto n=top.nodes[j];Box b;
   if(n.l<0){
    for(int i=n.a;i<n.b;i++){
     int u=top.ids[i];Tri t=top.t[u];Box a;
     a.add(x[t.a]);a.add(x[t.b]);a.add(x[t.c]);tr[u]=a;b.include(a);
    }
   }else{b.include(bb[n.l]);b.include(bb[n.r]);}
   bb[j]=b;
  }
 }
};
static inline bool seg(V a,V b,V p,V e1,V e2){
 V d=b-a,h=d.cross(e2);float den=e1.dot(h);if(fabsf(den)<1e-10f)return false;
 V s=a-p;float u=s.dot(h)/den;if(u<0.f||u>1.f)return false;
 V q=s.cross(e1);float v=d.dot(q)/den;if(v<0.f||u+v>1.f)return false;
 float t=e2.dot(q)/den;return t>.00003f&&t<.99997f;
}
static inline bool hit(const V*x,const V*y,Tri t,Tri u){
 V a=x[t.a],b=x[t.b],c=x[t.c],p=y[u.a],q=y[u.b],r=y[u.c],v=q-p,w=r-p,h=b-a,k=c-a;
 V n=v.cross(w);float aa=(a-p).dot(n),bb=(b-p).dot(n),cc=(c-p).dot(n);
 if((aa>0&&bb>0&&cc>0)||(aa<0&&bb<0&&cc<0))return false;
 V n2=h.cross(k);float dd=(p-a).dot(n2),ee=(q-a).dot(n2),ff=(r-a).dot(n2);
 if((dd>0&&ee>0&&ff>0)||(dd<0&&ee<0&&ff<0))return false;
 return seg(a,b,p,v,w)||seg(b,c,p,v,w)||seg(c,a,p,v,w)||seg(p,q,a,h,k)||seg(q,r,a,h,k)||seg(r,p,a,h,k);
}
struct Row{int count=0; int s[8][2]={};};
void collide(const Hand& A,const Hand& B,int l,int r,Row& out){
 if(l<0||r<0||!A.bb[l].touch(B.bb[r]))return;
 const Topo& top=A.top;
 const Node& q=top.nodes[l];const Node& p=top.nodes[r];
 if(q.l<0&&p.l<0){
  for(int i=q.a;i<q.b;i++){
   int a=top.ids[i];auto& m=A.tr[a];if(!m.touch(B.bb[r]))continue;
   for(int j=p.a;j<p.b;j++){
    int b=top.ids[j];if(!m.touch(B.tr[b]))continue;
    Tri t=top.t[a],u=top.t[b];
    if(&A==&B&&(t.a==u.a||t.a==u.b||t.a==u.c||t.b==u.a||t.b==u.b||t.b==u.c||t.c==u.a||t.c==u.b||t.c==u.c))continue;
    if(hit(A.x.data(),B.x.data(),t,u)){
     int k=out.count++;int idx=k<8?k:int(((uint32_t(k)*2654435761u)^(uint32_t(b)*91771u))%uint32_t(k+1));
     if(idx<8){out.s[idx][0]=a;out.s[idx][1]=b;}
    }
   }
  }
 }else if(p.l<0||(q.l>=0&&A.bb[l].extent()>B.bb[r].extent())){
  collide(A,B,q.l,r,out);collide(A,B,q.r,r,out);
 }else{collide(A,B,l,p.l,out);collide(A,B,l,p.r,out);}
}
// Labels 0..4 digits, 5 palm, 6 wrist, 7 proximal digits (used only for inter-hand).
extern "C" __declspec(dllexport) void check(int n,int nt,int nv,int threads,const V*verts,const float*weights,const Tri*tris,const M*mat,const int*valid,Row*rows){
 // During one solve every pose uses the same topology and the same bind mesh.
 // Refit boxes each frame, cache only the immutable, per-thread topology and sparse weights.
 static thread_local std::unique_ptr<Topo> cache;
 static thread_local const float* srcWeights=nullptr;
 if(!cache||cache->nv!=nv||cache->nt!=nt||cache->v!=verts||cache->t!=tris||weights!=srcWeights){
  cache.reset(new Topo(nv,nt,verts,weights,tris));srcWeights=weights;
 }
 const Topo& top=*cache;
 atomic<int> next(0);vector<thread> tasks;
 for(int j=0;j<threads;j++)tasks.emplace_back([&](){
  Hand a(top),b(top);
  while(true){
   int i=next.fetch_add(1);if(i>=n)return;
   Row* cur=rows+120*i;
   for(int k=0;k<2;k++){
    if(!valid[i*2+k])continue;Hand& h=k?b:a;h.update(mat+(i*2+k)*33);
    int m=0;for(int r=0;r<8;r++)for(int s=0;s<r;s++,m++){
     if(r==7||s>4)continue;
     collide(h,h,top.roots[r],top.roots[s],cur[28*k+m]);
    }
   }
   if(valid[2*i]&&valid[2*i+1])for(int x=0;x<8;x++)for(int y=0;y<8;y++)
     collide(a,b,top.roots[x],top.roots[y],cur[56+8*x+y]);
  }
 });
 for(auto& t:tasks)t.join();
}