"""Passive hooks in isolated copy only. Primary camera and acting logic stay unchanged."""
hooks='Source/YMHS/Morning/'
save(hooks+'S1Probe.h',(here.parent/'Source'/'S1Probe.h').read_text('utf8'))
def patch(name,old,new):
    path=hooks+name
    t=(source/path).read_text('utf-8-sig')
    assert t.count(old)==1,(name,old,t.count(old))
    if name!='MorningGame.cpp':
        t=t.replace('namespace Dawn {','#include "S1Probe.h"\nnamespace Dawn {',1)
    save(path,t.replace(old,new))
patch('MorningGame.cpp','    Super::DrawHUD();','    Super::DrawHUD();\n    if(FParse::Param(FCommandLine::Get(),TEXT("CleanPair")))return;')
a='    for(int side=0;side<2;side++)if(both&(1<<side))Arms(Player,M,b,side,0);'
patch('Continuity.cpp',a,'    S1Probe::Player=true;\n'+a+'\n    S1Probe::Player=false;')
a='    Indices(g,*part,base,flip);\n}\nvoid ShoeMesh'
patch('Appearance.cpp',a,'    if(S1Probe::Player&&side==1)S1Probe::Hand(h.Wrist,h.A,size,elbow,m.Joints,q,move,verts,g.P,base);\n'+a)
a='    obj.Cup(cup,cupRot,0,false,'
patch('DormCast.cpp',a,'    S1Probe::Object(cup,cupRot);\n'+a)
a='        if(DT>0){Scene.Light(*this);Perform();}'
patch('MorningFlow.cpp',a,a+'''
        if(QA.Record&&FParse::Param(FCommandLine::Get(),TEXT("ObserverC"))){
            const V s1eye=Dorm(-174,-119,143),s1look=Dorm(-150,-184,129);
            Pawn->Camera->SetWorldLocationAndRotation(s1eye,(s1look-s1eye).Rotation());
            Pawn->Camera->SetFieldOfView(56);
        }else if(QA.Record&&FParse::Param(FCommandLine::Get(),TEXT("ObserverB"))){
            const V s1eye=Dorm(-103,-210,148),s1look=Dorm(-164,-182,128);
            Pawn->Camera->SetWorldLocationAndRotation(s1eye,(s1look-s1eye).Rotation());
            Pawn->Camera->SetFieldOfView(59);
        }''')
a='.AddLambda([this](int32 w,int32 h,const TArray<FColor>& data){'
patch('ReviewMorning.cpp',a,a.replace('[this]','[this,&d]')+'\n            S1Probe::Readback(d,NumImages,w,h);')

