#pragma once
#include "CupMode.h"
#include "Misc/FileHelper.h"

namespace Cup {
struct FReturn {
    bool Enabled=false;
    double Fraction=0;
    FVector Translation=FVector::ZeroVector;
    FVector Target=FVector::ZeroVector;
    void Save(const FString& dir,int out,int src)const{
        FString file=dir/TEXT("dock.csv");
        FString row;
        if(out==0)row=TEXT("frame,source_frame,eligible,weight,dx_mm,dy_mm,target_x_cm,target_y_cm\n");
        row+=FString::Printf(TEXT("%d,%d,%d,%.9f,%.8f,%.8f,%.8f,%.8f\n"),out,src,int(Enabled),
           Fraction,Translation.X*10.,Translation.Y*10.,Target.X,Target.Y);
        bool ok=FFileHelper::SaveStringToFile(row,*file,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,
            &IFileManager::Get(),FILEWRITE_Append);
        check(ok);
    }
};
// Apply the scene's original-position rule only to a small, stable set-down.
// The take, individual hand joints, lift height and direct replay are left untouched.
inline FReturn AtHome(const TArray<FCupMotion>& track,FVector base,const FTransform& anchor,
                      int frame,int apex,int land,int release){
    FReturn out;
    out.Target=base+track[0].Delta.GetLocation();
    if(apex<0||apex+5>=land||land>=release||release>=track.Num()||
       track[apex].Phase!=2||track[land].Phase!=2||track[0].Valid==0||
       track[land].Valid==0||track[release].Valid==0)return out;
    const FVector landing=(track[land].Delta*anchor).GetLocation();
    const FVector delta=out.Target-landing;
    // A displacement outside a 1 cm radius or onto a different surface is intentional/ambiguous.
    if(delta.Size2D()>1.0||FMath::Abs(delta.Z)>.2)return out;
    for(int i=land;i<track.Num();i++){
        const FVector p=(track[i].Delta*anchor).GetLocation();
        if((p-landing).Size()>.1||(p-out.Target).Size2D()>1.)return out;
    }
    out.Enabled=true;
    const double t=FMath::Clamp(double(frame-apex)/(land-apex),0.,1.);
    out.Fraction=t*t*t*(10.+t*(6.*t-15.));
    const FVector end=(frame<land)?landing:(track[frame].Delta*anchor).GetLocation();
    out.Translation=(out.Target-end)*out.Fraction;
    out.Translation.Z=0;
    return out;
}
}
