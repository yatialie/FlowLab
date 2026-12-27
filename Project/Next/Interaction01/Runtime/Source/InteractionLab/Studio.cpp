#include "InteractionMode.h"
#include "Components/PointLightComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Serialization/MemoryReader.h"

namespace InteractionStudio {
using V=FVector;
const V X(1,0,0),Y(0,1,0),Z(0,0,1);

struct FSurface {
    TArray<V> Positions,Normals;
    TArray<int32> Indices;
    TArray<FVector2D> UV;
    TArray<FProcMeshTangent> Tangents;

    void Add(V v,V normal) {
        Positions.Add(v); Normals.Add(normal); UV.Emplace(0.,0.);
        Tangents.Emplace(normal.Cross(FMath::Abs(normal.Z)>.95?Y:Z).GetSafeNormal(),false);
    }
    void Quad(int a,int b,int c,int d) { Indices.Append({a,b,c,a,c,d}); }
    void Face(V center,V width,V height) {
        int j=Positions.Num();
        V n=height.Cross(width).GetSafeNormal();
        Add(center-(width+height)*.5,n); Add(center+(width-height)*.5,n);
        Add(center+(width+height)*.5,n); Add(center+(height-width)*.5,n);
        Quad(j,j+1,j+2,j+3);
    }
    void Box(V half) {
        // Sub-millimetre edge highlights. The extreme points stay exactly at the specified half extents.
        double radius=FMath::Min(.075,half.GetMin()*.035);
        V core=half-V(radius);
        auto plane=[&](V normal,V u,V v) {
            int start=Positions.Num();
            for (int row=0;row<6;row++) for (int col=0;col<6;col++) {
                auto coord=[&](V dir,int index) {
                    double h=FMath::Abs(half.Dot(dir));
                    return (index<3?-1.:1.)*(h-FMath::Min(index,5-index)*radius*.5);
                };
                V pos=normal*half+u*coord(u,col)+v*coord(v,row);
                V anchor=pos.ComponentMax(-core).ComponentMin(core);
                V n=(pos-anchor).GetSafeNormal();
                Add(anchor+n*radius,n);
                int k=start+row*6+col;
                if (row && col) Quad(k-7,k-6,k,k-1);
            }
        };
        plane(Z,X,-Y); plane(-Z,X,Y);
        plane(X,-Y,Z); plane(-X,Y,Z);
        plane(Y,X,Z); plane(-Y,-X,Z);
    }
    void Cylinder(V h) {
        constexpr int count=96;
        const double radius=FMath::Min(.065,h.GetMin()*.035);
        for (int layer=0;layer<8;layer++) {
            double sign=layer<4?-1.:1.;
            double elevation=(layer<4?3-layer:layer-4)*UE_DOUBLE_PI/6.;
            for (int i=0;i<count;i++) {
                double angle=2.*UE_DOUBLE_PI*i/count;
                double x=FMath::Cos(angle),y=FMath::Sin(angle);
                V side=V(x/h.X,y/h.Y,0).GetSafeNormal();
                V n=side*FMath::Cos(elevation)+Z*sign*FMath::Sin(elevation);
                V p(x*(h.X-radius),y*(h.Y-radius),sign*(h.Z-radius));
                Add(p+n*radius,n);
                if (layer>0) {
                    int a=(layer-1)*count+i,b=(layer-1)*count+(i+1)%count;
                    Quad(a,a+count,b+count,b);
                }
            }
        }
        for (int i=2;i<count;i++) {
            int t=7*count;
            Indices.Append({0,i-1,i,t,t+i,t+i-1});
        }
    }
    void Signs(V h,bool round) {
        // A single bar on local +Z, twin bars on -Z, a short axial tick on +X.
        // Standalone display details only. They do not affect support, hand poses or framing.
        double skin=FMath::Min(.004,h.GetMin()*.002);
        Face(V(.67*h.X,0,h.Z+skin),.56*h.Y*Y,.063*h.X*X);
        for (double a:{.58,.69})
            Face(V(a*h.X,0,-h.Z-skin),-.56*h.Y*Y,.048*h.X*X);
        if (!round) {
            Face(V(h.X+skin,0,.34*h.Z),-.10*h.Y*Y,.71*h.Z*Z);
        } else {
            for (int i=-1;i<=1;i++) {
                double angle=i*2.*UE_DOUBLE_PI/96.;
                V edge((h.X+skin)*FMath::Cos(angle),(h.Y+skin)*FMath::Sin(angle),0);
                V n=V(FMath::Cos(angle)/h.X,FMath::Sin(angle)/h.Y,0).GetSafeNormal();
                Add(edge-.015*h.Z*Z,n); Add(edge+.695*h.Z*Z,n);
                int k=Positions.Num()-1;
                if (i>-1) Quad(k-3,k-2,k,k-1);
            }
        }
    }
    bool DisplayMesh(const FString& path,V size) {
        // Only the launcher's bounded, normalized triangle stream enters the engine.
        // An OBJ appearance never changes the solved proxy, contact, framing or support.
        TArray<uint8> bytes;
        const int64 length=IFileManager::Get().FileSize(*path);
        if (length<12 || length>12+12*(80000+120000) ||
            !FFileHelper::LoadFileToArray(bytes,*path) || bytes.Num()!=length) return false;
        FMemoryReader in(bytes);
        uint32 magic=0,n=0,m=0;
        in<<magic<<n<<m;
        if (magic!=0x314D4C46 || n<4 || n>80000 || m<4 || m>120000 ||
            length!=12+12*int64(n+m)) return false;
        TArray<V> coords; coords.Reserve(n);
        FBox extent(ForceInit);
        for (uint32 j=0;j<n;j++) {
            float x,y,z; in<<x<<y<<z;
            V p(x,y,z);
            if (p.ContainsNaN() || p.GetAbsMax()>.50001) return false;
            extent+=p;
            coords.Add(p*size);
        }
        if (!extent.Min.Equals(V(-.5),1e-5) || !extent.Max.Equals(V(.5),1e-5)) return false;
        for (uint32 j=0;j<m;j++) {
            uint32 a,b,c; in<<a<<b<<c;
            if (a>=n || b>=n || c>=n || a==b || b==c || c==a) return false;
            const V p=coords[a],q=coords[b],r=coords[c];
            V normal=(r-p).Cross(q-p).GetSafeNormal(1.e-24);
            if (normal.IsNearlyZero()) return false;
            const int k=Positions.Num();
            Add(p,normal); Add(q,normal); Add(r,normal);
            Add(p,-normal); Add(r,-normal); Add(q,-normal);
            Indices.Append({k,k+1,k+2,k+3,k+4,k+5});
        }
        UE_LOG(LogTemp,Display,TEXT("INTERACTION APPEARANCE vertices=%u triangles=%u proxy_only=1"),n,m);
        return !in.IsError();
    }
    void Section(UProceduralMeshComponent* mesh,int index,UMaterialInterface* mat,FColor rgb) {
        mesh->CreateMeshSection(index,Positions,Indices,Normals,UV,TArray<FColor>{},Tangents,false);
        auto* mi=UMaterialInstanceDynamic::Create(mat,mesh);
        mi->SetVectorParameterValue(TEXT("Color"),FLinearColor::FromSRGBColor(rgb));
        mesh->SetMaterial(index,mi);
    }
    UProceduralMeshComponent* Spawn(AActor* owner,UMaterialInterface* mat,const TCHAR* label,FColor rgb) {
        auto* mesh=NewObject<UProceduralMeshComponent>(owner,FName(label));
        owner->AddInstanceComponent(mesh);
        mesh->SetMobility(EComponentMobility::Movable);
        mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        mesh->RegisterComponent();
        Section(mesh,0,mat,rgb);
        return mesh;
    }
};
}

