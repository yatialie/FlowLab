#pragma once
#include "Day.h"
#include "Camera/PlayerCameraManager.h"
#include "Camera/CameraComponent.h"
#include "Misc/FileHelper.h"
namespace Dawn::S1Probe {
inline bool Player=false;
inline int Count=0;
inline FString Joints;
inline TArray<VF> Skin;
inline TArray<float> Bind;
inline V Cup=O,Wrist=O,Elbow=O;
inline Q CupRot=Q::Identity,WristRot=Q::Identity;
inline FString XYZ(V p){return FString::Printf(TEXT("%.8f,%.8f,%.8f"),p.X,p.Y,p.Z);}
inline FString XYZW(Q q){return FString::Printf(TEXT("%.10f,%.10f,%.10f,%.10f"),q.X,q.Y,q.Z,q.W);}
inline void Object(V p,Q q){Cup=p;CupRot=q;}
inline void Hand(V wrist,Q hand,double size,V elbow,const V* base,const Q* q,const V* move,const TArray<float>& verts,const TArray<V>& points,int first){
    Wrist=wrist;WristRot=hand;Elbow=elbow;
    Count=verts.Num()/14;
    Skin.SetNumUninitialized(Count);
    for(int i=0;i<Count;i++)Skin[i]=VF(points[first+i]);
    if(Bind.IsEmpty())Bind=verts;
    Joints.Empty();
    for(int j=0;j<16;j++){
        V p=wrist+hand.RotateVector((q[j].RotateVector(base[j])+move[j])*size);
        Joints+=TEXT(",")+XYZ(p)+TEXT(",")+XYZW(hand*q[j]);
    }
}
inline void Readback(FDay& d,int Frame,int width,int height){
    const FString output=d.QA.Folder;
    auto write=[&](FString name,const FString& row){
        bool ok=FFileHelper::SaveStringToFile(row,*(output/name),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append);
        check(ok);
    };
    if(!Frame){
        write(TEXT("Pose.csv"),TEXT("frame,time_s,scene,phase,local_s,carry,vertices,cup_x,cup_y,cup_z,cup_qx,cup_qy,cup_qz,cup_qw,wrist_x,wrist_y,wrist_z,wrist_qx,wrist_qy,wrist_qz,wrist_qw,elbow_x,elbow_y,elbow_z,eye_x,eye_y,eye_z,eye_qx,eye_qy,eye_qz,eye_qw\n"));
        write(TEXT("Camera.csv"),TEXT("frame,eye_x,eye_y,eye_z,qx,qy,qz,qw,hfov\n"));
        write(TEXT("Projection.csv"),TEXT("frame,width,height,camera_error_cm,angle_error_deg,hfov_error\n"));
        FString header=TEXT("frame");
        for(int j=0;j<16;j++)for(FString axis:{TEXT("x"),TEXT("y"),TEXT("z"),TEXT("qx"),TEXT("qy"),TEXT("qz"),TEXT("qw")})
            header+=FString::Printf(TEXT(",j%02d_%s"),j,*axis);
        write(TEXT("Hand.csv"),header+TEXT("\n"));
        auto* fp=IFileManager::Get().CreateFileWriter(*(output/TEXT("Bind.f32")));
        check(fp);fp->Serialize(Bind.GetData(),Bind.Num()*4);delete fp;
    }
    d.QA.Check(d.QA.Frame==Frame+1&&Count>0&&Skin.Num()==Count,TEXT("capture clock + right hand mesh"));
    auto& mc=d.PC->PlayerCameraManager->GetCameraCacheView();
    Q q=mc.Rotation.Quaternion();
    auto* lens=d.Pawn->Camera.Get();
    write(TEXT("Camera.csv"),FString::FromInt(Frame)+TEXT(",")+XYZ(mc.Location)+TEXT(",")+XYZW(q)+FString::Printf(TEXT(",%.8f\n"),double(mc.FOV)));
    write(TEXT("Projection.csv"),FString::Printf(TEXT("%d,%d,%d,%.9f,%.9f,%.9f\n"),Frame,width,height,(mc.Location-lens->GetComponentLocation()).Size(),
        FMath::RadiansToDegrees(lens->GetComponentQuat().AngularDistance(q)),double(mc.FOV-lens->FieldOfView)));
    FString meta=FString::Printf(TEXT("%d,%.9f,%d,%d,%.9f,%d,%d,"),Frame,d.P.Clock,d.P.Scene,d.P.Phase,d.P.Local,int(d.P.Carry),Count);
    meta+=XYZ(Cup)+TEXT(",")+XYZW(CupRot)+TEXT(",")+XYZ(Wrist)+TEXT(",")+XYZW(WristRot)+TEXT(",")+XYZ(Elbow);
    meta+=TEXT(",")+XYZ(d.P.Cam.Eye)+TEXT(",")+XYZW(d.P.Cam.Aim.Quaternion());
    write(TEXT("Pose.csv"),meta+TEXT("\n"));
    write(TEXT("Hand.csv"),FString::FromInt(Frame)+Joints+TEXT("\n"));
    if(!FParse::Param(FCommandLine::Get(),TEXT("ObserverB"))){
        auto* fp=IFileManager::Get().CreateFileWriter(*(output/TEXT("HandMesh.f32")),FILEWRITE_Append);
        check(fp);fp->Serialize(Skin.GetData(),Skin.Num()*sizeof(VF));delete fp;
    }
    Count=0;
}
}
