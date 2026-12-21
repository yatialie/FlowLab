// Multiple rigid relative translations against the same refitted skinned BVH.
// The result is only a feasibility mask. Publication always re-tests the actual poses.
#include "skincheck.cpp"
static inline bool shifted(const Box& a,const Box& b,V d) {
 return a.a+d.x<=b.d&&b.a<=a.d+d.x&&a.b+d.y<=b.e&&b.b<=a.e+d.y&&a.c+d.z<=b.f&&b.c<=a.f+d.z;
}
static bool any_hit(const Hand& a,const Hand& b,int l,int r,V d){
 if(l<0||r<0||!shifted(a.bb[l],b.bb[r],d))return false;
 const Topo& topo=a.top;const Node& q=topo.nodes[l];const Node& p=topo.nodes[r];
 if(q.l<0&&p.l<0){
  for(int i=q.a;i<q.b;i++){
   int x=topo.ids[i];if(!shifted(a.tr[x],b.bb[r],d))continue;
   Tri tx=topo.t[x];
   for(int j=p.a;j<p.b;j++){
    int y=topo.ids[j];if(!shifted(a.tr[x],b.tr[y],d))continue;
    V u[3]={a.x[tx.a]+d,a.x[tx.b]+d,a.x[tx.c]+d};
    if(hit(u,b.x.data(),Tri{0,1,2,0},topo.t[y]))return true;
   }
  }
  return false;
 }
 if(p.l<0||(q.l>=0&&a.bb[l].extent()>b.bb[r].extent()))
  return any_hit(a,b,q.l,r,d)||any_hit(a,b,q.r,r,d);
 return any_hit(a,b,l,p.l,d)||any_hit(a,b,l,p.r,d);
}
extern "C" __declspec(dllexport) void search_offsets(int n,int nt,int nv,int candidates,int threads,
 const V* verts,const float* weights,const Tri* tris,const M* mats,const V* offsets,const float* profile,uint8_t* output){
 if(n<=0||candidates<=0||threads<=0)return;
 Topo top(nv,nt,verts,weights,tris);
 atomic<int> next(0);vector<thread> tasks;
 for(int t=0;t<threads;t++)tasks.emplace_back([&](){
  Hand a(top),b(top);
  while(true){
   int i=next.fetch_add(1);if(i>=n)break;
   a.update(mats+66*i);b.update(mats+66*i+33);
   int last=0;
   for(int j=0;j<candidates;j++){
    V d=offsets[j]*profile[i];uint8_t v=0;
    for(int p=0;p<64;p++){
     int h=(p+last)%64;
     if(any_hit(a,b,top.roots[h/8],top.roots[h%8],d)){last=h;v=1;break;}
    }
    output[i*candidates+j]=v;
   }
  }
 });
 for(auto& t:tasks)t.join();
}