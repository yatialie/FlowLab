#include "CupMode.h"
#include "ProceduralMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/World.h"

namespace CupGeometry {
using V=FVector;
using Col=FLinearColor;
const V X(1,0,0),Y(0,1,0),Z(0,0,1);
constexpr double TA=6.283185307179586;
struct Batch {
    TArray<V> P,N;
    TArray<int32> I;
    TArray<FVector2D> UV;
    TArray<FProcMeshTangent> T;
    void Vertex(V p,V n,double u,double v,V tan){
        P.Add(p);N.Add(n);UV.Emplace(u,v);T.Emplace(tan,false);
    }
    void Face(V p,V w,V h){
        const int k=P.Num();V n=h.Cross(w).GetSafeNormal(),t=w.GetSafeNormal();
        Vertex(p-(w+h)*.5,n,0,1,t);Vertex(p+(w-h)*.5,n,1,1,t);
        Vertex(p+(w+h)*.5,n,1,0,t);Vertex(p+(h-w)*.5,n,0,0,t);
        I.Append({k,k+1,k+2,k,k+2,k+3});
    }
    void Box(V p,V s){
        const V x=X*s.X,y=Y*s.Y,z=Z*s.Z;
        Face(p+.5*z,x,-y);Face(p-.5*z,x,y);Face(p+.5*x,-y,z);Face(p-.5*x,y,z);
        Face(p+.5*y,x,z);Face(p-.5*y,-x,z);
    }
    void Band(int a,int count,bool reverse=false){
        for(int i=0;i<count;i++){
            int j=a+i,k=a+(i+1)%count;
            if(reverse)Swap(j,k);
            I.Append({j,j+count,k+count,j,k+count,k});
        }
    }
    void Pipe(V a,V b,double ra,double rb,bool ends=false,bool inner=false,int count=80){
        V dir=(b-a).GetSafeNormal();V u=dir.Cross(FMath::Abs(dir.Z)>.8?Y:Z).GetSafeNormal(),v=dir.Cross(u);
        const int k=P.Num();
        for(int j=0;j<2;j++)for(int i=0;i<count;i++){
            const double t=TA*i/count;
            const V d=u*cos(t)+v*sin(t);
            V n=(d+dir*((ra-rb)/(b-a).Size())).GetSafeNormal();
            Vertex((j?b:a)+d*(j?rb:ra),inner?-n:n,double(i)/count,double(j),dir.Cross(d));
        }
        Band(k,count,inner);
        if(ends)for(int j=0;j<2;j++){
            const int h=P.Num();
            for(int i=0;i<count;i++)Vertex(P[k+j*count+i],j?dir:-dir,.5+.5*cos(TA*i/count),.5+.5*sin(TA*i/count),u);
            for(int i=2;i<count;i++)I.Append({h,h+i-(j?0:1),h+i-(j?1:0)});
        }
    }
    // Tubular ellipse in the W,H plane. Normal of strip faces away from the centreline.
    void Ring(V p,V w,V h,double r,double start=0,double stop=TA,int n=84){
        V across=w.Cross(h).GetSafeNormal();
        constexpr int count=18;
        for(int i=0;i<=n;i++){
            double a=start+(stop-start)*i/n;
            V c=p+w*cos(a)+h*sin(a),along=(h*cos(a)-w*sin(a)).GetSafeNormal(),out=along.Cross(across);
            for(int j=0;j<count;j++){
                double t=TA*j/count;
                V radial=across*cos(t)+out*sin(t);
                Vertex(c+radial*r,radial,double(i)/n,double(j)/count,along);
            }
            if(i)Band(P.Num()-2*count,count);
        }
    }
};
struct Shape {
    TMap<uint32,Batch> Pieces;
    Batch& Color(uint32 c){return Pieces.FindOrAdd(c);}
    UProceduralMeshComponent* Commit(AActor* owner,const TCHAR* label){
        auto* mesh=NewObject<UProceduralMeshComponent>(owner,FName(label));
        owner->AddInstanceComponent(mesh);
        mesh->SetMobility(EComponentMobility::Movable);
        mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        mesh->RegisterComponent();
        auto* mat=LoadObject<UMaterialInterface>(nullptr,TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
        int slot=0;
        for(auto& piece:Pieces){
            auto& b=piece.Value;
            mesh->CreateMeshSection(slot,b.P,b.I,b.N,b.UV,TArray<FColor>{},b.T,false);
            auto* m=UMaterialInstanceDynamic::Create(mat,mesh);
            uint32 h=piece.Key;
            m->SetVectorParameterValue(TEXT("Color"),Col::FromSRGBColor(FColor((h>>16)&255,(h>>8)&255,h&255)));
            mesh->SetMaterial(slot++,m);
        }
        return mesh;
    }
};
void Bathroom(Shape& s){
    // Matte counter, laminated edge, sill and staggered glazed wall.
    s.Color(0x756E5F).Box(V(-2,0,-2.3),V(77,215,4.2));
    s.Color(0xC3B8A1).Box(V(-2,0,-.58),V(77.1,216,1.15));
    s.Color(0x485957).Box(V(34,0,14),V(4,220,192));
    uint32 tiles[4]={0x72988C,0x7FA599,0x73968A,0x87A69B};
    for(int j=0;j<12;j++)for(int i=-5;i<6;i++){
        s.Color(tiles[(i*i+j*5+19)%4]).Box(V(31.54,23.*i+11.5*(j%2),j*11.+5.5),V(.92,22.86,10.85));
    }
    for(int side:{-1,1}){
        s.Color(0x677C78).Box(V(-4,side*74.,48),V(120,4,192));
        s.Color(0xA8B9AF).Box(V(-4,side*71.8,23),V(119,2,6));
    }
    s.Color(0x364439).Box(V(30.45,0,1.45),V(1.1,211,2.9));
    s.Color(0xB49B65).Box(V(29.85,0,2.72),V(.2,211,.13));
    // Fluted soap tray, bar, amber pump bottle and ceramic canister.
    auto tray=[&](V o){
        s.Color(0x334843).Box(o+Z*.5,V(9,15,1));
        for(int j=-6;j<7;j++)s.Color(0x698C83).Box(o+Z*1.05+Y*j,V(8,.53,.25));
        s.Color(0xE8D5B2).Box(o+Z*2.5,V(6.6,10,2.64));
        s.Color(0xF5E4C8).Box(o+Z*3.83,V(6.2,9.6,.13));
    };
    tray(V(16,-25,.01));
    const V bottle(21,22,0);
    s.Color(0x9C5428).Pipe(bottle,bottle+Z*14,3.64,3.64,true);
    s.Color(0x915233).Pipe(bottle+Z*14,bottle+Z*15.35,3.64,1.86,true);
    s.Color(0xE5D9B6).Pipe(bottle+Z*4,bottle+Z*11.5,3.68,3.68);
    for(double h:{5.0,5.3,10.5})s.Color(0x435049).Pipe(bottle+Z*h,bottle+Z*(h+.09),3.71,3.71);
    s.Color(0x272D2C).Pipe(bottle+Z*15.35,bottle+Z*17,2.,2.,true);
    s.Color(0x42413C).Pipe(bottle+Z*17,bottle+Z*19,.65,.65,true);
    s.Color(0x272D2C).Box(bottle+V(-1.7,-.3,19),V(6.7,1.5,.64));
    const V can(23,-10,0);
    s.Color(0xD6CFB5).Pipe(can,can+Z*8.5,4.2,4.38,true);
    s.Color(0x8C5738).Pipe(can+Z*8.5,can+Z*9.1,4.52,4.52,true);
    s.Color(0x9F704A).Pipe(can+Z*9.1,can+Z*9.34,4.48,4.28,true);
    // Three board joints outside the interaction surface.
    for(double x:{-35.,-15.,10.,27.})s.Color(0x948D7F).Box(V(x,0,-.005),V(.066,190,.012));
}
void Mug(Shape& s,double g,bool left){
    const uint32 teal=g<.9?0xBF6042:0x31877B;
    const uint32 edge=0x183941,ivory=0xF0EAD8,inside=0xE5DFC9;
    s.Color(teal).Pipe(V::ZeroVector,Z*10.6,3.8*g,4.34*g);
    s.Color(inside).Pipe(Z*.1,Z*10.6,3.53*g,4.06*g,false,true);
    s.Color(inside).Pipe(V::ZeroVector,Z*.55,3.8*g,3.62*g,true);
    s.Color(edge).Ring(Z*10.6,X*(4.2*g),Y*(4.2*g),.175*g);
    s.Color(edge).Ring(Z*.19,X*(3.75*g),Y*(3.75*g),.105*g);
    for(double z:{1.07,1.35,9.57}){
        auto r=[&](double h){return g*(3.813+.54*h/10.6);};
        s.Color(ivory).Pipe(Z*z,Z*(z+.115),r(z),r(z+.115));
    }
    V side=left?Y:-Y;
    s.Color(teal).Ring(side*(4.1*g)+Z*5.6,side*(3.5*g),Z*3.47,.55*g,-92.*TA/360.,92.*TA/360.,54);
    // Narrow brush rests inside the cup, opposite the wrist.
    V a=Z*.55+X*.8,b=Z*16.8+side*3.24+X*1.9;
    s.Color(ivory).Pipe(a,b,.42,.37,true,false,20);
    s.Color(0xD3854E).Pipe(a*.73+b*.27,a*.32+b*.68,.46,.43,true,false,20);
    s.Color(ivory).Box(b+Z*1.1,V(.67,1.18,2.65));
    for(int i=0;i<8;i++)s.Color(i%3==1?0x719C9A:0xD7DACB).Box(b+V(-.74,0,.14+.275*i),V(.94,.95,.235));
}
}
void ACupMode::Arrange(){
    using namespace CupGeometry;
    Shape Room;Bathroom(Room);Room.Commit(this,TEXT("EnamelCounter"));
    for(int i=0;i<2;i++){
        Shape Obj;Mug(Obj,i?.8:1.,bLeft);Cups[i]=Obj.Commit(this,i?TEXT("SmallMug"):TEXT("NormalMug"));
    }
    auto Light=[&](V p,double lum,FLinearColor c,double size,bool shadows){
        auto* bulb=NewObject<UPointLightComponent>(this);AddInstanceComponent(bulb);
        bulb->SetMobility(EComponentMobility::Movable);
        bulb->SetCastShadows(shadows);
        bulb->SetAttenuationRadius(360.f);bulb->SetSourceRadius(size);bulb->SetSoftSourceRadius(size*.3);
        bulb->SetIntensityUnits(ELightUnits::Candelas);
        bulb->SetLightColor(c,false);bulb->SetIntensity(lum);
        bulb->RegisterComponent();bulb->SetWorldLocation(p);
    };
    Light(V(-26,-62,77),3.4,Col(1,.88f,.72f),9,true);
    Light(V(-47,47,52),1.26,Col(.79f,.9f,1),21,false);
    Light(V(20,35,57),1.9,Col(1,.91f,.76f),15,true);
}

