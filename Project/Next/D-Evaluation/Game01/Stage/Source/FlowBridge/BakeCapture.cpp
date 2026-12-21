#include "FlowBridge.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/AnimSequence.h"
#include "Misc/FileHelper.h"
#if WITH_EDITOR
#include "Animation/AnimData/IAnimationDataController.h"
#include "Animation/AnimData/IAnimationDataModel.h"
#include "Animation/AnimData/CurveIdentifier.h"
#include "Curves/RichCurve.h"

namespace FlowBake
{
using V=FVector;
using Q=FQuat;
using T=FTransform;
static V Read(const float* A){ return V(A[0],A[1],A[2]); }
static V Camera(const float* A){ return V(-A[0],A[2],-A[1]); }
static V Body(const float* A){ return V(A[0],A[2],A[1]); }
static Q Swing(V From,V To) {
    if (From.IsNearlyZero() || To.IsNearlyZero()) return Q::Identity;
    return Q::FindBetweenNormals(From.GetSafeNormal(),To.GetSafeNormal());
}
static Q Basis(V Along,V Across) {
    return FRotationMatrix::MakeFromXY(Along.GetSafeNormal(),Across.GetSafeNormal()).ToQuat().GetNormalized();
}
struct FTrack {
    TArray<V> P,S;
    TArray<Q> R;
    void Key(const T& Pose) {
        Q Rot=Pose.GetRotation().GetNormalized();
        if (R.Num() && (R.Last() | Rot)<0.) Rot=Rot * -1.;
        P.Add(Pose.GetTranslation()); R.Add(Rot); S.Add(Pose.GetScale3D());
    }
};
struct FRig {
    const FReferenceSkeleton& Ref;
    TArray<int32> Parent;
    TArray<FString> Names;
    TArray<T> Rest,Local,World;
    TArray<FTrack> Tracks;
    TArray<int32> Src;
    TArray<bool> Half;
    TArray<Q> Corr;
    TArray<int32> Aux;
    TArray<FRichCurveKey> Evidence[2];
    int32 Clipped=0, Seen=0;
    FRig(USkeletalMesh* Mesh) : Ref(Mesh->GetRefSkeleton()) {
        Local=Ref.GetRawRefBonePose();
        for(int32 I=0;I<Local.Num();++I) {
            Parent.Add(Ref.GetRawParentIndex(I));
            Names.Add(Ref.GetBoneName(I).ToString());
            Rest.Add(Parent[I]<0?Local[I]:Local[I]*Rest[Parent[I]]);
        }
        World=Rest; Tracks.SetNum(Names.Num()); Src.Init(-1,Names.Num()); Half.Init(false,Names.Num());
        Corr.Init(Q::Identity,Names.Num()); Aux.Init(-1,Names.Num());
        for (FString Side : {FString(TEXT("_l")),FString(TEXT("_r"))}) {
            Helper(TEXT("ik_hand")+Side,TEXT("hand")+Side);
            Helper(TEXT("ik_foot")+Side,TEXT("foot")+Side);
        }
        Helper(TEXT("ik_hand_gun"),TEXT("hand_r")); Helper(TEXT("center_of_mass"),TEXT("pelvis"));
    }
    int32 Id(const FString& K) const {return Ref.FindRawBoneIndex(FName(*K));}
    V P(int32 I)const{return Rest[I].GetTranslation();}
    void Helper(FString D,FString S) {if (Id(D)>=0) Aux[Id(D)]=Id(S);}
    void SolveWorld(int32 I) {World[I]=Parent[I]<0?Local[I]:Local[I]*World[Parent[I]];}
    void GlobalRotation(int32 I,Q R) {
        Local[I].SetRotation((Parent[I]>=0?World[Parent[I]].GetRotation().Inverse()*R:R).GetNormalized());
        SolveWorld(I);
    }
    void Finish() {
        for(int32 I=0;I<Names.Num();++I) {
            if(Aux[I]>=0) Local[I]=World[Aux[I]].GetRelativeTransform(World[Parent[I]]);
            SolveWorld(I); Tracks[I].Key(Local[I]);
        }
    }
    void SetupBody(const float* J) {
        auto Map=[&](FString Name,int32 Source,bool Split=false){ Src[Id(Name)]=Source; Half[Id(Name)]=Split; };
        Map(TEXT("pelvis"),0);Map(TEXT("spine_01"),3,true);Map(TEXT("spine_02"),3,true);
        Map(TEXT("spine_03"),6);Map(TEXT("spine_04"),9,true);Map(TEXT("spine_05"),9,true);
        Map(TEXT("neck_01"),12,true);Map(TEXT("neck_02"),12,true);Map(TEXT("head"),15);
        auto Joint=[&](int32 I){const float* A=J+3*I;return V(A[0],-A[1],A[2]);};
        for(int32 H=0;H<2;++H) {
            FString S=H?TEXT("_r"):TEXT("_l");
            const TCHAR* Keys[]={TEXT("thigh"),TEXT("calf"),TEXT("foot"),TEXT("ball"),TEXT("clavicle"),TEXT("upperarm"),TEXT("lowerarm"),TEXT("hand")};
            int32 Indices[]={1,4,7,10,13,16,18,20};
            for(int32 K=0;K<8;++K) Map(FString(Keys[K])+S,Indices[K]+H);
            for(int32 K : {0,1,5,6}) {
                int32 I=Id(FString(Keys[K])+S);
                Corr[I]=Swing(P(Id(FString(Keys[K+1])+S))-P(I),Joint(Indices[K+1]+H)-Joint(Indices[K]+H));
            }
            int32 W=Id(TEXT("hand")+S);
            const int32 D=22+H*15;
            Corr[W]=Basis(Joint(D+3)-Joint(20+H),Joint(D)-Joint(D+6)) *
                Basis(P(Id(TEXT("middle_01")+S))-P(W),P(Id(TEXT("index_01")+S))-P(Id(TEXT("pinky_01")+S))).Inverse();
            const TCHAR* Digits[]={TEXT("index"),TEXT("middle"),TEXT("pinky"),TEXT("ring"),TEXT("thumb")};
            for(int32 F=0;F<5;++F) {
                Q Adjust=Corr[W];
                for(int32 K=0;K<3;++K) {
                    const FString Name=FString::Printf(TEXT("%s_0%d%s"),Digits[F],K+1,*S);
                    int32 I=Id(Name),Index=D+3*F+K;
                    Map(Name,Index);
                    if(K<2) {
                        const int32 Child=Id(FString::Printf(TEXT("%s_0%d%s"),Digits[F],K+2,*S));
                        Adjust=Swing(Corr[W].RotateVector(P(Child)-P(I)),Joint(Index+1)-Joint(Index))*Corr[W];
                    }
                    Corr[I]=Adjust;
                }
            }
        }
    }
    void BodyFrame(const float* A,const V& Start) {
        Local=Ref.GetRawRefBonePose();
        TArray<Q> D;D.Init(Q::Identity,Names.Num());
        for(int32 I=0;I<Names.Num();++I) {
            if(Parent[I]>=0)D[I]=D[Parent[I]];
            if(Src[I]<0) {SolveWorld(I);continue;}
            // SMPL-H uses right-handed X,Y-up,Z-forward. The target has Y forward, Z up.
            V Axis=-Body(A+3+3*Src[I]);
            double Angle=Axis.Length()*(Half[I]?.5:1.);
            Q Turn=Angle<1.e-8?Q::Identity:Q(Axis.GetSafeNormal(),Angle);
            D[I]=(D[I]*Turn).GetNormalized();
            if(Src[I]==0)Local[I].AddToTranslation((Body(A)-Start)*100.);
            GlobalRotation(I,D[I]*Corr[I]*Rest[I].GetRotation());
        }
        Finish();
    }
    void SetGround() {
        int32 Hips=Id(TEXT("pelvis"));
        TArray<double> Foot;
        for(int32 N=0;N<Tracks[Hips].P.Num();++N) {
            for(int32 I=0;I<Names.Num();++I) {
                Local[I]=T(Tracks[I].R[N],Tracks[I].P[N],Tracks[I].S[N]); SolveWorld(I);
            }
            double Z=MAX_dbl;
            for(FString K:{FString(TEXT("foot_l")),FString(TEXT("foot_r")),FString(TEXT("ball_l")),FString(TEXT("ball_r"))}) {
                int32 B=Id(K); Z=FMath::Min(Z,World[B].GetLocation().Z-P(B).Z);
            }
            Foot.Add(Z);
        }
        TArray<double> Sorted=Foot; Sorted.Sort();
        const double Ground=Sorted[FMath::FloorToInt(.15*(Foot.Num()-1))];
        for(int32 N=0;N<Foot.Num();++N) {
            const double Extra=FMath::Max(0.,Foot[N]-Ground);
            const double Shift=-FMath::Min(Foot[N],Ground)-Extra*FMath::Exp(-Extra*Extra/35.);
            for(int32 I=0;I<Names.Num();++I)
                if(I==Hips || (Aux[I]>=0 && Aux[Parent[I]]<0)) Tracks[I].P[N].Z+=Shift;
        }
    }
    void HandsFrame(const float* A,float Time) {
        Local=Ref.GetRawRefBonePose();World=Rest;
        const V Eye(0.,12.,160.);
        for(int32 H=0;H<2;++H) {
            const float* U=A+H*68;
            FRichCurveKey Sample(Time,U[0]);Sample.InterpMode=RCIM_Constant;Evidence[H].Add(Sample);
            if(U[0]<.5f)continue; // No output: bind channels, invisible in first person.
            ++Seen;
            const FString S=H?TEXT("_r"):TEXT("_l");
            auto B=[&](const TCHAR* Tag){return Id(FString(Tag)+S);};
            V G[21];for(int32 J=0;J<21;++J)G[J]=Eye+Camera(U+1+3*J);
            const int32 W=B(TEXT("hand")), Upper=B(TEXT("upperarm")), Lower=B(TEXT("lowerarm"));
            const Q Palm=Basis((G[9]+G[13])*.5-G[0],G[5]-G[17]) *
                Basis((P(B(TEXT("middle_01")))+P(B(TEXT("ring_01"))))*.5-P(W),P(B(TEXT("index_01")))-P(B(TEXT("pinky_01")))).Inverse();
            // Keep angular hand size when the mannequin's digits are longer or
            // shorter than the camera rig. Measure fixed joint-chain lengths,
            // independent of flexion. Only slide the wrist along its camera ray.
            const TCHAR* Digits[]={TEXT("thumb"),TEXT("index"),TEXT("middle"),TEXT("ring"),TEXT("pinky")};
            double TargetLength=0.,SourceLength=0.;
            for(int32 F=1;F<5;++F) {
                V Last=P(W),SamplePoint=G[0];
                for(int32 K=0;K<3;++K) {
                    V Next=P(Id(FString::Printf(TEXT("%s_0%d%s"),Digits[F],K+1,*S)));
                    V NextPoint=G[1+4*F+K];
                    TargetLength+=(Next-Last).Length();SourceLength+=(NextPoint-SamplePoint).Length();
                    Last=Next;SamplePoint=NextPoint;
                }
            }
            // Two-bone IK keeps Manny's arm lengths. The source forearm gives the pole.
            const V Shoulder=P(Upper);
            const double L1=(P(Lower)-Shoulder).Length(), L2=(P(W)-P(Lower)).Length();
            const V RayDir=(G[0]-Eye).GetSafeNormal();
            const double Along=(Shoulder-Eye)|RayDir;
            const double Limit=Along+FMath::Sqrt(FMath::Max(0.,FMath::Square(L1+L2-.02)-(Shoulder-Eye).SizeSquared()+Along*Along));
            const double Desired=(G[0]-Eye).Length()*TargetLength/FMath::Max(.01,SourceLength);
            const double Depth=FMath::Min(Desired,Limit);
            const V Goal=Eye+RayDir*Depth;
            const V Dir=(Goal-Shoulder).GetSafeNormal();
            const double Distance=(Goal-Shoulder).Length();
            const double D=FMath::Clamp(Distance,FMath::Abs(L1-L2)+.02,L1+L2-.02);
            if(Desired>Limit+.01||FMath::Abs(Distance-D)>.01)++Clipped;
            V Pole=Q(U[64],U[65],U[66],U[67]).GetNormalized().RotateVector(V::RightVector);
            Pole=V(-Pole.X,-Pole.Y,Pole.Z);
            Pole+=V(H?-.27:.27,-.24,-.45);
            Pole=V::VectorPlaneProject(Pole,Dir).GetSafeNormal();
            if(Pole.IsNearlyZero())Pole=V::VectorPlaneProject(V::DownVector,Dir).GetSafeNormal();
            double X=(L1*L1+D*D-L2*L2)/(2.*D);
            V Elbow=Shoulder+Dir*X+Pole*FMath::Sqrt(FMath::Max(0.,L1*L1-X*X));
            const V Wrist=Shoulder+Dir*D;
            Q ArmDelta=Swing(P(Lower)-Shoulder,Elbow-Shoulder);
            GlobalRotation(Upper,ArmDelta*Rest[Upper].GetRotation());
            Q ForeDelta=Swing(Palm.RotateVector(P(W)-P(Lower)),Wrist-Elbow)*Palm;
            GlobalRotation(Lower,ForeDelta*Rest[Lower].GetRotation());
            GlobalRotation(W,Palm*Rest[W].GetRotation());
            for(int32 F=0;F<5;++F) {
                if(F>0) SolveWorld(Id(FString(Digits[F])+TEXT("_metacarpal")+S));
                Q Delta=Palm;
                for(int32 K=0;K<3;++K) {
                    int32 I=Id(FString::Printf(TEXT("%s_0%d%s"),Digits[F],K+1,*S));
                    V Ray=K<2 ? P(Id(FString::Printf(TEXT("%s_0%d%s"),Digits[F],K+2,*S)))-P(I) :
                        Rest[I].GetRotation().RotateVector(V(H?-1.:1.,0,0));
                    const int32 J=1+4*F+K;
                    Delta=(Swing(Delta.RotateVector(Ray),G[J+1]-G[J])*Delta).GetNormalized();
                    GlobalRotation(I,Delta*Rest[I].GetRotation());
                }
            }
        }
        Finish();
    }
};
}
#endif