void AInteractionMode::PlanViews() {
    using namespace InteractionStudio;
    struct FCloud { TArray<V> Points; double Padding=0; };
    TArray<FCloud> clouds;
    clouds.SetNum(Take.Samples.Num());
    V across=V::ZeroVector,reach=V::ZeroVector;
    const int wr[2]={Take.Names.IndexOfByKey(FName(TEXT("wrist_L"))),Take.Names.IndexOfByKey(FName(TEXT("wrist_R")))};
    const int mid[2]={Take.Names.IndexOfByKey(FName(TEXT("Middle01_L"))),Take.Names.IndexOfByKey(FName(TEXT("Middle01_R")))};
    TArray<int> side;
    for (auto name:Take.Names) {
        FString bone=name.ToString();
        side.Add(bone.StartsWith(TEXT("arc_")) || bone.StartsWith(TEXT("forearm_")) ? 0 : (bone.EndsWith(TEXT("_L"))?1:2));
    }
    for (int i=0;i<Take.Samples.Num();i++) {
        auto& cloud=clouds[i];
        const auto& row=Take.Samples[i];
        if (row.Visible) {
            for (double x:{-1.,1.}) for (double y:{-1.,1.}) for (double z:{-1.,1.})
                cloud.Points.Add(row.Prop.TransformPosition(Take.Size*V(x,y,z)*.5));
        }
        for (int b=0;b<side.Num();b++)
            if (row.Hands & side[b]) cloud.Points.Add(Take.Global(i,b).GetLocation());
        cloud.Padding=row.Hands?3.:.35;
        for (const V& p:cloud.Points) Workspace+=p;
        if (row.Hands==3)
            across+=(Take.Global(i,wr[1]).GetLocation()-Take.Global(i,wr[0]).GetLocation()).GetSafeNormal2D();
        for (int s=0;s<2;s++) if ((row.Hands & (1<<s)) && mid[s]>=0)
            reach+=(Take.Global(i,mid[s]).GetLocation()-Take.Global(i,wr[s]).GetLocation()).GetSafeNormal2D();
    }
    if (!Workspace.IsValid) Workspace=FBox(V(-10),V(10));
    // Prefer a view separating the active wrists. No source camera or scene coordinates are needed.
    V forward=across.Size()>.1 ? V(across.Y,-across.X,0) : reach;
    BaseYaw=forward.IsNearlyZero()?0.:forward.Rotation().Yaw;
    const FRotator rotation(-26,BaseYaw,0);
    const double tanX=FMath::Tan(FMath::DegreesToRadians(23.))*.87;
    const double tanY=tanX*9./16.;
    const V origin=Workspace.GetCenter();
    TArray<FBox> boxes;
    for (const auto& cloud:clouds) {
        FBox projected(ForceInit);
        for (auto p:cloud.Points) projected+=rotation.UnrotateVector(p-origin);
        if (projected.IsValid) projected=projected.ExpandBy(cloud.Padding);
        boxes.Add(projected);
    }
    // Centre a symmetric time window, then smooth in both directions. Keep every current-frame point in view.
    const int n=clouds.Num(), window=FMath::Max(1,FMath::RoundToInt(Take.Fps*.42));
    const double blend=1-FMath::Exp(-1./(.145*Take.Fps));
    Plans.SetNum(n);
    for (int f=0;f<n;f++) {
        FBox region(ForceInit);
        for (int j=FMath::Max(0,f-window);j<=FMath::Min(n-1,f+window);j++)
            if (boxes[j].IsValid) region+=boxes[j];
        if (!region.IsValid && f>0) { Plans[f]=Plans[f-1]; continue; }
        if (!region.IsValid) region=FBox(V(-10),V(10));
        const V extent=region.GetExtent();
        double range=extent.X+FMath::Max(extent.Y/tanX,extent.Z/tanY);
        Plans[f]={origin+rotation.RotateVector(region.GetCenter()),FMath::Max(12.,range)};
    }
    for (int direction:{1,-1}) for (int i=1;i<n;i++) {
        int f=direction==1?i:n-1-i;
        auto& current=Plans[f]; auto& prior=Plans[f-direction];
        current.Focus=FMath::Lerp(prior.Focus,current.Focus,blend);
        current.Range=FMath::Lerp(prior.Range,current.Range,blend);
    }
    for (int f=0;f<n;f++) {
        auto& p=Plans[f];
        for (auto point:clouds[f].Points) {
            auto local=rotation.UnrotateVector(point-p.Focus);
            double margin=clouds[f].Padding;
            double depth=FMath::Max((FMath::Abs(local.Y)+margin)/tanX,(FMath::Abs(local.Z)+margin)/tanY);
            p.Range=FMath::Max(p.Range,depth-local.X+margin);
        }
    }
}