bool UFlowBakeLibrary::BakeCapture(UAnimSequence* Output,USkeletalMesh* Target,const FString& CaptureFile)
{
#if WITH_EDITOR
    using namespace FlowBake;
    if(!Output||!Target||Output->GetSkeleton()!=Target->GetSkeleton())return false;
    TArray<uint8> Bytes;
    if(!FFileHelper::LoadFileToArray(Bytes,*CaptureFile)||Bytes.Num()<20)return false;
    const int32* Header=reinterpret_cast<const int32*>(Bytes.GetData());
    const int32 Kind=Header[1],Count=Header[2],Num=Header[3],Den=Header[4];
    if(Header[0]!=0x324c4646 || (Kind!=1&&Kind!=2) || Count<2 || Num<=0 || Den<=0 || Num>240LL*Den)return false;
    const int32 Stride=Kind==1?136:159,Prefix=Kind==1?0:156;
    if(Bytes.Num()!=20+4LL*(Prefix+int64(Stride)*Count))return false;
    const float* A=reinterpret_cast<const float*>(Bytes.GetData()+20);
    for(int32 J=0;J<(Bytes.Num()-20)/4;++J)if(!FMath::IsFinite(A[J]))return false;
    FRig Rig(Target);
    if(Rig.Id(TEXT("middle_metacarpal_l"))<0||Rig.Id(TEXT("spine_05"))<0)return false;
    if(Kind==2) Rig.SetupBody(A);
    A+=Prefix;
    const FFrameRate Rate(Num,Den);
    for(int32 N=0;N<Count;++N) {
        if(Kind==1)Rig.HandsFrame(A+N*Stride,float(Rate.AsSeconds(N)));
        else Rig.BodyFrame(A+N*Stride,Body(A));
    }
    if(Kind==2)Rig.SetGround();
    else if(!Rig.Seen)return false;
    IAnimationDataController& C=Output->GetController();
    C.OpenBracket(FText::FromString(TEXT("FlowLab retarget")),false);
    C.RemoveAllBoneTracks(false);
    C.SetFrameRate(Rate,false);
    C.SetNumberOfFrames(FFrameNumber(Count-1),false);
    bool Ok=true;
    for(int32 I=0;I<Rig.Names.Num();++I) {
        const FName Name(*Rig.Names[I]); const FTrack& K=Rig.Tracks[I];
        if(!C.AddBoneCurve(Name,false)||!C.SetBoneTrackKeys(Name,K.P,K.R,K.S,false)) {
            UE_LOG(LogTemp,Error,TEXT("FlowBridge failed bone %s"),*Rig.Names[I]);Ok=false;
        }
    }
    if(Kind==1)for(int32 H=0;H<2;++H) {
        const FAnimationCurveIdentifier Curve(FName(H?TEXT("FlowHand_R"):TEXT("FlowHand_L")),ERawCurveTrackTypes::RCT_Float);
        Ok=C.AddCurve(Curve,4,false)&&C.SetCurveKeys(Curve,Rig.Evidence[H],false)&&Ok;
    }
    C.NotifyPopulated(); C.CloseBracket(false);
    Output->MarkPackageDirty();
    UE_LOG(LogTemp,Display,TEXT("FLOWBAKE keys=%d bones=%d tracked=%d reach_clamped=%d"),
        Output->GetDataModel()->GetNumberOfKeys(),Rig.Names.Num(),Rig.Seen,Rig.Clipped);
    return Ok && Output->GetDataModel()->GetNumberOfKeys()==Count;
#else
    return false;
#endif
}