void AInteractionMode::Arrange() {
    using namespace InteractionStudio;
    auto* mat=LoadObject<UMaterialInterface>(nullptr,TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
    if (!mat) { Stop(TEXT("Missing studio material")); return; }
    FSurface target,room,signs;
    FString displayPath;
    Appearance=FParse::Value(FCommandLine::Get(),TEXT("InteractionMesh="),displayPath);
    if (Appearance) {
        if (!target.DisplayMesh(displayPath,Take.Size)) { Stop(TEXT("Invalid local display mesh")); return; }
    } else if (Take.Cylinder) target.Cylinder(Take.Size*.5);
    else target.Box(Take.Size*.5);
    Prop=target.Spawn(this,mat,TEXT("Target"),Take.Color);
    if (!Appearance) {
        signs.Signs(Take.Size*.5,Take.Cylinder);
        const auto tint=FLinearColor::FromSRGBColor(Take.Color);
        const auto ink=tint.GetLuminance()<.20f?FColor(212,226,221):FColor(43,66,77);
        const auto accent=FMath::Lerp(tint,FLinearColor::FromSRGBColor(ink),.66f);
        signs.Section(Prop,1,mat,accent.ToFColorSRGB());
    }

    const auto center=Workspace.GetCenter();
    double scale=FMath::Max(1.,Workspace.GetExtent().Size()/32.);
    double length=390*scale;
    for (auto& plan:Plans) length=FMath::Max(length,plan.Range*3.);
    // The neutral floor is a backdrop, not an inferred support surface.
    double floorZ=Workspace.Min.Z-8.*scale;
    if (!Take.SupportSource.IsEmpty()) {
        const V n=Take.SupportNormal;
        const V plane=center+n*(Take.SupportOffset-center.Dot(n));
        const V forward=FRotator(0,BaseYaw,0).Vector();
        const FQuat orientation=FRotationMatrix::MakeFromZX(n,forward).ToQuat();
        const double halfDepth=Workspace.GetExtent().Size()+10.*scale;
        const double halfWidth=1.36*halfDepth;
        const double thick=1.05*scale;
        FSurface slab,trim;
        slab.Box(V(halfDepth,halfWidth,thick));
        trim.Box(V(halfDepth-.24*scale,halfWidth-.24*scale,.23*scale));
        auto* top=slab.Spawn(this,mat,TEXT("Support"),FColor(176,165,149));
        auto* edge=trim.Spawn(this,mat,TEXT("SupportEdge"),FColor(86,100,99));
        top->SetWorldTransform(FTransform(orientation,plane-n*thick));
        edge->SetWorldTransform(FTransform(orientation,plane-n*(2*thick+.23*scale)));
        const double lowest=plane.Z-halfDepth*FMath::Abs(orientation.GetAxisX().Z)
            -halfWidth*FMath::Abs(orientation.GetAxisY().Z)-3*thick;
        floorZ=FMath::Min(floorZ,lowest-18*scale);
    }
    V floor(center.X,center.Y,floorZ);
    room.Face(floor,2*length*X,-2*length*Y);
    room.Face(floor+2*length*Z,2*length*X,2*length*Y);
    for (double s:{-1.,1.}) {
        room.Face(floor+length*(Z+s*X),s*2*length*Y,2*length*Z);
        room.Face(floor+length*(Z+s*Y),-s*2*length*X,2*length*Z);
    }
    room.Spawn(this,mat,TEXT("Studio"),FColor(104,123,135))->SetCastShadow(false);
    auto light=[&](V offset,double intensity,FLinearColor tint,double radius,bool shadows) {
        auto* bulb=NewObject<UPointLightComponent>(this);
        AddInstanceComponent(bulb);
        bulb->SetMobility(EComponentMobility::Movable);
        bulb->SetCastShadows(shadows);
        bulb->SetAttenuationRadius(float(380*scale));
        bulb->SetSourceRadius(float(radius*scale));
        bulb->SetSoftSourceRadius(float(.38*radius*scale));
        bulb->SetIntensityUnits(ELightUnits::Candelas);
        bulb->SetLightColor(tint,false);
        bulb->SetIntensity(float(intensity*scale*scale));
        bulb->RegisterComponent();
        bulb->SetWorldLocation(center+FRotator(0,BaseYaw,0).RotateVector(offset)*scale);
    };
    light(V(-44,-56,85),3.30,FLinearColor(1,.90f,.80f),22,true);
    light(V(-64,57,40),1.55,FLinearColor(.74f,.88f,1),29,false);
    light(V(53,36,69),2.00,FLinearColor(.94f,.98f,1),18,true);
}
