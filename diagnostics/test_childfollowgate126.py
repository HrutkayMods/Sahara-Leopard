"""Offline PPC32 execution model for Sahara 1.26. Run with Python 3.
The default models the MIG wrapper and executes the 1.26 PPC checks. With a local verified s36
image, --baseline also executes its guarded handler and worker marker check.
Readback tests use a temporary mock volume. No attached test disk is needed.
"""
import copy, unittest, sys, hashlib, zipfile
import plan_71 as p
import prepare_childfollowgate126 as prep
U=lambda x:x&0xffffffff
def signed(x,n=32):
    sign=1<<(n-1)
    return (x&(sign-1))-(x&sign)
TIMEOUT=0x10004003
CODE,L,SITES=p.generate()
REAL=None

# Independent oracle for each failure and the number of status calls
# allowed before the handler must stop. Never derive IDs from the plan.
IDS=(0x5339,0x533b,0x533c)
STEPS=((0,0),(1,0),(2,0),(2,1),(3,1),(3,2),(3,3))
DEPTHS=[0,1,2,1,2,1,0]
PHASES=('initial','one','two','left','refill','last','end')
ATTR_FAULTS=('attributes',)+tuple('attr_'+name for name in PHASES[1:])
COUNT_FAULTS=('untouched',)+tuple('no_count_'+name for name in PHASES[1:])
WIDTH_FAULTS=('short_status',)+tuple('width_'+name for name in PHASES[1:])
EXPECT={}
def expect(rc,queries,faults):
    for fault in faults.split():
        assert fault not in EXPECT
        EXPECT[fault]=(rc,queries)
expect(-303,0,'bad_slot null_slot reroute')
expect(-36,0,'query')
expect(-37,0,'members empty unset huge')
expect(-38,0,'wrong_member null_member dead_member no_array low unaligned')
expect(-40,1,'long_status')
expect(-41,1,'pending full')
expect(-42,7,'release')
for index in range(7):
    expect(-39,index+1,ATTR_FAULTS[index])
    expect(-40,index+1,WIDTH_FAULTS[index])
    expect((-41 if index==0 else -47 if index==6 else -44),index+1,COUNT_FAULTS[index])
for suffix,at_send,at_receive in (('',1,3),('2',2,5),('3',4,6)):
    for name in ('token_fail','token_timeout'):expect(-43,at_send,name+suffix)
    for name in ('no_enqueue','double'):expect(-44,at_send+1,name+suffix)
    for name in ('token_loss','receive_error'):expect(-45,at_receive,name+suffix)
    for name in ('bad_bits','bad_length','bad_remote','bad_local','bad_id','partial','no_write'):
        expect(-46,at_receive,name+suffix)
expect(-44,4,'early_drain retained')
expect(-44,6,'early_drain2 retained2')
expect(-46,3,'reverse stale')
expect(-46,5,'duplicate overtake replace_waiting stale_refill')
expect(-46,6,'repeat_waiting repeat_first')
expect(-47,7,'remains')

# Check every single-bit deviation from the required Mach timeout.
PROBE_CODES={'late_token':0,'late_unknown':0,'late_no_write':0,
             'other_error':0x10004002,'send_timeout':0x10000004,
             'all_ones':0xffffffff,'low_bits':0x4003}
PROBE_CODES.update({'timeout_bit_%d'%bit:0x10004003^(1<<bit) for bit in range(32)})
def machine(fault,child,reverse=False,recycle=False,trace=None):
    # Independently chosen names in each task. Receive port 0x347 maps to
    # index 3. Its name in the child is 811. Two reply names are modeled.
    r=[0]*32
    r[1]=0x40000
    mem={0x22ab4:0x347,0x22aac:19,0x22ad4:0x70000,0x22ad8:16,0x7000c:p.HANDLER,
         0x223c4:0x80000,0x80000:0,0x80004:1,0x22ff0:0x5341,0x22ff4:0x5342}
    if fault in ('endpoint','dead','equal'):mem[0x22ab4]={'endpoint':0,'dead':U(-1),'equal':19}[fault]
    if fault=='table':mem[0x22ad4]=0
    if fault=='short':mem[0x22ad8]=15
    if fault=='handler':mem[0x7000c]+=4
    if fault=='worker':mem[0x22ff4]=0
    parent=dict(reg=r,mem=mem,pc=p.START,lr=0x7ba0,cr=[False]*32,ports=[],status=None,ctr=0)
    tasks=[parent];req=None;rep=None;polls=0;calls=0;inherited=False
    sent=received=delivered=answers=0
    right=None
    request_checked=reply_checked=False
    probe_result=None
    members=[]
    measured=[]
    pair_ids=[]
    queue_trace=[]
    delivery=[]
    rejoin=[]
    repeat=[]
    repeat_ids=[]
    repeat_depths=[]
    restored=[]
    reconfirmed=[]
    pending_member=[]
    pre_detach=[]
    post_detach=[]
    isolation_members=[]
    pre_receive=[]
    post_depths=[]
    confirm=[]
    queued=[]
    samples=[]
    direct=[]
    isolation=None
    detaches=rechecks=0
    queries=0
    active=True
    mem.update({0x22ab0:37,0x223d4:0x81000,0x81000:310,0x22434:0x1f44})
    if fault=='bad_slot':mem[0x22434]=0x1e94
    if fault=='null_slot':mem[0x22434]=0
    mem[0x22ab0]={'bad_set':0,'dead_set':U(-1),'request_set':19,'request_port':0x347,
                  'reply_set':201,'task_set':310}.get(fault,37)
    member_name=0xff000347 if recycle else 0x447
    array=0x90000 if not recycle else 0xf0800000
    allocated=moved=attrs=released=0
    # The demand port is distinct from the client request and reply queues.
    demand=[]
    observed=[]
    sends=receives=0
    read_ids=[]
    expected,want=EXPECT.get(fault,(0,7))
    base=r[1]-2304
    def corrupt(words,group):
        if group in ('out','req','rep') and not active:return words
        if fault==group+'_stale':words[5]-=1
        if fault==group+'_ahead':words[5]+=1
        if fault.startswith(group+':'):words[int(fault.split(':')[1])]^=1
        return words
    def store(ptr,words):
        for j,x in enumerate(words):m[ptr+j*4]=x
    for cycle in range(5000):
        for t in (tasks[::-1] if reverse else tasks[:]):
            if t['status'] is not None:continue
            main=t is parent
            r,m,cr=t['reg'],t['mem'],t['cr']
            for step in range(500):
                pc=t['pc']
                if pc==p.SIGNAL:
                    assert main and r[3:5]==[20,0]
                    r[0]=0;r[2:13]=[0xdead]*11
                    r[3]=U(-1) if fault=='signal' else 1
                    t['pc']=t['lr'];continue
                def returned(value):
                    # Clobber volatile GPRs and CR fields across Mach calls.
                    r[0]=0xdead;r[2:13]=[0xdead]*11;r[3]=value
                    cr[:8]=[True]*8;cr[20:]=[True]*12
                    t['pc']=t['lr']
                if pc==p.ALLOCATE:
                    assert main and len(tasks)==1 and inherited and not allocated
                    assert r[3:6]==[310,1,base+100] and m[r[5]]==0
                    allocated+=1
                    if fault!='no_name':
                        m[r[5]]={'dead_port':U(-1),'zero_port':0,'alias_set':37,'alias_req':0x347,
                                 'alias_recv':19,'alias_reply':201,'alias_task':310}.get(fault,member_name)
                    returned(5 if fault=='allocate' else 0);continue
                if pc in (p.QUERY,p.RELEASE) and rechecks==4 and repeat_depths==[1,0,0]:
                    assert main and tasks[1]['status']==0 and not request_checked
                    assert confirm==['query','release'] and restored==['move','query','release']
                    assert detaches==2 and samples==[1,1,1,0,0]
                    assert len(demand)==int(pc==p.RELEASE and fault=='post_during_query')
                    assert r[1]==base and r[16:22]==[37,member_name,0x5348,0x5348,7,0]
                    assert repeat==['send','receive','timeout'] and repeat_ids==[0x5348]
                    assert m[base+108]==0 and measured==[2,1,0]
                    assert m[base+1168]==0 and m[base+120]==10
                    if pc==p.QUERY:
                        assert not reconfirmed and t['lr']==0x1558c and members==[member_name]
                        assert r[3:7]==[310,37,base+112,base+116]
                        assert m[base+112]==0 and m[base+116]==U(-1)
                        assert again not in m and out not in m
                        reconfirmed.append('query')
                        if fault=='post_during_query':demand.append([20,24,member_name,0,0,0x5348])
                        if fault=='rc_extra':members.append(0x997)
                        if fault=='rc_other':members[:]=[0x997]
                        if fault=='rc_detach':members[:]=[]
                        if fault!='rc_unwritten':m[r[6]]=RC_COUNTS.get(fault,len(members))
                        fresh={'rc_reuse':again,'rc_prior':out}.get(fault,0xe400a000 if recycle else 0x98000)
                        assert fresh not in m
                        if members and fault!='rc_no_ptr':
                            m[r[5]]={'rc_low':4092,'rc_null':0,'rc_odd':fresh+1,
                                     'rc_half':fresh+2,'rc_bad':U(-1)}.get(fault,fresh)
                            m[fresh]=RC_NAMES.get(fault,members[0])
                        returned({'rc_query':15,'rc_qhigh':0x80000000,'rc_qmax':U(-1)}.get(fault,0))
                    else:
                        assert reconfirmed==['query'] and t['lr']==0x156d0
                        assert r[3:6]==[310,fresh,4] and m[base+112]==fresh
                        assert members==[member_name] and m[base+116]==1 and m[fresh]==member_name
                        reconfirmed.append('release')
                        if fault=='post_during_release':demand.append([20,24,member_name,0,0,0x5348])
                        rc={'rc_release':5,'rc_rhigh':U(-1)}.get(fault,0)
                        if not rc:del m[fresh]
                        returned(rc)
                    continue
                if pc in (p.MOVE,p.QUERY,p.RELEASE) and rechecks==4:
                    # Only after the last empty-set check. Reuse the first
                    # rejoin code, but require a separate move and fresh list.
                    assert main and tasks[1]['status']==0 and not request_checked
                    assert confirm==['query','release'] and rejoin==['move','query','release']
                    assert detaches==2 and samples==[1,1,1,0,0] and not demand
                    assert r[1]==base and r[16:19]==[37,member_name,0x5343] and r[20:22]==[4,0]
                    assert queued==['send','detach','query','isolate','receive','timeout']
                    assert m[base+108]==0 and measured==[2,1,0]
                    if pc==p.MOVE:
                        assert not restored and not members and out not in m
                        assert t['lr']==0x15564 and r[3:6]==[310,member_name,37]
                        restored.append('move')
                        if fault not in ('again_move','again_noop'):members.append(member_name)
                        returned({'again_move':12,'again_after':5,'again_high':U(-1)}.get(fault,0))
                    elif pc==p.QUERY:
                        assert restored==['move'] and t['lr']==0x1558c
                        assert r[3:7]==[310,37,base+112,base+116]
                        assert m[base+112]==0 and m[base+116]==U(-1)
                        restored.append('query')
                        if fault=='again_extra':members.append(0x997)
                        if fault=='again_other':members[:]=[0x997]
                        if fault!='again_unwritten':m[r[6]]=AGAIN_COUNTS.get(fault,len(members))
                        again={'again_reuse':out,'again_first':prior_array}.get(fault,0xe3009000 if recycle else 0x97000)
                        assert again not in m
                        if members and fault!='again_no_ptr':
                            m[r[5]]={'again_low':4092,'again_null':0,'again_odd':again+1,
                                     'again_half':again+2,'again_bad':U(-1)}.get(fault,again)
                            m[again]=AGAIN_NAMES.get(fault,members[0])
                        returned({'again_query':15,'again_qhigh':0x80000000,'again_qmax':U(-1)}.get(fault,0))
                    else:
                        assert restored==['move','query'] and t['lr']==0x156d0
                        assert r[3:6]==[310,again,4] and m[base+112]==again
                        assert members==[member_name] and m[base+116]==1 and m[again]==member_name
                        restored.append('release')
                        rc={'again_release':5,'again_rhigh':U(-1)}.get(fault,0)
                        if not rc:del m[again]
                        returned(rc)
                    continue
                if pc in (p.QUERY,p.RELEASE) and rechecks==1 and queued==['send']:
                    # Sample the original set after checking the queued token.
                    assert main and tasks[1]['status']==0 and not request_checked
                    assert confirm==['query','release'] and detaches==1
                    assert r[1]==base and r[16:19]==[37,member_name,0x5343] and r[20:22]==[9,1]
                    expected_len=1
                    if pc==p.RELEASE:
                        if fault=='pd_query_loss':expected_len=0
                        if fault=='pd_query_double':expected_len=2
                    assert samples==[1] and demand==[[20,24,member_name,0,0,0x5343]]*expected_len
                    assert m[base+1168]==1 and m[base+120]==10 and m[base+108]==7
                    if pc==p.QUERY:
                        assert not pending_member and t['lr']==0x1558c and members==[member_name]
                        assert r[3:7]==[310,37,base+112,base+116]
                        assert m[base+112]==0 and m[base+116]==U(-1)
                        assert out not in m and prior_array not in m
                        pending_member.append('query')
                        if fault=='pd_query_loss':demand.clear()
                        if fault=='pd_query_double':demand.append(demand[0][:])
                        if fault=='qm_extra':members.append(0x997)
                        if fault=='qm_lost':members.clear()
                        if fault=='qm_swapped':members[:]=[0x997]
                        if fault!='qm_unwritten':m[r[6]]=QM_COUNTS.get(fault,len(members))
                        pending_array={'qm_reuse':out,'qm_first':prior_array}.get(fault,0xe500b000 if recycle else 0x99000)
                        assert pending_array not in m
                        if members and fault!='qm_no_ptr':
                            m[r[5]]={'qm_low':4092,'qm_null':0,'qm_odd':pending_array+1,
                                     'qm_half':pending_array+2,'qm_bad':U(-1)}.get(fault,pending_array)
                            m[pending_array]=QM_NAMES.get(fault,members[0])
                        returned({'qm_query':15,'qm_high':0x80000000,'qm_max':U(-1)}.get(fault,0))
                    else:
                        assert pending_member==['query'] and t['lr']==0x156d0
                        assert r[3:6]==[310,pending_array,4] and m[base+112]==pending_array
                        assert m[base+116]==1 and m[pending_array]==member_name and members==[member_name]
                        pending_member.append('release')
                        if fault=='pd_release_loss':demand.clear()
                        if fault=='pd_release_double':demand.append(demand[0][:])
                        if fault=='pd_release_swap':demand[0][5]=0x5342
                        rc={'qm_release':5,'qm_release_high':U(-1)}.get(fault,0)
                        if not rc:del m[pending_array]
                        returned(rc)
                    continue
                if pc==p.MOVE and confirm:
                    assert pending_member==['query','release'] and pending_array not in m
                    assert m[base+112]==pending_array and m[base+116]==1
                    assert main and confirm==['query','release'] and not request_checked
                    assert detaches==rechecks==1 and queued==['send'] and members==[member_name]
                    assert r[1]==base and t['lr']==0xb638 and r[3:6]==[310,member_name,0]
                    assert r[18]==0x5343 and r[20:22]==[9,1] and tasks[1]['status']==0
                    assert samples==[1] and pre_detach==[1] and m[base+1168]==1
                    assert demand==[[20,24,member_name,0,0,0x5342 if fault=='pd_release_swap' else 0x5343]]
                    queued.append('detach')
                    detaches+=1
                    if fault not in ('qd_move','qd_stale'):members.remove(member_name)
                    if fault=='qd_loss':demand.clear()
                    if fault=='qd_double':demand.append(demand[0][:])
                    if fault=='qd_old':demand[0][5]=0x5342
                    if fault=='qd_replay':demand[0][5]=0x5347
                    returned({'qd_move':12,'qd_move_after':5,'qd_move_high':U(-1)}.get(fault,0))
                    continue
                if pc==p.QUERY and confirm and rechecks==2:
                    # A timeout does not prove the set remained empty.
                    assert main and detaches==2 and not request_checked
                    assert tasks[1]['status']==0 and not isolation_members
                    assert samples==[1,1,1] and r[20:22]==[11,1] and isolation==TIMEOUT
                    assert post_detach==[1] and queued==['send','detach','query','isolate']
                    assert r[1]==base and t['lr']==0xb698 and r[3:7]==[310,37,base+104,base+108]
                    assert m[base+104]==0 and m[base+108]==U(-1)
                    assert m[base+1168]==1 and m[base+120]==10
                    assert r[16:19]==[37,member_name,0x5343] and not members
                    if fault in ('ic_rejoin','ic_both','ic_error_member'):members.append(member_name)
                    if fault in ('ic_other','ic_both'):members.append(0x997)
                    isolation_members.append(len(members))
                    rechecks+=1
                    if fault!='ic_unwritten':m[r[6]]=IC_COUNTS.get(fault,len(members))
                    if members:m[r[5]]=array
                    if fault=='ic_noise':m[r[5]]=0xdeadbeef
                    if fault=='ic_scratch':store(base+128,[0xfacefeed]*256)
                    if fault=='ic_loss':demand.clear()
                    if fault=='ic_double':demand.append(demand[0][:])
                    if fault=='ic_swap':demand[0][5]=0x5342
                    returned(IC_ERRORS.get(fault,0))
                    continue
                if pc==p.QUERY and confirm and rechecks==3:
                    assert isolation_members==[0]
                    # Re-read membership after both zero samples. This query
                    # cannot substitute for either earlier removal check.
                    assert main and detaches==2 and not request_checked and not demand
                    assert confirm==['query','release'] and tasks[1]['status']==0
                    assert samples==[1,1,1,0,0] and r[20:22]==[4,0]
                    assert queued==['send','detach','query','isolate','receive','timeout']
                    assert r[1]==base and t['lr']==0xb698 and r[3:7]==[310,37,base+104,base+108]
                    assert m[base+104]==0 and m[base+108]==U(-1)
                    assert m[base+1168]==0 and m[base+120]==10
                    rechecks+=1
                    if fault!='dc_unwritten':m[r[6]]=DC_COUNTS.get(fault,len(members))
                    if members:m[r[5]]=array
                    if fault=='dc_noise':m[r[5]]=0xdeadbeef
                    returned(DC_ERRORS.get(fault,0))
                    continue
                if pc==p.QUERY and confirm:
                    assert main and detaches==2 and rechecks==1 and queued==['send','detach']
                    assert r[1]==base and t['lr']==0xb698 and r[3:7]==[310,37,base+104,base+108]
                    assert m[base+104]==0 and m[base+108]==U(-1) and not request_checked
                    assert post_detach==[1] and r[20:22]==[10,1]
                    assert m[base+120]==10 and m[base+1168]==1
                    if fault=='ad_query_loss':demand.clear()
                    if fault=='ad_query_double':demand.append(demand[0][:])
                    if fault=='ad_query_swap':demand[0][5]=0x5342
                    queued.append('query')
                    rechecks+=1
                    if fault=='qd_other':members.append(0x997)
                    if fault!='qd_unwritten':m[r[6]]=QD_COUNTS.get(fault,len(members))
                    if members:m[r[5]]=array
                    if fault=='qd_noise':m[r[5]]=0xdeadbeef
                    returned({'qd_query':15,'qd_query_high':U(-1)}.get(fault,0))
                    continue
                if pc==p.MOVE and detaches:
                    assert main and detaches==rechecks==1 and not rejoin and not members
                    assert not demand and direct==['send','receive','timeout'] and isolation==TIMEOUT
                    assert tasks[1]['status']==0 and released==1 and not request_checked
                    assert r[1]==base and t['lr']==0x15564 and r[3:6]==[310,member_name,37]
                    rejoin.append('move')
                    if fault not in ('join_error','join_noop'):members.append(member_name)
                    returned({'join_error':12,'join_after_error':5,'join_high':U(-1)}.get(fault,0))
                    continue
                if pc==p.QUERY and rejoin and delivery:
                    assert main and not confirm and not request_checked and r[20]==1
                    assert rejoin==['move','query','release'] and tasks[1]['status']==0
                    assert delivery==['send','send','receive','send','receive','receive','timeout']
                    assert measured==[2,1,0] and not demand and members==[member_name]
                    assert pair_ids==[0x5345,0x5346,0x5347] and m[base+108]==0
                    assert r[1]==base and t['lr']==0x1558c and r[3:7]==[310,37,base+112,base+116]
                    assert m[base+112]==0 and m[base+116]==U(-1)
                    confirm.append('query')
                    if fault=='final_extra':members.append(0x997)
                    if fault=='final_detached':members.clear()
                    if fault=='final_other':members[:]=[0x997]
                    if fault!='final_no_count':
                        m[base+116]=FINAL_COUNTS.get(fault,len(members))
                    out=prior_array if fault=='final_reuse' else (0xe2008000 if recycle else 0x96000)
                    assert out not in m
                    if members and fault!='final_no_ptr':
                        m[base+112]={'final_low':4092,'final_null':0,'final_odd':out+2,
                                     'final_unaligned':out+1,'final_bad':U(-1)}.get(fault,out)
                        m[out]=FINAL_NAMES.get(fault,members[0])
                    returned({'final_error':15,'final_high':0x80000000,'final_max':U(-1)}.get(fault,0))
                    continue
                if pc==p.RELEASE and confirm:
                    assert main and confirm==['query'] and not request_checked and r[20]==1
                    assert r[1]==base and t['lr']==0x156d0 and r[3:6]==[310,out,4]
                    assert m[base+112]==out and m[base+116]==1 and m[out]==member_name
                    assert members==[member_name] and not demand
                    confirm.append('release')
                    rc={'final_release':5,'final_release_high':U(-1)}.get(fault,0)
                    if not rc:del m[out]
                    returned(rc)
                    continue
                if pc==p.QUERY and rejoin:
                    assert r[20]==0 and not confirm
                    assert main and rejoin==['move'] and not request_checked
                    assert r[1]==base and t['lr']==0x1558c
                    assert r[3:7]==[310,37,base+112,base+116]
                    assert m[base+112]==0 and m[base+116]==U(-1) and m[base+108]==0
                    rejoin.append('query')
                    if fault=='join_extra':members.append(0x997)
                    if fault=='join_wrong':members[:]=[0x997]
                    if fault!='join_no_count':
                        m[base+116]={'join_huge':0x80000001,'join_zero':0}.get(fault,len(members))
                    out=array if fault=='join_reuse' else (0xe1007000 if recycle else 0x95000)
                    if members and fault!='join_no_ptr':
                        m[base+112]={'join_low':4092,'join_null':0,'join_unaligned':out+1,
                                     'join_odd':out+2,'join_dead_ptr':U(-1)}.get(fault,out)
                        m[out]={'join_dead':U(-1),'join_null_name':0,'join_set':37,
                                'join_alias':0x347}.get(fault,members[0])
                    returned({'join_query_error':15,'join_query_high':0x80000000}.get(fault,0))
                    continue
                if pc==p.RELEASE and rejoin:
                    assert main and rejoin==['move','query'] and not request_checked
                    assert r[1]==base and t['lr']==0x156d0
                    assert r[3:6]==[310,m[base+112],4] and m[base+116]==1
                    assert members==[member_name] and m[r[4]]==member_name
                    prior_array=r[4]
                    rejoin.append('release')
                    if fault!='join_release':del m[r[4]]
                    returned({'join_release':1,'join_release_high':U(-1)}.get(fault,0))
                    continue
                if pc==p.MOVE and moved:
                    assert main and len(tasks)==2 and tasks[1]['status']==0 and polls
                    assert t['lr']==0xb638 and r[1]==base and m[base+96]==0
                    assert probe_result==TIMEOUT and answers==delivered==released==1
                    assert reply_checked and not request_checked and not detaches
                    assert not demand and members==[member_name]
                    assert r[3:6]==[310,member_name,0]
                    detaches+=1
                    if fault not in ('detach_error','detach_stale'):members.remove(r[4])
                    returned({'detach_error':12,'detach_error_after':5,'detach_high':U(-1)}.get(fault,0))
                    continue
                if pc==p.MOVE:
                    assert main and allocated==1 and not moved and len(tasks)==1
                    assert r[3:6]==[310,member_name,37]
                    moved+=1
                    if fault!="move":members.append(r[4])
                    returned(12 if fault=='move' else 0);continue
                if pc==p.HANDLER:
                    assert main and calls==0 and r[3:5]==[base+128,base+1152]
                    assert calls+1==received==sent and calls==answers==delivered
                    assert m[r[3]+8]==right and m[r[3]+20]==137001
                    if fault=='reroute':m[r[3]+20]=137000
                    calls+=1
                    if not REAL:
                        # Supply just the unchanged MIG wrapper, set query
                        # prologue and epilogue. Execute all new decisions.
                        if expected==-303:
                            store(r[4],[18,36,right,0,0,137100 if fault=='reroute' else 137101,0,1,U(-303)])
                            r[3]=0;t['pc']=t['lr'];continue
                        saved=r[:]
                        r[1]=base-432;r[30]=0x20000;r[31]=0
                        r[3:7]=[310,r[16],r[1]+56,r[1]+60]
                        m[r[5]]=0;m[r[6]]=U(-1)
                        t['pc']=p.QUERY;t['lr']=0xb848;continue
                if pc==p.QUERY and detaches:
                    assert main and queries==1 and detaches==1 and not rechecks
                    assert t['lr']==0xb698 and r[1]==base and not request_checked
                    assert r[3:7]==[310,37,base+104,base+108]
                    assert m[r[5]]==0 and m[r[6]]==U(-1)
                    rechecks+=1
                    if fault=='new_member':members.append(0x997)
                    if fault!='count_missing':
                        m[r[6]]={'count_large':0x80000000,'count_two':2}.get(fault,len(members))
                    if fault=='zero_pointer_noise':m[r[5]]=0xdeadbeef
                    if members:
                        m[r[5]]=array
                        m[array]=members[0]
                    returned({'recheck_error':15,'recheck_high':0x80000000}.get(fault,0))
                    continue
                if pc==p.QUERY:
                    assert members==[member_name]
                    assert main and moved==1 and queries==0 and calls==1 and expected!=-303
                    assert r[3:7]==[310,37,r[1]+56,r[1]+60] and r[17]==member_name
                    assert m[r[5]]==0 and m[r[6]]==U(-1) and t['lr']==0xb848
                    queries+=1
                    if fault!='unset':m[r[6]]={'members':3,'empty':0,'huge':U(-1)}.get(fault,1)
                    if fault!='no_array':m[r[5]]={'low':4,'unaligned':array+1}.get(fault,array)
                    if expected not in (-36,-37):
                        m[array]={'wrong_member':0x347,'null_member':0,'dead_member':U(-1)}.get(fault,member_name)
                    returned(15 if fault=='query' else 0);continue
                if pc==p.ATTR and reconfirmed:
                    # The final sample follows the last successful release.
                    # Track real arrivals separately from faulty status replies.
                    assert main and tasks[1]['status']==0 and not request_checked
                    assert not post_depths and reconfirmed==['query','release'] and fresh not in m
                    assert restored==['move','query','release'] and again not in m
                    assert r[1]==base and r[3:8]==[310,member_name,2,base+1152,base+120]
                    assert r[16:22]==[37,member_name,0x5348,0x5348,8,0] and t['lr']==0x15a7c
                    assert repeat==['send','receive','timeout'] and repeat_ids==[0x5348]
                    assert repeat_depths==[1,0,0] and members==[member_name]
                    assert m[base+112]==fresh and m[base+116]==1
                    assert m[base+120]==10 and m[base+1168]==U(-1)
                    if fault=='post_two_arrivals':demand.extend([[20,24,member_name,0,0,0x5348]]*2)
                    post_depths.append(len(demand))
                    sample=fault if fault.startswith('post_') else ''
                    value=DD_VALUES.get(sample,len(demand))
                    if sample!='post_unwritten':
                        store(r[6],[1,4,5,5,value,0,0,0,0,0])
                    if sample=='post_noise':
                        store(r[6],[U(-1),0,0,0,value,5,2,3,1,U(-1)])
                    m[r[7]]=DD_WIDTHS.get(sample,10)
                    returned(DD_RETURNS.get(sample,0))
                    continue
                if pc==p.ATTR and restored:
                    # Record the actual queue independently of simulated
                    # errors in the count, width and kernel return code.
                    i=len(repeat_depths)
                    assert i<3 and main and restored==['move','query','release']
                    assert not request_checked and tasks[1]['status']==0 and again not in m
                    assert r[1]==base and r[3:8]==[310,member_name,2,base+1152,base+120]
                    assert r[16:20]==[37,member_name,0x5348,0x5348]
                    assert r[20:22]==[[5,1],[6,0],[7,0]][i] and t['lr']==0x15a7c
                    assert repeat==['send','receive','timeout'][:i+1]
                    assert repeat_ids==([] if i==0 else [0x5348])
                    assert samples==[1,1,1,0,0] and measured==[2,1,0] and members==[member_name]
                    assert m[base+120]==10 and m[base+1168]==U(-1)
                    if i==2 and fault=='repeat_after_probe':demand.append([20,24,member_name,0,0,0x5348])
                    repeat_depths.append(len(demand))
                    prefix=('rsent_','rread_','rdone_')[i]
                    sample=fault if fault.startswith(prefix) else ''
                    value=DD_VALUES.get(sample,len(demand))
                    if sample!=prefix+'unwritten':
                        store(r[6],[1,4,5,5,value,0,0,0,0,0])
                    if sample==prefix+'noise':
                        store(r[6],[U(-1),0,0,0,value,5,2,3,1,U(-1)])
                    m[r[7]]=DD_WIDTHS.get(sample,10)
                    if i==0 and fault=='repeat_race_loss':demand.clear()
                    if i==0 and fault=='repeat_race_double':demand.append(demand[0][:])
                    if i==0 and fault=='repeat_race_swap':demand[0][5]=0x5347
                    if i==1 and fault=='repeat_during_probe':demand.append([20,24,member_name,0,0,0x5348])
                    returned(DD_RETURNS.get(sample,0))
                    continue
                if pc==p.ATTR and detaches==2 and rechecks==1:
                    # After MOVE succeeds and before asking for the old set.
                    assert main and not request_checked and tasks[1]['status']==0
                    assert pending_member==['query','release'] and pending_array not in m
                    assert samples==[1] and pre_detach==[1] and not post_detach
                    assert queued==['send','detach']
                    assert members==([member_name] if fault=='qd_stale' else [])
                    assert t['lr']==0x15a7c and r[1]==base
                    assert r[3:8]==[310,member_name,2,base+1152,base+120]
                    assert r[16:19]==[37,member_name,0x5343] and r[20:22]==[10,1]
                    assert m[base+120]==10 and m[base+1168]==U(-1)
                    post_detach.append(len(demand))
                    value=AD_VALUES.get(fault,len(demand))
                    if fault!='ad_unwritten':store(r[6],[1,4,5,5,value,0,0,0,0,0])
                    if fault=='ad_noise':store(r[6],[U(-1),0,0,0,value,5,2,3,1,U(-1)])
                    m[r[7]]=AD_WIDTHS.get(fault,10)
                    returned(AD_RETURNS.get(fault,0))
                    continue
                if pc==p.ATTR and pending_member and detaches==1:
                    # Keep the new depth independent of the synthetic status reply.
                    assert main and not request_checked and tasks[1]['status']==0
                    assert pending_member==['query','release'] and pending_array not in m
                    assert m[base+112]==pending_array and m[base+116]==1
                    assert samples==[1] and not pre_detach and queued==['send']
                    assert rechecks==1 and members==[member_name]
                    assert t['lr']==0x15a7c and r[1]==base
                    assert r[3:8]==[310,member_name,2,base+1152,base+120]
                    assert r[16:19]==[37,member_name,0x5343] and r[20:22]==[9,1]
                    assert m[base+120]==10 and m[base+1168]==U(-1)
                    pre_detach.append(len(demand))
                    value=PD_VALUES.get(fault,len(demand))
                    if fault!='pd_unwritten':store(r[6],[1,4,5,5,value,0,0,0,0,0])
                    if fault=='pd_noise':store(r[6],[U(-1),0,0,0,value,5,2,3,1,U(-1)])
                    m[r[7]]=PD_WIDTHS.get(fault,10)
                    returned(PD_RETURNS.get(fault,0))
                    continue
                if pc==p.ATTR and rechecks==3 and queued==['send','detach','query','isolate']:
                    # Distinct from the sample before the empty-set query.
                    assert main and tasks[1]['status']==0 and not request_checked
                    assert isolation==TIMEOUT and isolation_members==[0] and not members
                    assert not pre_receive and samples==[1,1,1] and post_detach==[1]
                    assert detaches==2 and m[base+108]==0
                    assert t['lr']==0x15a7c and r[1]==base
                    assert r[3:8]==[310,member_name,2,base+1152,base+120]
                    assert r[16:19]==[37,member_name,0x5343] and r[20:22]==[3,1]
                    assert m[base+120]==10 and m[base+1168]==U(-1)
                    pre_receive.append(len(demand))
                    value=PR_VALUES.get(fault,len(demand))
                    if fault!='pr_unwritten':store(r[6],[1,4,5,5,value,0,0,0,0,0])
                    if fault=='pr_noise':store(r[6],[U(-1),0,0,0,value,5,2,3,1,U(-1)])
                    m[r[7]]=PR_WIDTHS.get(fault,10)
                    # Preserve the race tests after the last good count.
                    if fault=='post_loss':demand.clear()
                    if fault=='post_double':demand.append(demand[0][:])
                    if fault=='post_swap':demand[0][5]=0x5342
                    returned(PR_RETURNS.get(fault,0))
                    continue
                if pc==p.ATTR and confirm:
                    # Record actual member queue length, independently of
                    # any incorrect count returned by the simulated kernel.
                    i=len(samples)
                    assert i<5 and main and confirm==['query','release'] and not request_checked
                    assert measured==[2,1,0] and observed==DEPTHS and tasks[1]['status']==0
                    assert rejoin==['move','query','release'] and t['lr']==0x15a7c
                    assert r[1]==base and r[3:8]==[310,member_name,2,base+1152,base+120]
                    assert r[16:19]==[37,member_name,0x5343] and r[20:22]==[[1,1],[2,1],[11,1],[3,0],[4,0]][i]
                    assert detaches==(1 if i==0 else 2) and rechecks==(1 if i==0 else 2 if i<3 else 3)
                    assert members==([member_name] if i==0 else [])
                    assert queued==['send','detach','query','isolate','receive','timeout'][:(1,3,4,5,6)[i]]
                    assert m[base+120]==10 and m[base+1168]==U(-1)
                    if i==4 and fault=='dd_arrival':demand.append([20,24,member_name,0,0,0x5343])
                    samples.append(len(demand))
                    prefix=('before_','after_','isolated_','received_','empty_')[i]
                    sample=fault if fault.startswith(prefix) else ''
                    value=DD_VALUES.get(sample,len(demand))
                    if sample!=prefix+'unwritten':
                        store(r[6],[1,4,5,5,value,0,0,0,0,0])
                    if sample==prefix+'noise':
                        store(r[6],[U(-1),0,0,0,value,5,2,3,1,U(-1)])
                    m[r[7]]=DD_WIDTHS.get(sample,10)
                    if i==1 and fault=='dd_race_loss':demand.clear()
                    if i==1 and fault=='dd_race_double':demand.append(demand[0][:])
                    # Poison the previous empty-set outputs. The new query
                    # must clear the pointer and replace the old zero count.
                    if i==2:
                        m[base+104]=0x12340000
                        m[base+108]=0
                    # Change the queue between the first sample and the query.
                    if i==2 and fault=='pr_early_loss':demand.clear()
                    if i==2 and fault=='pr_early_double':demand.append(demand[0][:])
                    if i==2 and fault=='pr_early_swap':demand[0][5]=0x5342
                    # A message arrives after a good zero sample but before the probe.
                    if i==3 and fault=='between_arrival':
                        demand.append([20,24,member_name,0,0,0x5343])
                    if i==4:
                        # Make reuse of the previous query outputs observable.
                        m[base+104]=0x12340000
                        m[base+108]=0
                        if fault in ('dc_rejoin','dc_both'):members.append(member_name)
                        if fault in ('dc_other','dc_both'):members.append(0x997)
                    returned(DD_RETURNS.get(sample,0))
                    continue
                if pc==p.ATTR and rejoin:
                    # Inspect actual delivery and queue state independently
                    # of any synthetic kernel response for this sample.
                    i=len(measured)
                    assert main and rejoin==['move','query','release'] and i<3
                    assert attrs==7 and released==1 and members==[member_name]
                    assert delivery==['send','send','receive','send']+['receive']*i
                    assert pair_ids==[0x5345,0x5346,0x5347][:1+i]
                    assert r[18:20]==[0x5347,0x5346+i] and t['lr']==0x15a7c
                    assert r[21]==2-i
                    assert r[1]==base and r[3:8]==[310,member_name,2,base+1152,base+120]
                    assert m[base+120]==10 and m[base+1168]==U(-1)
                    assert m[base+116]==1 and m[base+108]==0 and not request_checked
                    measured.append(len(demand))
                    key=('depth_','one_','zero_')[i]
                    sample=fault if fault.startswith(key) else ''
                    value=DEPTH_VALUES.get(sample,len(demand))
                    if sample!=key+'unwritten':
                        store(r[6],[1,4,5,5,value,0,0,0,0,0])
                    m[r[7]]=DEPTH_WIDTHS.get(sample,10)
                    if sample==key+'noise':
                        store(r[6],[U(-1),0,0,0,value,5,2,3,1,U(-1)])
                    if sample=='zero_late':demand.append([20,24,member_name,0,0,0x5347])
                    if sample in ('depth_late','one_late'):demand.append(demand[-1][:])
                    if sample=='depth_swap':demand.reverse()
                    if sample in ('depth_lost','one_lost'):demand.clear()
                    returned(DEPTH_RETURNS.get(sample,0))
                    continue
                if pc==p.ATTR:
                    assert main and queries==1 and attrs<7 and r[29]==attrs
                    assert r[1]==base-432 and r[3:8]==[310,member_name,2,r[1]+88,r[1]+64]
                    assert t['lr']==0xb90c and m[r[7]]==10 and m[r[6]+16]==U(-1)
                    assert (sends,receives)==STEPS[attrs]
                    if not attrs and fault in ('pending','full'):
                        demand.extend([None]*(1 if fault=='pending' else 5))
                    count=len(demand)
                    observed.append(count)
                    if fault!=COUNT_FAULTS[attrs]:
                        store(r[6],[1,receives,sends,5,count,0,0,0,0,0])
                    badwidth=fault==WIDTH_FAULTS[attrs] or (attrs==0 and fault=='long_status')
                    m[r[7]]=(11 if fault=='long_status' else 9) if badwidth else 10
                    badcall=fault==ATTR_FAULTS[attrs]
                    attrs+=1
                    returned(17 if badcall else 0);continue
                if pc==p.RELEASE:
                    assert main and attrs==7 and released==0 and expected in (0,-42)
                    assert observed==DEPTHS and sends==receives==3 and not demand
                    assert tuple(read_ids)==IDS
                    assert r[3:6]==[310,array,4] and t['lr']==0xb94c
                    released+=1
                    if fault!='release':del m[array]
                    returned(1 if fault=='release' else 0);continue
                if not REAL and pc==0xb978:
                    rc=r[0]
                    r[:]=saved
                    store(r[4],[18,36,right,0,0,137101,0,1,rc])
                    r[3]=1;t['pc']=L['after_handler'];continue
                if pc==L['after_handler']:
                    assert r[1]==base and r[3]==queries and calls==received
                    assert queries==int(expected!=-303)
                    assert attrs==want,(fault,attrs,want)
                    assert released==int(expected in (0,-42))
                    ptr=base+1152
                    msg=[m.get(ptr+4*j,0) for j in range(9)]
                    assert msg[:4]==[18,36,right,0]
                    assert msg[5:]==[137100 if fault=='reroute' else 137101,0,1,U(expected)]
                    if fault=='unrecognized':r[3]=0
                    if fault=='mig_error':msg[8]=U(-303)
                    store(ptr,corrupt(msg,'out'))
                if pc==L['probe_empty']:
                    assert main and probe_result is None and released==1 and not answers
                    assert r[16]==37 and r[22]==0x10004003 and r[29]==base+1152 and r[30]==base+128
                    assert r[20]==3 and expected==0 and observed==DEPTHS and not demand
                if pc==L['reply_ready']:
                    assert main and probe_result==0x10004003 and r[20]==4
                if pc in (L['unexpected_message'],L['probe_error']):
                    assert main and not answers and polls and tasks[1]['status']==4
                    assert probe_result is not None and probe_result!=0x10004003
                    assert pc==(0x7a38 if probe_result==0 else 0x7a6c)
                if pc==L['direct_send']:
                    assert main and r[1]==base and r[30]==base+128 and r[17]==member_name
                    assert detaches==rechecks==1 and not demand and not queued
                    if confirm:
                        assert confirm==['query','release'] and members==[member_name] and r[20]==1
                        assert measured==[2,1,0] and delivery[-1]=='timeout'
                    else:assert not members and not direct and r[20]==0
                    assert tasks[1]['status']==0 and polls and not request_checked
                    assert m[base+108]==0 and delivered==1 and reply_checked
                if pc==L['direct_ready']:
                    assert main and isolation==TIMEOUT
                    if confirm:
                        assert queued==['send','detach','query','isolate']
                        assert isolation_members==[0] and rechecks==3 and m[base+108]==0
                        assert pre_receive==[1] and m[base+1168]==1 and m[base+120]==10
                    else:assert direct==['send']
                    assert not members and not request_checked and r[17]==member_name
                if pc==L['pair_begin']:
                    assert main and rejoin==['move','query','release'] and not delivery
                    assert m[base+112] not in m and not demand and members==[member_name]
                    assert m[base+116]==1 and tasks[1]['status']==0 and not request_checked
                    assert direct==['send','receive','timeout'] and r[1]==base
                    if fault=='delivery_scratch':store(base+128,[0xabcdecaf]*256)
                if pc==L['request_empty']:
                    assert post_depths==[0]
                    assert reconfirmed==['query','release'] and fresh not in m
                    assert repeat==['send','receive','timeout'] and repeat_ids==[0x5348]
                    assert restored==['move','query','release'] and again not in m
                    assert confirm==['query','release'] and r[20]==8 and out not in m
                    assert repeat_depths==[1,0,0]
                    assert samples==[1,1,1,0,0] and r[21]==0
                    assert measured==[2,1,0] and m[base+1168]==0 and m[base+120]==10
                    assert delivery==['send','send','receive','send','receive','receive','timeout'] and pair_ids==[0x5345,0x5346,0x5347]
                    assert isolation==TIMEOUT
                    assert direct==['send','receive','timeout'] and not demand
                    assert detaches==2 and rechecks==4 and members==[member_name] and not request_checked
                    assert queued==['send','detach','query','isolate','receive','timeout']
                    assert rejoin==['move','query','release'] and m[base+112] not in m
                    assert m[base+108]==0 and r[7]==19
                if pc in (0x7a78,0x7a7c,0x7a80):
                    assert main and detaches==1+int(bool(confirm)) and not request_checked
                    assert rechecks==detaches-int(pc==0x7a78)+int(bool(isolation_members))+int(len(samples)==5)
                if pc==p.MARKERS:
                    assert detaches==2 and rechecks==4 and members==[member_name] and not demand
                    assert probe_result==0x10004003
                    assert main and len(tasks)==2 and tasks[1]['status']==0 and not req and not rep and polls
                    assert sent==received==calls==answers==delivered==1
                    assert allocated==moved==queries==released==1 and observed==DEPTHS and expected==0 and array not in m
                    assert request_checked and reply_checked and t['lr']==0xa40c
                    assert tasks[1]['ports']==[501,502] and tasks[0]['ports']==[201]
                    assert tasks[1]['reg'][14]==r[14]==137001
                    if not REAL:
                        if trace is not None:
                            trace.update(pre_receive=pre_receive[:],isolation_members=isolation_members[:],post_detach=post_detach[:],pre_detach=pre_detach[:],pending_member=pending_member[:],post_depths=post_depths[:],reconfirmed=reconfirmed[:],repeat_depths=repeat_depths[:],repeat=repeat[:],repeat_ids=repeat_ids[:],restored=restored[:],samples=samples[:],queued=queued[:],confirm=confirm[:],measured=measured[:],queue_trace=queue_trace[:],pair_ids=pair_ids[:],delivery=delivery[:],rejoin=rejoin[:],isolation=isolation,direct=direct[:],detaches=detaches,rechecks=rechecks,members=members[:],probe=probe_result,lr=t['lr'],depths=observed[:],ids=read_ids[:],
                                         replies=answers,child=tasks[1]['status'])
                        return (0x7ac0 if fault=='worker' else p.SUCCESS),polls
                if pc in (0x1e94,0xb6e0,0xb7d4,0xb8d8,0xa420,0xa424,0xa428,0xa42c,0xa430,0xa434,0xa438):
                    raise AssertionError("forbidden path")
                if pc in [L[k] for _,k in p.FAILURES]:
                    assert main and polls and tasks[1]['status']==4 and not answers
                v=(REAL.word(pc) if REAL else CODE[pc])
                if not v:
                    assert main
                    if trace is not None:
                        trace.update(pre_receive=pre_receive[:],isolation_members=isolation_members[:],post_detach=post_detach[:],pre_detach=pre_detach[:],pending_member=pending_member[:],post_depths=post_depths[:],reconfirmed=reconfirmed[:],repeat_depths=repeat_depths[:],repeat=repeat[:],repeat_ids=repeat_ids[:],restored=restored[:],samples=samples[:],queued=queued[:],confirm=confirm[:],measured=measured[:],queue_trace=queue_trace[:],pair_ids=pair_ids[:],delivery=delivery[:],rejoin=rejoin[:],isolation=isolation,direct=direct[:],detaches=detaches,rechecks=rechecks,members=members[:],probe=probe_result,pc=pc,lr=t['lr'],depths=observed[:],ids=read_ids[:],
                                     replies=answers,child=tasks[1]['status'] if len(tasks)>1 else None)
                    return pc,polls
                op=v>>26;rt=v>>21&31;ra=v>>16&31;rb=v>>11&31
                u=v&65535;i=signed(u,16);xo=(v>>1)&1023
                nxt=pc+4
                if op in (14,15):r[rt]=U((r[ra] if ra else 0)+(i<<(16 if op==15 else 0)))
                elif op==8:r[rt]=U(i-r[ra])  # subfic, XER carry is never consumed
                elif op==7:r[rt]=U(r[ra]*i)
                elif op==31 and xo==266:r[rt]=U(r[ra]+r[rb])
                elif op==13:
                    r[rt]=U(r[ra]+i);x=signed(r[rt]);cr[:3]=[x<0,x>0,x==0]
                elif op==21:
                    assert (rb,(v>>6)&31,(v>>1)&31)==(26,6,29)
                    r[ra]=(r[rt]>>8)*4
                elif op==31 and xo==23:
                    assert main and r[ra]+4<=m[0x22ad8] and r[rb]
                    r[rt]=m[r[ra]+r[rb]]
                elif v==0x7c0802a6:r[0]=t['lr']
                elif v==0x7c0803a6:t['lr']=r[0]
                elif v==0x4e800020:nxt=t['lr']
                elif v==0x4c9e0020:
                    if not cr[30]:nxt=t['lr']
                elif v==0x4d9d0020:
                    if cr[29]:nxt=t['lr']
                elif op==37:
                    addr=r[ra]+i;m[addr]=r[rt];r[ra]=addr
                elif op in (46,47):
                    for j in range(rt,32):
                        addr=r[ra]+i+4*(j-rt)
                        if op==46:r[j]=m[addr]
                        else:m[addr]=r[j]
                elif op==34:
                    assert i==3
                    r[rt]=m[r[ra]]&255
                elif op==40:
                    addr=r[ra]+i
                    assert addr%4==2
                    r[rt]=m[addr-2]&65535
                elif op==32:r[rt]=m[r[ra]+i]
                elif op==36:
                    assert base-432<=r[ra]+i<base+2304
                    m[r[ra]+i]=r[rt]
                elif op==24:r[ra]=r[rt]|u
                elif op==28:
                    r[ra]=r[rt]&u;cr[:3]=[False,r[ra]!=0,r[ra]==0]
                elif op==31 and xo==444:
                    r[ra]=r[rt]|r[rb]
                    if v&1:
                        x=signed(r[ra]);cr[:3]=[x<0,x>0,x==0]
                elif op==31 and xo==467:t['ctr']=min(3,r[rt])
                elif op in (10,11) or (op==31 and xo in (0,32)):
                    x=r[ra];y=r[rb] if op==31 else u if op==10 else U(i)
                    if op!=10 and not (op==31 and xo==32):x,y=signed(x),signed(y)
                    ix=rt&28;cr[ix:ix+3]=[x<y,x>y,x==y]
                elif op==16:
                    if rt==16:
                        t['ctr']-=1;take=t['ctr']!=0
                    else:
                        assert rt in (4,5,12,13)
                        take=(rt&8!=0)==cr[ra]
                    if take:nxt=pc+i
                elif op==18:
                    if v&1:t['lr']=nxt
                    nxt=pc+signed(v&0x3fffffc,26)
                elif v==0x44000002:break
                else:raise AssertionError((hex(pc),hex(v)))
                t['pc']=nxt
            else:raise AssertionError('instruction budget')
            n=signed(r[0]);t['pc']=pc+8
            assert n in (SITES[pc] if isinstance(SITES[pc],tuple) else (SITES[pc],))
            def error(code):
                t['pc']=pc+4;r[3]=code
            if n==20:r[3]=(1 if fault=='pid' else 2) if main else child
            elif n==39:r[3]=(99 if fault=='ppid' else 1) if main else (9 if fault=='orphan' else 2)
            elif n==-26:
                name=(200 if main else 500)+len(t['ports'])+1
                t['ports'].append(name)
                r[3]=0 if fault=='port%d'%name else name
            elif n==-28:r[3]=310 if main else 801
            elif n==2:
                assert main and inherited and len(tasks)==1 and allocated==moved==1
                if fault=='fork':error(35);continue
                c=copy.deepcopy(t);c['ports']=[];c['reg'][3:5]=[2,1]
                r[3:5]=[child,0];tasks.append(c)
            elif n==1:
                assert not main
                t['status']=r[3]
            elif n==7:
                assert main and r[3:7]==[child,base+96,1,0]
                polls+=1
                if fault=='eintr' and polls==1:error(4);continue
                if fault=='wait':error(10);continue
                if fault=='wrongpid':r[3]=66;continue
                status=tasks[1]['status']
                if status is None or fault in ('stuck','timer'):r[3]=0
                else:
                    r[3]=child;m[r[4]]=4 if fault=='killed' else status<<8
            elif n==-31:
                ptr,opt,size,cap,port,ms,notify=r[3:10]
                if main and ptr==base-304:
                    assert r[1]==base-432 and calls==1 and queries==1 and not answers and notify==0
                    if size:
                        assert sends in (0,1,2) and (attrs,receives,len(demand))==((1,0,0),(2,0,1),(4,1,1))[sends]
                        assert (opt,size,cap,port,ms)==(17,24,0,0,2000)
                        msg=[m[ptr+j] for j in range(0,24,4)]
                        assert msg==[20,24,member_name,0,0,IDS[sends]]
                        suffix=('','2','3')[sends]
                        sends+=1
                        r[3]={'token_fail'+suffix:0x10000003,'token_timeout'+suffix:0x10000004}.get(fault,0)
                        if not r[3] and fault!='no_enqueue'+suffix:
                            demand.append(msg)
                            if fault=='double'+suffix:demand.append(msg[:])
                            if sends==2:
                                if fault=='reverse':demand.reverse()
                                if fault=='duplicate':demand[1]=demand[0][:]
                                if fault=='stale':demand[0][5]=0x5338
                            if sends==3:
                                # Perturb the queue after A has left and C joins B.
                                if fault=='overtake':demand.reverse()
                                if fault=='replace_waiting':demand[0]=demand[1][:]
                                if fault=='stale_refill':demand[0][5]=0x5338
                                if fault=='repeat_waiting':demand[1]=demand[0][:]
                                if fault=='repeat_first':demand[1][5]=IDS[0]
                    else:
                        assert receives in (0,1,2) and (attrs,sends,len(demand))==((3,2,2),(5,3,2),(6,3,1))[receives]
                        assert (opt,size,cap,port,ms)==(258,0,128,37,250)
                        assert m[ptr+4]==m[ptr+20]==0
                        suffix=('','2','3')[receives]
                        receives+=1
                        r[3]={'token_loss'+suffix:TIMEOUT,'receive_error'+suffix:0x10004002}.get(fault,0)
                        if not r[3]:
                            msg=demand.pop(0)
                            if receives==1 and fault=='early_drain':demand.clear()
                            if receives==1 and fault=='retained':demand.insert(0,msg)
                            if receives==2 and fault=='early_drain2':demand.clear()
                            if receives==2 and fault=='retained2':demand.insert(0,msg)
                            if receives==3 and fault=='remains':demand.append(msg)
                            received_token=[0x1100,msg[1],msg[3],msg[2],0,msg[5]]
                            for j,label in enumerate(('bad_bits','bad_length','bad_remote','bad_local',None,'bad_id')):
                                if label and fault==label+suffix:received_token[j]^=1
                            if fault!='no_write'+suffix:
                                store(ptr,received_token[:5] if fault=='partial'+suffix else received_token)
                            read_ids.append(m[ptr+20])
                    # Scratch registers are volatile across a trap.
                    r[0]=0xdead;r[4:13]=[0xdead]*9
                    continue
                assert ptr==base+(1152 if main and size==36 else 128) and notify==0
                assert opt==((17 if size else 0)|(258 if port else 0))
                assert cap==(1024 if port else 0)
                if main and restored and (size or port in (37,member_name)):
                    assert restored==['move','query','release'] and again not in m
                    assert confirm==['query','release'] and queued[-1]=='timeout'
                    assert samples==[1,1,1,0,0] and measured==[2,1,0] and rechecks==4
                    assert tasks[1]['status']==0 and not request_checked and not req and not rep
                    assert r[1]==base and ptr==base+128 and members==[member_name]
                    assert r[16:20]==[37,member_name,0x5348,0x5348] and r[22]==TIMEOUT
                    assert r[20:22]==([4,0] if size else [5,1] if ms==250 else [6,0])
                    assert repeat_depths==([] if size else [1] if ms==250 else [1,0])
                    if size:
                        assert not repeat and not demand and t['lr']==0x15790
                        assert (opt,size,cap,port,ms,notify)==(17,24,0,0,2000,0)
                        msg=[m[ptr+j] for j in range(0,24,4)]
                        assert msg==[20,24,member_name,0,0,0x5348]
                        repeat.append('send')
                        r[3]={'repeat_send':0x10000003,'repeat_send_timeout':0x10000004}.get(fault,0)
                        if not r[3] and fault!='repeat_loss':
                            demand.append(msg)
                            if fault=='repeat_duplicate':demand.append(msg[:])
                            if fault=='repeat_old_direct':demand[0][5]=0x5343
                            if fault=='repeat_old_set':demand[0][5]=0x5347
                        if fault=='repeat_scratch':store(ptr,[0xabcdef01]*256)
                    elif ms==250:
                        assert repeat==['send'] and t['lr']==0x15744
                        assert (opt,size,cap,port,notify)==(258,0,1024,37,0)
                        assert [m[ptr+j] for j in (0,4,8,12,20)]==[0,0,U(-1),0,0]
                        repeat.append('receive')
                        if fault=='repeat_detached':members.remove(member_name)
                        available=bool(demand and demand[0][2] in members)
                        r[3]={'repeat_timeout':TIMEOUT,'repeat_error':0x10004002}.get(fault,0 if available else TIMEOUT)
                        if not r[3]:
                            msg=demand.pop(0)
                            words=[0x1100,msg[1],msg[3],msg[2],0,msg[5]]
                            if fault=='repeat_set_name':words[3]=37
                            if fault=='repeat_unused':words[4]=0xabcdef01
                            for j in (0,1,2,3,5):
                                for bit in range(32):
                                    if fault=='repeat_flip_%d_%d'%(j,bit):words[j]^=1<<bit
                            for j in range(6):
                                if fault not in ('repeat_unwritten','repeat_skip_%d'%j):
                                    m[ptr+4*j]=words[j]
                            repeat_ids.append(m[ptr+20])
                            if fault=='repeat_late':demand.append(msg[:])
                    else:
                        assert repeat==['send','receive'] and repeat_ids==[0x5348]
                        assert t['lr']==0x1553c and (opt,size,cap,port,ms,notify)==(258,0,1024,37,25,0)
                        r[3]=REPEAT_DRAIN.get(fault,0 if demand else TIMEOUT)
                        if demand:demand.pop(0)
                        if fault=='repeat_scratch':store(ptr,[0x12345678]*256)
                        repeat.append('timeout' if r[3]==TIMEOUT else 'unexpected')
                    r[0]=0xdead;r[4:13]=[0xdead]*9
                    continue
                if main and confirm and (size or port in (37,member_name)):
                    assert confirm==['query','release'] and rejoin==['move','query','release']
                    assert r[1]==base and ptr==base+128 and not req and not rep and not request_checked
                    assert r[16:19]==[37,member_name,0x5343] and notify==0
                    assert r[20]==(1 if size else 2 if port==37 else 3)
                    assert samples==([] if size else [1,1] if port==37 else [1,1,1] if ms==250 else [1,1,1,0])
                    if size:
                        assert detaches==rechecks==1 and members==[member_name]
                        assert not demand and not queued and t['lr']==0xb5dc
                        assert (opt,size,cap,port,ms)==(17,24,0,0,2000)
                        msg=[m[ptr+j] for j in range(0,24,4)]
                        assert msg==[20,24,member_name,0,0,0x5343]
                        queued.append('send')
                        r[3]={'qd_send':0x10000003,'qd_send_timeout':0x10000004}.get(fault,0)
                        if not r[3]:demand.append(msg)
                        if fault=='dd_no_send':demand.clear()
                        if fault=='dd_extra_send':demand.append(msg[:])
                        # Force the second empty query to overwrite the old slots.
                        m[base+104]=0x12340000
                        m[base+108]=7
                    elif port==37:
                        assert detaches==rechecks==2 and not members and t['lr']==0xb65c
                        assert queued==['send','detach','query'] and (opt,cap,ms)==(258,1024,25)
                        queued.append('isolate')
                        if fault=='qd_reattach':members.append(member_name)
                        available=bool(demand and demand[0][2] in members)
                        r[3]=QD_ISO.get(fault,0 if available else TIMEOUT)
                        if not r[3] or fault=='qd_steal':
                            msg=demand.pop(0)
                            store(ptr,[0x1100,24,0,msg[2],0,msg[5]])
                        if fault=='probe_double':demand.append(demand[0][:])
                        if fault=='qd_scratch':store(ptr,[0xabcdef01]*256)
                    elif ms==250:
                        assert queued==['send','detach','query','isolate'] and not members
                        assert t['lr']==0x76d8 and (opt,cap)==(258,1024)
                        assert [m[ptr+j] for j in (0,4,8,12,20)]==[0,0,U(-1),0,0]
                        queued.append('receive')
                        r[3]={'qd_receive':0x10004002,'qd_in_set':0x1000400a,
                              'qd_timeout':TIMEOUT}.get(fault,0 if demand else TIMEOUT)
                        if not r[3]:
                            msg=demand.pop(0)
                            words=[0x1100,msg[1],msg[3],msg[2],0,msg[5]]
                            if fault=='qd_wrong_port':words[3]=37
                            for j in range(6):
                                if fault=='qd_bad_%d'%j:words[j]^=1
                                if fault not in ('qd_no_header','qd_skip_%d'%j):m[ptr+4*j]=words[j]
                    else:
                        assert not members and queued==['send','detach','query','isolate','receive']
                        assert t['lr']==0x8b4c and (opt,cap,ms)==(258,1024,25)
                        r[3]=QD_DRAIN.get(fault,0 if demand else TIMEOUT)
                        if demand:demand.pop(0)
                        queued.append('timeout' if r[3]==TIMEOUT else 'unexpected')
                    r[0]=0xdead;r[4:13]=[0xdead]*9
                    continue
                if main and rejoin and (size or port==37):
                    assert rejoin==['move','query','release'] and not request_checked
                    assert members==[member_name] and r[1]==base and ptr==base+128
                    assert r[16]==37 and r[17]==member_name and r[22]==TIMEOUT
                    assert direct==['send','receive','timeout'] and not req and not rep
                    if size:
                        assert delivery in ([],['send'],['send','send','receive']) and t['lr']==0x15790
                        assert (opt,size,cap,port,ms,notify)==(17,24,0,0,2000,0)
                        assert not measured
                        index=delivery.count("send")
                        msg=[m[ptr+j] for j in range(0,24,4)]
                        assert msg==[20,24,member_name,0,0,(0x5345,0x5346,0x5347)[index]]
                        delivery.append('send')
                        prefix=('delivery_','second_','third_')[index]
                        r[3]={prefix+'send_error':0x10000003,prefix+'send_timeout':0x10000004}.get(fault,0)
                        if not r[3] and fault!=prefix+'loss':
                            demand.append(msg)
                            if index==1:
                                if fault=='delivery_duplicate':demand.append(msg[:])
                                if fault=='pair_reverse':demand.reverse()
                                if fault=='pair_first_twice':demand[1]=demand[0][:]
                                if fault=='pair_second_twice':demand[0]=demand[1][:]
                                if fault=='pair_none':demand.clear()
                                if fault=='pair_old_tail':demand[1][5]=0x5342
                                if fault=='pair_third':demand.append(demand[0][:])
                            if index==2:
                                if fault=='refill_overtake':demand.reverse()
                                if fault=='refill_replace':demand[0]=demand[1][:]
                                if fault=='refill_replay':demand[1]=demand[0][:]
                                if fault=='refill_old':demand[-1][5]=0x5345
                                if fault=='refill_extra':demand.append(msg[:])
                                if fault=='refill_clear':demand.clear()
                                if fault=='refill_drop_waiting':demand.pop(0)
                        if fault=='pair_scratch' or (fault=='refill_scratch' and index==2):
                            store(ptr,[0xabcdef01]*256)
                    elif ms==250:
                        assert delivery in (['send','send'],['send','send','receive','send'],
                                            ['send','send','receive','send','receive']) and t['lr']==0x15744
                        assert (opt,size,cap,port,notify)==(258,0,1024,37,0)
                        assert [m[ptr+j] for j in (0,4,8,12,20)]==[0,0,U(-1),0,0]
                        assert measured=={2:[],4:[2],5:[2,1]}[len(delivery)]
                        prefix=('delivery_','second_','third_')[delivery.count('receive')]
                        delivery.append('receive')
                        if fault==prefix+'detached':members.remove(member_name)
                        available=bool(demand and demand[0][2] in members)
                        r[3]={prefix+'timeout':TIMEOUT,prefix+'error':0x10004002}.get(fault,0 if available else TIMEOUT)
                        if not r[3]:
                            msg=demand.pop(0)
                            words=[0x1100,msg[1],msg[3],msg[2],0,msg[5]]
                            if fault==prefix+'old_direct':words[5]=0x5342
                            if fault==prefix+'old_queue':words[5]=0x533c
                            if fault==prefix+'set_name':words[3]=37
                            for j in range(6):
                                if fault==prefix+'bad_%d'%j:words[j]^=1
                                if fault not in (prefix+'unwritten',prefix+'skip_%d'%j):
                                    m[ptr+4*j]=words[j]
                            pair_ids.append(m[ptr+20])
                    else:
                        assert delivery==['send','send','receive','send','receive','receive'] and t['lr']==0x1553c
                        assert pair_ids==[0x5345,0x5346,0x5347] and measured==[2,1,0]
                        assert (opt,size,cap,port,ms,notify)==(258,0,1024,37,25,0)
                        r[3]=DELIVERY_ERRORS.get(fault,0 if demand else TIMEOUT)
                        if demand:demand.pop(0)
                        if fault=='delivery_scratch':store(ptr,[0xfeedface]*256)
                        delivery.append('timeout' if r[3]==TIMEOUT else 'unexpected')
                    queue_trace.append(tuple(x[5] for x in demand))
                    r[0]=0xdead;r[4:13]=[0xdead]*9
                    continue
                if main and rechecks and port==37:
                    # One queued message on the detached right is invisible
                    # to the empty set. Keep its queue separate from memory.
                    assert direct==['send'] and isolation is None and not members
                    assert not request_checked and not req and not rep and reply_checked
                    assert answers==delivered==detaches==rechecks==1 and tasks[1]['status']==0
                    assert r[1]==base and ptr==base+128 and t['lr']==0xb65c
                    assert (opt,size,cap,port,ms,notify)==(258,0,1024,37,25,0)
                    assert (r[16],r[17],r[22])==(37,member_name,TIMEOUT)
                    assert len(demand)==(0 if fault=='direct_loss' else 2 if fault=='direct_double' else 1)
                    assert all(msg==[20,24,member_name,0,0,0x5342] for msg in demand)
                    if fault=='iso_reattach':members.append(member_name)
                    readable=bool(demand and member_name in members)
                    isolation=ISO_CODES.get(fault,0 if readable else TIMEOUT)
                    if readable or fault=='iso_leak':
                        msg=demand.pop(0)
                        store(ptr,[0x1100,24,0,msg[2],0,msg[5]])
                    elif fault=='iso_unknown':
                        store(ptr,[0x1100,24,0,991,0,123])
                    elif fault=='iso_steal':demand.pop(0)
                    elif fault=='iso_replace':demand[0][5]=0x533c
                    elif fault=='iso_scratch':
                        store(ptr,[0xfeedface]*256)
                    r[3]=isolation
                    r[0]=0xdead;r[4:13]=[0xdead]*9
                    continue
                if main and rechecks and (size or port==member_name):
                    assert ptr==base+128 and not request_checked and not members and not req and not rep
                    assert tasks[1]['status']==0 and observed==DEPTHS and r[1]==base
                    assert detaches==rechecks==1 and r[17]==member_name
                    if size:
                        assert not demand and not direct and t['lr']==0xb5dc
                        assert (opt,size,cap,port,ms)==(17,24,0,0,2000)
                        msg=[m[ptr+j] for j in range(0,24,4)]
                        assert msg==[20,24,member_name,0,0,0x5342]
                        direct.append('send')
                        r[3]={'direct_send_error':0x10000003,'direct_send_timeout':0x10000004}.get(fault,0)
                        if not r[3] and fault!='direct_loss':
                            demand.append(msg)
                            if fault=='direct_double':demand.append(msg[:])
                    elif ms==250:
                        assert direct==['send'] and t['lr']==0x76d8 and isolation==TIMEOUT
                        assert (opt,size,cap,port)==(258,0,1024,member_name)
                        assert [m[ptr+j] for j in (0,4,8,12,20)]==[0,0,U(-1),0,0]
                        direct.append('receive')
                        r[3]={'direct_rcv_error':0x10004002,'direct_in_set':0x1000400a,
                              'direct_timeout':TIMEOUT}.get(fault,0 if demand else TIMEOUT)
                        if not r[3]:
                            msg=demand.pop(0)
                            words=[0x1100,msg[1],msg[3],msg[2],0,msg[5]]
                            if fault=='direct_stale':words[5]=IDS[-1]
                            if fault=='direct_wrong_port':words[3]=37
                            for j in range(6):
                                if fault=='direct_bad_%d'%j:words[j]^=1
                                if fault not in ('direct_unwritten','direct_skip_%d'%j):m[ptr+4*j]=words[j]
                    else:
                        assert direct==['send','receive'] and t['lr']==0x8b4c
                        assert (opt,size,cap,port,ms)==(258,0,1024,member_name,25)
                        r[3]=DRAIN_ERRORS.get(fault,0 if demand else TIMEOUT)
                        if demand:demand.pop(0)
                        direct.append('timeout' if r[3]==TIMEOUT else 'unexpected')
                    r[0]=0xdead;r[4:13]=[0xdead]*9
                    continue
                if size:
                    assert ms==2000
                    msg=[m[ptr+j] for j in range(0,size,4)]
                    r[3]=0
                    if size==52:
                        assert main and port==201 and msg==[0x80001513,52,310,201,0,3410,1,0x347,0,0x1400,0,0,4]
                        if fault=='set':r[3]=TIMEOUT;continue
                        inherited=True
                        store(ptr,corrupt([0x1200,36,0,201,0,3510,0,0,0],'set'))
                    elif not main and size==36:
                        assert port==501 and inherited and msg==[0x1513,36,801,501,0,3409,0,0,4]
                        if fault=='get':r[3]=TIMEOUT;continue
                        store(ptr,corrupt([0x1200 if fault=='simple' else 0x80001200,40,0,501,0,3509,1,
                                           0 if fault=='null' else 811,0,0x1100],'get'))
                    elif not main:
                        assert not req and not rep and sent==delivered and sent==0
                        assert not port and msg==[0x1513,24,811,502,0,137001]
                        if fault=='send' and active:r[3]=1;continue
                        right=920 if recycle else 1177
                        sent+=1
                        req=corrupt([0x1112,24,0 if active and fault=='noreply' else right,0x347,0,msg[5]],'req')
                    else:
                        assert probe_result==0x10004003 and calls==answers+1 and not port and not rep
                        assert msg==[18,36,right,0,0,137101,0,1,0]
                        if fault=='reply' and active:r[3]=1;continue
                        answers+=1
                        rep=corrupt([0x1200,36,0,502,0]+msg[5:],'rep')
                elif port==37:
                    assert main and (opt,size,cap,ms)==(258,0,1024,25)
                    assert ptr==base+128 and t['lr']==0x7a4c
                    assert released==calls==1 and not answers and probe_result is None
                    assert tuple(read_ids)==IDS and not demand and not req and not rep
                    assert m[base+1152+20]==137101 and m[base+1152+32]==0
                    probe_result=PROBE_CODES.get(fault,0x10004003)
                    if fault in ('late_token','late_unknown'):
                        # A valid extra token or an unrelated header must both fail.
                        store(ptr,[0x1100,24,0,member_name,0,IDS[-1] if fault=='late_token' else 123])
                    elif fault=='probe_scratch':
                        # Overwrite every word of the receive area up to the reply.
                        store(ptr,[0xabadcafe]*256)
                    r[3]=probe_result
                    r[0]=0xdead;r[4:13]=[0xdead]*9
                elif ms==25:
                    assert port==(19 if main else 502)
                    assert calls==answers==delivered==1
                    if main:request_checked=True
                    else:reply_checked=True
                    r[3]=0 if fault==('extra_req' if main else 'extra_rep') else TIMEOUT
                elif ms==50:
                    assert main and port==201
                    r[3]=0 if fault=='timer' else TIMEOUT
                elif main:
                    assert port==19 and ms==6000
                    if fault=='missing':r[3]=TIMEOUT
                    elif req:
                        store(ptr,req);r[3]=0;req=None;received+=1
                    elif tasks[1]['status'] is not None:r[3]=TIMEOUT
                    else:t['pc']=pc
                else:
                    assert port==502 and ms==5000
                    if (fault=='lost' and rep) or (polls and not rep):r[3]=TIMEOUT
                    elif rep:
                        store(ptr,rep);r[3]=0;rep=None;delivered+=1
                    else:t['pc']=pc
            else:raise AssertionError(n)
    raise AssertionError("scheduler budget")

cases={'identity':'pid ppid','signal':'signal','endpoint':'endpoint equal dead',
       'table':'table short handler','ports':'port201','set_port':'set','fork':'fork',
       'client1':'port501 port502 orphan get simple null','client3':'send','client4':'lost missing',
       'client6':'extra_rep','server2':'noreply','server3':'unrecognized bad_slot null_slot reroute mig_error','kernel':'query','members':'members empty unset huge',
       'badset':'bad_set dead_set request_set request_port reply_set task_set',
       'allocate':'allocate no_name dead_port zero_port alias_set alias_req alias_recv alias_reply alias_task',
       'move_error':'move','member':'wrong_member null_member dead_member no_array low unaligned',
       'server4':'reply','wait':'wait wrongpid','timer':'timer','timeout':'stuck',
       'status':'killed','queue':'extra_req'}
errors={fault:L[k] for k,line in cases.items() for fault in line.split()}
for fault,(rc,_) in EXPECT.items():
    if -47<=rc<=-39:
        assert fault not in errors
        errors[fault]=L[dict(p.FAILURES)[rc]]
errors['worker']=0x7ac0
DELIVERY_ERRORS={'delivery_late':0,'delivery_drain_error':0x10004002,
                 'delivery_low':0x4003,'delivery_wrong_timeout':0x10000004}
DELIVERY_ERRORS.update({'delivery_bit_%d'%bit:0x10004003^(1<<bit) for bit in range(32)})
errors.update(dict.fromkeys(DELIVERY_ERRORS,0x15654))
for stop,problems in [
        (0x15798,'delivery_send_error delivery_send_timeout'),
        (0x1579c,'delivery_loss delivery_detached delivery_timeout delivery_error'),
        (0x150b4,'delivery_unwritten'),(0x15214,'delivery_set_name'),
        (0x15650,'delivery_old_direct delivery_old_queue'),(0x15654,'delivery_duplicate')]:
    errors.update(dict.fromkeys(problems.split(),stop))
for field,stop in [(0,0x150b4),(1,0x150b4),(2,0x15214),(3,0x15214),(5,0x15650)]:
    for how in ('skip','bad'):errors['delivery_%s_%d'%(how,field)]=stop
for stop,problems in [
        (0x156dc,'join_error join_after_error join_high'),
        (0x156e0,'join_query_error join_query_high'),
        (0x156e4,'join_no_count join_extra join_huge join_zero join_noop'),
        (0x156e8,'join_no_ptr join_low join_null join_unaligned join_odd join_dead_ptr'),
        (0x156ec,'join_wrong join_dead join_null_name join_set join_alias'),
        (0x156f0,'join_release join_release_high')]:
    errors.update(dict.fromkeys(problems.split(),stop))
ISO_CODES={'iso_leak':0,'iso_unknown':0,'iso_no_write':0,
           'iso_other':0x10004002,'iso_send':0x10000004,'iso_high':0xffffffff,
           'iso_partial':0x4003}
ISO_CODES.update({'iso_bit_%d'%i:0x10004003^(1<<i) for i in range(32)})
errors.update({name:0x7508 if result==0 else 0x750c for name,result in ISO_CODES.items()})
errors.update(iso_reattach=0x7508,iso_steal=0x76e4,iso_replace=0x7698)
DRAIN_ERRORS={'direct_late':0,'direct_drain_error':0x10004002,'direct_drain_short':0x4003}
DRAIN_ERRORS.update({'direct_bit_%d'%i:TIMEOUT^(1<<i) for i in range(32)})
errors.update(dict.fromkeys(('direct_send_error','direct_send_timeout'),0x76e0))
errors.update(dict.fromkeys(('direct_loss','direct_timeout','direct_rcv_error','direct_in_set'),0x76e4))
errors.update(dict.fromkeys(('direct_unwritten','direct_wrong_port'),0x7694))
errors['direct_stale']=0x7698
for field in (0,1,2,3,5):
    for problem in ('bad','skip'):
        errors['direct_%s_%d'%(problem,field)]=0x7698 if field==5 else 0x7694
errors['direct_double']=0x7500
errors.update(dict.fromkeys(DRAIN_ERRORS,0x7500))
errors.update(dict.fromkeys(('detach_error','detach_error_after','detach_high'),0x7a78))
errors.update(dict.fromkeys(('recheck_error','recheck_high'),0x7a7c))
errors.update(dict.fromkeys(('detach_stale','new_member','count_missing','count_large','count_two'),0x7a80))
errors.update({name:0x7a38 if code==0 else 0x7a6c for name,code in PROBE_CODES.items()})
for group,indices,key in [('set',[1,2,3,5,8],'set_port'),('get',[1,2,3,5,6,9],'client1'),
                          ('req',[0,1,3,5],'server2'),('out',[0,1,2,3,5,8],'server3'),
                          ('rep',[0,1,2,3,5,8],'client4')]:
    errors.update({'%s:%d'%(group,k):L[key] for k in indices})

for group,key in [('req','server2'),('out','server3'),('rep','client4')]:
    for change in ('_stale','_ahead'):
        errors[group+change]=L[key]
# Missing A exposes B. Missing B exposes the newly queued C.
# Missing C leaves the queue empty for the third receive.
errors['delivery_loss']=0x15650
for name,stop in list(errors.items()):
    if name.startswith('delivery_') and name not in DELIVERY_ERRORS and name!='delivery_duplicate':
        errors['second_'+name[9:]]=stop
        errors['third_'+name[9:]]=stop
errors.update(second_loss=0x15650,third_loss=0x1579c,delivery_duplicate=0x15650,pair_reverse=0x15650,pair_first_twice=0x15650,
              pair_second_twice=0x15650,pair_none=0x1579c,pair_old_tail=0x15650,pair_third=0x15650)
errors.update(refill_overtake=0x15650,refill_replace=0x15650,refill_replay=0x15650,
              refill_old=0x15650,refill_extra=0x15654,refill_clear=0x1579c,refill_drop_waiting=0x15650)
# The new measurement catches missing or excess messages before B.
for name in ('second_loss','third_loss','delivery_duplicate','pair_third',
             'refill_extra','refill_clear','refill_drop_waiting'):
    errors[name]=0x156fc
DEPTH_RETURNS={'depth_error':17,'depth_high':0x80000000,'depth_all':U(-1)}
DEPTH_WIDTHS={'depth_zero_width':0,'depth_short':9,'depth_long':11,'depth_bad_width':U(-1)}
DEPTH_VALUES={'depth_zero':0,'depth_one':1,'depth_three':3,'depth_max':U(-1)}
DEPTH_VALUES.update({'depth_bit_%d'%i:2^(1<<i) for i in range(32)})
for key,want in [('one_',1),('zero_',0)]:
    for data in (DEPTH_RETURNS,DEPTH_WIDTHS):
        data.update({key+k[6:]:v for k,v in data.items() if k.startswith('depth_')})
    DEPTH_VALUES.update({key+'bit_%d'%i:want^(1<<i) for i in range(32)})
    DEPTH_VALUES[key+'stale']=want+1
    DEPTH_VALUES[key+'max']=U(-1)
    errors[key+'unwritten']=0x156fc
errors.update(one_lost=0x1579c,one_late=0x156fc,zero_late=0x15654)
errors.update(dict.fromkeys(DEPTH_RETURNS,0x15af8))
for prefix in ('depth_','one_','zero_'):
    DEPTH_WIDTHS.update({prefix+'length_%d'%i:10^(1<<i) for i in range(32)})
errors.update({k:0x156f8 if v<10 else 0x15b18 for k,v in DEPTH_WIDTHS.items()})
errors.update(dict.fromkeys(DEPTH_VALUES,0x156fc))
errors.update(depth_unwritten=0x156fc,depth_late=0x156fc,depth_swap=0x15650,depth_lost=0x1579c)
FINAL_COUNTS={'final_count_%d'%i:1^(1<<i) for i in range(32)}
FINAL_NAMES={'final_name_%d'%i:member for i,member in enumerate([0,U(-1),37,0x347])}
errors.update(dict.fromkeys(FINAL_COUNTS,0x156e4))
errors.update(dict.fromkeys(FINAL_NAMES,0x156ec))
for stop,problems in [
        (0x156e0,'final_error final_high final_max'),
        (0x156e4,'final_no_count final_detached final_extra'),
        (0x156e8,'final_no_ptr final_low final_null final_odd final_unaligned final_bad'),
        (0x156ec,'final_other'),
        (0x156f0,'final_release final_release_high')]:
    errors.update(dict.fromkeys(problems.split(),stop))
REPEAT_DRAIN={'repeat_drain_bit_%d'%i:TIMEOUT^(1<<i) for i in range(32)}
REPEAT_DRAIN.update({'repeat_short':0x4003,'repeat_drain_error':0x10004002})
errors.update(dict.fromkeys(REPEAT_DRAIN,0x15654))
for stop,problems in [
        (0x15798,'repeat_send repeat_send_timeout'),
        (0x1579c,'repeat_race_loss repeat_timeout repeat_error repeat_detached'),
        (0x150b4,'repeat_unwritten'),(0x15214,'repeat_set_name'),
        (0x15650,'repeat_old_direct repeat_old_set'),(0x15654,'repeat_during_probe'),
        (0x156fc,'repeat_loss repeat_duplicate repeat_late repeat_race_double repeat_after_probe'),
        (0x15650,'repeat_race_swap')]:
    errors.update(dict.fromkeys(problems.split(),stop))
for field,stop in [(0,0x150b4),(1,0x150b4),(2,0x15214),(3,0x15214),(5,0x15650)]:
    errors['repeat_skip_%d'%field]=stop
    for bit in range(32):errors['repeat_flip_%d_%d'%(field,bit)]=stop
RC_COUNTS={'rc_count_%d'%i:1^(1<<i) for i in range(32)}
RC_NAMES={'rc_name_%d'%i:member for i,member in enumerate([0,U(-1),37,0x347])}
errors.update(dict.fromkeys(RC_COUNTS,0x156e4))
errors.update(dict.fromkeys(RC_NAMES,0x156ec))
for stop,problems in [
        (0x156e0,'rc_query rc_qhigh rc_qmax'),
        (0x156e4,'rc_extra rc_detach rc_unwritten'),
        (0x156e8,'rc_low rc_null rc_odd rc_half rc_bad rc_no_ptr'),
        (0x156ec,'rc_other'),
        (0x156f0,'rc_release rc_rhigh')]:
    errors.update(dict.fromkeys(problems.split(),stop))
AGAIN_COUNTS={'again_count_%d'%i:1^(1<<i) for i in range(32)}
AGAIN_NAMES={'again_name_%d'%i:member for i,member in enumerate([0,U(-1),37,0x347])}
errors.update(dict.fromkeys(AGAIN_COUNTS,0x156e4))
errors.update(dict.fromkeys(AGAIN_NAMES,0x156ec))
for stop,problems in [
        (0x156dc,'again_move again_after again_high'),
        (0x156e0,'again_query again_qhigh again_qmax'),
        (0x156e4,'again_extra again_noop again_unwritten'),
        (0x156e8,'again_low again_null again_odd again_half again_bad again_no_ptr'),
        (0x156ec,'again_other'),
        (0x156f0,'again_release again_rhigh')]:
    errors.update(dict.fromkeys(problems.split(),stop))
DC_COUNTS={'dc_count_%d'%i:1<<i for i in range(32)}
DC_COUNTS['dc_max']=U(-1)
DC_ERRORS={'dc_error':15,'dc_high':0x80000000,'dc_bad':U(-1)}
errors.update(dict.fromkeys(DC_COUNTS,0x7a80))
errors.update(dict.fromkeys(DC_ERRORS,0x7a7c))
errors.update(dict.fromkeys(('dc_unwritten','dc_rejoin','dc_other','dc_both'),0x7a80))
IC_COUNTS={'ic_count_%d'%i:1<<i for i in range(32)}
IC_COUNTS['ic_max']=U(-1)
IC_ERRORS={'ic_error':15,'ic_error_member':5,'ic_high':0x80000000,'ic_bad':U(-1)}
errors.update(dict.fromkeys(IC_COUNTS,0x7a80))
errors.update(dict.fromkeys(IC_ERRORS,0x7a7c))
errors.update(dict.fromkeys(('ic_unwritten','ic_rejoin','ic_other','ic_both'),0x7a80))
errors.update(ic_loss=0x156fc,ic_double=0x156fc,ic_swap=0x7698)
QD_COUNTS={'qd_count_%d'%i:1<<i for i in range(32)}
QD_ISO={'qd_leak':0,'qd_other_error':0x10004002,'qd_low':0x4003}
QD_DRAIN={'qd_late':0,'qd_error':0x10004002,'qd_short':0x4003}
for i in range(32):
    QD_ISO['qd_iso_bit_%d'%i]=TIMEOUT^(1<<i)
    QD_DRAIN['qd_drain_bit_%d'%i]=TIMEOUT^(1<<i)
errors.update(dict.fromkeys(QD_COUNTS,0x7a80))
errors.update({name:0x7508 if rc==0 else 0x750c for name,rc in QD_ISO.items()})
errors.update(dict.fromkeys(QD_DRAIN,0x7500))
for stop,problems in [
        (0x76e0,'qd_send qd_send_timeout'),
        (0x7a78,'qd_move qd_move_after qd_move_high'),
        (0x7a7c,'qd_query qd_query_high'),
        (0x7a80,'qd_unwritten qd_stale qd_other'),
        (0x7508,'qd_reattach'),
        (0x76e4,'post_loss qd_receive qd_in_set qd_timeout'),
        (0x7694,'qd_wrong_port qd_no_header'),
        (0x7698,'qd_old qd_replay'),
        (0x156fc,'post_double'),(0x7500,'between_arrival'),(0x7698,'post_swap'),
        (0x156fc,'dd_race_loss dd_race_double qd_steal probe_double'),
        (0x15b28,'qd_loss qd_double'),(0x156fc,'dd_no_send dd_extra_send dd_arrival')]:
    errors.update(dict.fromkeys(problems.split(),stop))
for field in (0,1,2,3,5):
    for prefix in ('qd_skip_','qd_bad_'):
        errors[prefix+str(field)]=0x7698 if field==5 else 0x7694
errors.update(dict.fromkeys(('post_during_query','post_during_release','post_two_arrivals'),0x15708))
DD_VALUES={}
DD_WIDTHS={}
DD_RETURNS={}
for prefix,want in [('before_',1),('after_',1),('isolated_',1),('received_',0),('empty_',0),
                    ('rsent_',1),('rread_',0),('rdone_',0),('post_',0)]:
    DD_VALUES.update({prefix+'bit_%d'%i:want^(1<<i) for i in range(32)})
    DD_VALUES[prefix+'max']=U(-1)
    DD_VALUES[prefix+'two']=2
    DD_WIDTHS.update({prefix+k:v for k,v in [('short',9),('long',11),('zero',0),('wide',U(-1))]})
    DD_RETURNS.update({prefix+k:v for k,v in [('error',17),('high',0x80000000),('bad',U(-1))]})
    errors[prefix+'unwritten']=0x1570c if prefix=='post_' else 0x156fc
DD_VALUES.update({'post_near_%d'%bit:U(-1)^(1<<bit) for bit in range(32)})
for key,value in DD_VALUES.items():
    if key.startswith('post_'):
        errors[key]=0x1570c if value==U(-1) else 0x15708
    else:
        errors[key]=0x156fc
for prefix in ('before_','after_','isolated_','received_','empty_','rsent_','rread_','rdone_','post_'):
    DD_WIDTHS.update({prefix+'length_%d'%i:10^(1<<i) for i in range(32)})
# Multiple faults in the same sample test the order of the checks.
DD_WIDTHS.update(post_short_stale=9,post_long_stale=11,post_error_short=9,post_error_long=11)
DD_VALUES.update(post_short_stale=U(-1),post_long_stale=U(-1))
DD_RETURNS.update(post_error_short=17,post_error_long=17)
errors.update({k:0x156f8 if v<10 else 0x15b18 for k,v in DD_WIDTHS.items()})
errors.update(dict.fromkeys(DD_RETURNS,0x15af8))
QM_COUNTS={'qm_count_%d'%i:1^(1<<i) for i in range(32)}
QM_NAMES={'qm_name_%d'%i:member for i,member in enumerate([0,U(-1),37,0x347,19,310])}
errors.update(dict.fromkeys(QM_COUNTS,0x156e4))
errors.update(dict.fromkeys(QM_NAMES,0x156ec))
for stop,problems in [
        (0x156e0,'qm_query qm_high qm_max'),
        (0x156e4,'qm_extra qm_lost qm_unwritten'),
        (0x156e8,'qm_low qm_null qm_odd qm_half qm_bad qm_no_ptr'),
        (0x156ec,'qm_swapped'),
        (0x156f0,'qm_release qm_release_high')]:
    errors.update(dict.fromkeys(problems.split(),stop))
PD_VALUES={'pd_count_%d'%bit:1^(1<<bit) for bit in range(32)}
PD_VALUES.update(pd_two=2,pd_max=U(-1),pd_short_stale=U(-1),pd_long_stale=U(-1))
PD_WIDTHS={'pd_width_%d'%bit:10^(1<<bit) for bit in range(32)}
PD_WIDTHS.update(pd_short=9,pd_long=11,pd_zero=0,pd_wide=U(-1),
                 pd_short_stale=9,pd_long_stale=11,pd_error_short=9,pd_error_long=11)
PD_RETURNS=dict(pd_error=17,pd_high=0x80000000,pd_bad=U(-1),pd_error_short=17,pd_error_long=17)
errors.update(dict.fromkeys(PD_VALUES,0x15890))
errors.update(dict.fromkeys(('pd_unwritten','pd_query_loss','pd_query_double',
                             'pd_release_loss','pd_release_double'),0x15890))
errors.update({k:0x156f8 if v<10 else 0x15b18 for k,v in PD_WIDTHS.items()})
errors.update(dict.fromkeys(PD_RETURNS,0x15af8))
errors['pd_release_swap']=0x7698
AD_VALUES={'ad_count_%d'%bit:1^(1<<bit) for bit in range(32)}
AD_VALUES.update(ad_two=2,ad_max=U(-1),ad_short_stale=U(-1),ad_long_stale=U(-1))
AD_WIDTHS={'ad_width_%d'%bit:10^(1<<bit) for bit in range(32)}
AD_WIDTHS.update(ad_short=9,ad_long=11,ad_zero=0,ad_wide=U(-1),
                 ad_short_stale=9,ad_long_stale=11,ad_error_short=9,ad_error_long=11)
AD_RETURNS=dict(ad_error=17,ad_high=0x80000000,ad_bad=U(-1),ad_error_short=17,ad_error_long=17)
errors.update(dict.fromkeys(AD_VALUES,0x15b28))
errors['ad_unwritten']=0x15b28
errors['ad_query_loss']=errors['ad_query_double']=0x156fc
errors.update({k:0x156f8 if v<10 else 0x15b18 for k,v in AD_WIDTHS.items()})
errors.update(dict.fromkeys(AD_RETURNS,0x15af8))
errors['ad_query_swap']=0x7698
PR_VALUES={'pr_count_%d'%bit:1^(1<<bit) for bit in range(32)}
PR_VALUES.update(pr_two=2,pr_max=U(-1),pr_short_stale=U(-1),pr_long_stale=U(-1))
PR_WIDTHS={'pr_width_%d'%bit:10^(1<<bit) for bit in range(32)}
PR_WIDTHS.update(pr_short=9,pr_long=11,pr_zero=0,pr_wide=U(-1),
                 pr_short_stale=9,pr_long_stale=11,pr_error_short=9,pr_error_long=11)
PR_RETURNS=dict(pr_error=17,pr_high=0x80000000,pr_bad=U(-1),pr_error_short=17,pr_error_long=17)
errors.update(dict.fromkeys(PR_VALUES,0x156fc))
errors['pr_unwritten']=0x156fc
errors['pr_early_loss']=errors['pr_early_double']=0x156fc
errors.update({k:0x156f8 if v<10 else 0x15b18 for k,v in PR_WIDTHS.items()})
errors.update(dict.fromkeys(PR_RETURNS,0x15af8))
errors['pr_early_swap']=0x7698

# The first depth after timeout has its own count stop.
for key in tuple(errors):
    if key in ('dd_race_loss','dd_race_double','qd_steal','probe_double') or key.startswith('isolated_') and errors[key]==0x156fc:
        errors[key]=0x158c4
class TestChildFollowGate126(unittest.TestCase):
    def test_stage_readback(self):
        import tempfile, pathlib, verify126
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder).resolve()
            (root/'s126').mkdir()
            (root/'s126').chmod(0o755)
            (root/'sbin').mkdir()
            reference = b'synthetic supervisor reference for offline testing only'
            (root/'expected-08-shell').write_bytes(reference)
            (root/'sbin'/'launchd').write_bytes(reference)
            manifest = []
            for name,mode,expected in verify126.INSTALLED:
                path = root/'s126'/name
                data = (name.encode('ascii') + b'.') * 32
                path.write_bytes(data)
                path.chmod(int(mode,8))
                manifest.append((name,mode,hashlib.sha256(data).hexdigest()))
            with patch.object(verify126,'PACKAGE',str(root)), patch.object(verify126,'REFERENCE',hashlib.sha256(reference).hexdigest()), patch.object(verify126,'ROOT',str(root)), patch.object(verify126,'INSTALLED',manifest), patch.object(prep.fm,'out'):
                verify126.readback()
                for name,mode,digest in manifest:
                    path = root/'s126'/name
                    data = path.read_bytes()
                    path.write_bytes(data[:-1]+b'X')
                    with self.assertRaisesRegex(ValueError,'readback mismatch'):
                        verify126.readback()
                    self.assertNotEqual(path.read_bytes(),data)
                    path.write_bytes(data)
                    path.chmod(int(mode,8)|2)
                    with self.assertRaisesRegex(ValueError,'mode'):
                        verify126.readback()
                    path.chmod(int(mode,8))
                    other = root/name
                    path.rename(other)
                    with self.assertRaises(OSError):
                        verify126.readback()
                    path.symlink_to(other)
                    with self.assertRaises(ValueError):
                        verify126.readback()
                    path.unlink()
                    other.rename(path)
                verify126.readback()

    def test_manifest(self):
        import pathlib, verify126
        pkg=pathlib.Path(verify126.PACKAGE)
        self.assertEqual(verify126.INSTALLED,(
            ('c.sh','0644',hashlib.sha256((pkg/'c_126.sh').read_bytes()).hexdigest()),
            ('launchd-checkpoint','0755','d4681dcb266d959dc733c581f96e0e8b5aef485910972db91ea689a38d338081'),
            ('libbsm.dylib','0755',dict(prep.FILES)['s36/libbsm.dylib'])))
        self.assertEqual(verify126.REFERENCE,'4459718d356c8d02e2b666402a6780f7c9ceb714e1fc9aef374e3366556362d9')

    def test_image(self):
        self.assertEqual(len(CODE),979)
        self.assertEqual(prep.digest(CODE.__getitem__,CODE),prep.AFTER)
        self.assertEqual(CODE[0x7ab8],0x41823bf8)
        self.assertEqual(CODE[p.SUCCESS],0)
        self.assertEqual(set(SITES),{a for a,x in CODE.items() if x==0x44000002})
        self.assertFalse(set(CODE).intersection(prep.prev.TRAPS))
    def test_route(self):
        self.assertEqual(p.REQUEST,137001)
        self.assertEqual(CODE[0x208c],0x4c9e0020)
        self.assertEqual(CODE[0x2010],0x409e0020)
        self.assertEqual(CODE[0x2058],0x2c021f44)
        self.assertEqual(CODE[0x2060],0x4bfffee5)
        self.assertEqual(CODE[0x7ae4],0)
        self.assertEqual(CODE[0xa438],0)
        self.assertFalse(set(CODE).intersection((0x665c,0x6f10,0x93f0)))
        for pc in (0x1e94,0xb6e0,0xb7d4,0xb8d8,0xa420,0xa424,0xa428,0xa42c,0xa430,0xa434):
            self.assertEqual(CODE[pc],0)
        for pc,stub in ((0xb724,0x1b3b4),(0xb774,0x1b414),(0xb908,0x1b3d4),(0xb948,0x1b9b4)):
            self.assertEqual(CODE[pc],0x48000001|(stub-pc))
        self.assertEqual(CODE[0xb818],0x38900000)
        self.assertEqual(CODE[0xb82c],0x3800ffff)
        self.assertEqual(CODE[0xb830],0x9001003c)
        self.assertEqual(CODE[0xb834],0x93e10038)
        self.assertEqual([L[k] for _,k in p.FAILURES],list(range(0xb79c,0xb7cc,4)))
        self.assertEqual(CODE[0xb828],0x9421fee0)
        self.assertEqual(CODE[0xb978],0x38210120)
        self.assertEqual(CODE[0x1e94],0)
        self.assertEqual(CODE[0xb904],0x38910000)
        self.assertEqual(p.SUCCESS,0x158cc)
        self.assertEqual(CODE[0xb970],0x214a0002)
        self.assertEqual(CODE[0xb7cc],0x73aa0001)
        self.assertEqual(CODE[0x1e98],0x395d5339)
        self.assertEqual(CODE[0x93f4],0x3940533b)
        self.assertEqual(CODE[0x1efc],0x395d5337)
        self.assertEqual(CODE[0x93fc],0x2c1d0003)
        self.assertEqual(CODE[0xa418],0x2c1d0006)
        self.assertEqual(CODE[L['advance']],0x3bbd0001)
    def test_probe(self):
        self.assertEqual(L['probe_empty'],0x7a40)
        self.assertEqual(L['unexpected_message'],0x7a38)
        self.assertEqual(L['probe_error'],0x7a6c)
        self.assertEqual(CODE[0x7a40],0x38f00000)
        self.assertEqual(CODE[0x7a44],0x39000019)
        self.assertEqual(CODE[0x7a48],0x480000bd)
        self.assertEqual(CODE[0x7a58],0x7c03b000)
        self.assertEqual(CODE[0xa424],0)
        for fault in ('','probe_scratch','late_token','late_unknown','late_no_write',
                      'other_error','send_timeout','low_bits','all_ones','no_enqueue3','remains'):
            with self.subTest(fault=fault):
                log={}
                got,_=machine(fault,5,trace=log)
                self.assertEqual(got,errors.get(fault,0x158cc))
                if fault in ('no_enqueue3','remains'):
                    self.assertIsNone(log['probe'])
                else:self.assertEqual(log['probe'],PROBE_CODES.get(fault,0x10004003))
                self.assertEqual(log['replies'],int(got==0x158cc))
                self.assertEqual(log['child'],0 if got==0x158cc else 4)
    def test_detach(self):
        self.assertEqual(CODE[0xa420],0)
        self.assertEqual(CODE[0xb634],0x48000001|(p.MOVE-0xb634))
        self.assertEqual(CODE[0xb694],0x48000001|(p.QUERY-0xb694))
        self.assertEqual(CODE[0xb630],0x38a00000)
        self.assertTrue(set(CODE).isdisjoint(range(0x7ba0,0x7bfc,4)))
        if REAL:self.assertEqual(REAL.word(0x7a18),0x40be0188)
        for fault,counts in [('',(2,4)),('zero_pointer_noise',(2,4)),
                             ('detach_error',(1,0)),('recheck_error',(1,1)),
                             ('detach_stale',(1,1)),('count_missing',(1,1)),
                             ('extra_rep',(0,0)),('killed',(0,0)),
                             ('late_token',(0,0)),('extra_req',(2,4))]:
            with self.subTest(fault=fault):
                log={}
                got,_=machine(fault,5,trace=log)
                self.assertEqual(got,errors.get(fault,0x158cc))
                self.assertEqual((log['detaches'],log['rechecks']),counts)
                if got==0x158cc:
                    self.assertEqual(log['members'],[0x447] if log['restored'] else [])
                    self.assertEqual(log['lr'],0xa40c)
    def test_refill(self):
        for fault,stop,depths,ids in [
                ('',0x158cc,[0,1,2,1,2,1,0],[0x5339,0x533b,0x533c]),
                ('overtake',0xb7c4,[0,1,2,1,2],[0x5339,0x533c]),
                ('repeat_waiting',0xb7c4,[0,1,2,1,2,1],[0x5339,0x533b,0x533b]),
                ('no_enqueue3',0xb7bc,[0,1,2,1,1],[0x5339]),
                ('remains',0xb7c8,[0,1,2,1,2,1,1],[0x5339,0x533b,0x533c])]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual(log['depths'],depths)
                self.assertEqual(log['ids'],ids)
                self.assertEqual(log['replies'],0 if fault else 1)
                self.assertEqual(log['child'],4 if fault else 0)
                if not fault:self.assertEqual(log['lr'],0xa40c)
    def test_direct(self):
        self.assertEqual(CODE[0x7a84],0)
        self.assertEqual(CODE[0x158cc],0)
        self.assertEqual(CODE[0x76cc],0x38f10000)
        self.assertEqual(CODE[0x8b40],0x4800cc64)
        for fault,path in [('',3),('detach_stale',0),('count_missing',0),
                           ('wrongpid',0),('extra_rep',0),('direct_send_timeout',1),
                           ('direct_loss',2),('direct_skip_5',2),('direct_wrong_port',2),
                           ('direct_double',3),('direct_drain_short',3),('extra_req',3)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],errors.get(fault,0x158cc))
                self.assertEqual(len(log['direct']),path)
                if path:
                    self.assertEqual(log['child'],0)
                    self.assertEqual(log['members'],[0x447] if log['restored'] else [])
                if path==3:
                    self.assertEqual(log['direct'][-1],'unexpected' if fault.startswith('direct_') else 'timeout')
    def test_isolation(self):
        self.assertEqual(CODE[0x7504],0)
        self.assertEqual(CODE[0x76b0],0)
        self.assertEqual(CODE[0x15ae0],0x38f00000)
        self.assertEqual(CODE[0xb654],0x39000019)
        self.assertEqual(CODE[0xb660],0x7c03b000)
        self.assertEqual(L['direct_ready'],0x76b4)
        if REAL:self.assertEqual(REAL.word(0xb648),0)
        for fault,stop,rc,n in [
                ('',0x158cc,TIMEOUT,3),('iso_scratch',0x158cc,TIMEOUT,3),
                ('detach_stale',0x7a80,None,0),('direct_send_error',0x76e0,None,1),
                ('iso_leak',0x7508,0,1),('iso_reattach',0x7508,0,1),
                ('iso_no_write',0x7508,0,1),('iso_unknown',0x7508,0,1),
                ('iso_send',0x750c,0x10000004,1),('iso_partial',0x750c,0x4003,1),
                ('iso_steal',0x76e4,TIMEOUT,2),('iso_replace',0x7698,TIMEOUT,2),
                ('direct_double',0x7500,TIMEOUT,3),('extra_req',0x7b8c,TIMEOUT,3)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual(log['isolation'],rc)
                self.assertEqual(len(log['direct']),n)
                self.assertEqual(log['child'],0)
                self.assertEqual(log['probe'],TIMEOUT)
                if stop==0x158cc:
                    self.assertEqual(log['lr'],0xa40c)
                    self.assertEqual(log['direct'],['send','receive','timeout'])
    def test_rejoin(self):
        self.assertEqual(CODE[0x7510],0)
        for pc,stub in ((0x15560,p.MOVE),(0x15588,p.QUERY),(0x156cc,p.RELEASE)):
            self.assertEqual(CODE[pc],0x48000001|(stub-pc))
        if REAL:
            for guard in (0x15550,0x156c0,0x7ac8,0x7ad0):
                self.assertEqual(REAL.word(guard),0)
        for fault,steps in [('',3),('join_reuse',3),('join_error',1),('join_noop',2),
                            ('join_query_error',2),('join_wrong',2),('join_release',3),
                            ('direct_loss',0),('iso_leak',0),('direct_double',0),('extra_req',3)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],errors.get(fault,0x158cc))
                self.assertEqual(log['rejoin'],['move','query','release'][:steps])
                if steps:
                    self.assertEqual(log['direct'],['send','receive','timeout'])
                    self.assertEqual(log['child'],0)
                if fault in ('','join_reuse'):
                    self.assertEqual(log['members'],[0x447] if log['restored'] else [])
                    self.assertEqual(log['lr'],0xa40c)
    def test_delivery(self):
        self.assertEqual(CODE[0x7acc],0)
        self.assertEqual(CODE[0x15738],0x38f00000)
        self.assertEqual(CODE[0x15970],0x38f00000)
        if REAL:
            for guard in (0x15760,0x1571c,0x15090,0x151f4,0x15520,0x15644):
                self.assertEqual(REAL.word(guard),0)
        for fault,stop,count in [
                ('',0x158cc,7),('delivery_scratch',0x158cc,7),
                ('join_noop',0x156e4,0),('join_release',0x156f0,0),
                ('delivery_send_timeout',0x15798,1),('delivery_detached',0x1579c,3),
                ('delivery_skip_1',0x150b4,3),('delivery_set_name',0x15214,3),
                ('delivery_old_direct',0x15650,3),('delivery_duplicate',0x156fc,4),
                ('delivery_wrong_timeout',0x15654,7),('extra_req',0x7b8c,7)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual(len(log['delivery']),count)
                if count:
                    self.assertEqual(log['rejoin'],['move','query','release'])
                if count==7:
                    self.assertEqual(log['delivery'][-1],'unexpected' if stop==0x15654 else 'timeout')
                if stop==0x158cc:self.assertEqual(log['lr'],0xa40c)
    def test_order(self):
        self.assertEqual(CODE[0x7ad0],0)
        if REAL:
            for guard in (0x7cc0,0x158e0,0x1595c):
                self.assertEqual(REAL.word(guard),0)
        a,b,c=0x5345,0x5346,0x5347
        for fault,stop,ids,steps in [
                ('',0x158cc,[a,b,c],7),('pair_scratch',0x158cc,[a,b,c],7),
                ('join_wrong',0x156ec,[],0),('second_send_error',0x15798,[],2),
                ('delivery_loss',0x15650,[b],3),('second_loss',0x156fc,[a],4),
                ('pair_reverse',0x15650,[b],3),('pair_first_twice',0x15650,[a,a],5),
                ('pair_second_twice',0x15650,[b],3),('pair_old_tail',0x15650,[a,0x5342],5),
                ('second_skip_5',0x15650,[a,0],5),('second_skip_1',0x150b4,[a,b],5),
                ('second_detached',0x1579c,[a],5),('second_set_name',0x15214,[a,b],5),
                ('pair_none',0x1579c,[],3),('pair_third',0x156fc,[a],4)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual(log['pair_ids'],ids)
                self.assertEqual(len(log['delivery']),steps)
                if stop==0x158cc:
                    self.assertEqual(log['delivery'],['send','send','receive','send','receive','receive','timeout'])
                    self.assertEqual(log['lr'],0xa40c)
    def test_refill_after_rejoin(self):
        self.assertEqual(CODE[0x7cc4],0)
        if REAL:self.assertEqual(REAL.word(0x159a4),0)
        a,b,c=0x5345,0x5346,0x5347
        for fault,stop,ids,steps in [
                ('',0x158cc,[a,b,c],7),('refill_scratch',0x158cc,[a,b,c],7),
                ('third_send_error',0x15798,[a],4),('third_send_timeout',0x15798,[a],4),
                ('refill_overtake',0x15650,[a,c],5),('refill_replace',0x15650,[a,c],5),
                ('refill_replay',0x15650,[a,b,b],6),('refill_old',0x15650,[a,b,a],6),
                ('third_loss',0x156fc,[a],4),('refill_extra',0x156fc,[a],4),
                ('third_skip_5',0x15650,[a,b,0],6),('third_set_name',0x15214,[a,b,c],6),
                ('refill_clear',0x156fc,[a],4),('refill_drop_waiting',0x156fc,[a],4)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual(log['pair_ids'],ids)
                self.assertEqual(len(log['delivery']),steps)
                self.assertEqual(log['queue_trace'][:3],[(a,),(a,b),(b,)])
                if stop==0x158cc:
                    self.assertEqual(log['queue_trace'],[(a,),(a,b),(b,),(b,c),(c,),(),()])
                    self.assertEqual(log['lr'],0xa40c)
    def test_rejoin_depth(self):
        self.assertEqual(CODE[0x7cc8],0)
        self.assertEqual(CODE[0x15a78],0x48000001|(p.ATTR-0x15a78))
        if REAL:
            for guard in (0x7cc4,0x159ec,0x15a64,0x15bac,0x156f0):
                self.assertEqual(REAL.word(guard),0)
        for fault,stop,depths,steps in [
                ('',0x158cc,[2,1,0],7),('depth_noise',0x158cc,[2,1,0],7),
                ('third_send_error',0x15798,[],4),('pair_reverse',0x15650,[],3),
                ('second_loss',0x156fc,[1],4),('refill_clear',0x156fc,[0],4),
                ('refill_extra',0x156fc,[3],4),('depth_error',0x15af8,[2],4),
                ('depth_long',0x15b18,[2],4),('depth_unwritten',0x156fc,[2],4),
                ('depth_three',0x156fc,[2],4),('depth_swap',0x15650,[2],5),
                ('depth_lost',0x1579c,[2],5),('depth_late',0x156fc,[2,2],5)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual(log['measured'],depths)
                self.assertEqual(len(log['delivery']),steps)
                if stop in (0x15af8,0x156f8,0x15b18,0x156fc):
                    self.assertEqual(log['pair_ids'],[0x5345,0x5346,0x5347][:len(depths)])
                    self.assertEqual(log['lr'],0x15a7c)
                if stop==0x158cc:self.assertEqual(log['lr'],0xa40c)
    def test_rejoin_drain(self):
        self.assertEqual(CODE[0x7ccc],0)
        self.assertEqual(CODE[0x159b8],0)
        for fault,stop,depths,steps in [
                ('one_noise',p.SUCCESS,[2,1,0],7),('zero_noise',p.SUCCESS,[2,1,0],7),
                ('one_error',0x15af8,[2,1],5),('one_short',0x156f8,[2,1],5),
                ('one_unwritten',0x156fc,[2,1],5),('one_stale',0x156fc,[2,1],5),
                ('one_lost',0x1579c,[2,1],6),('one_late',0x156fc,[2,1,1],6),
                ('zero_late',0x15654,[2,1,0],7),('zero_error',0x15af8,[2,1,0],6),
                ('zero_long',0x15b18,[2,1,0],6),('zero_unwritten',0x156fc,[2,1,0],6),
                ('zero_stale',0x156fc,[2,1,0],6)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual(log['measured'],depths)
                self.assertEqual(len(log['delivery']),steps)
                self.assertEqual(log['pair_ids'],[0x5345,0x5346,0x5347][:len(depths)])
                if stop in (0x15af8,0x156f8,0x15b18,0x156fc):
                    self.assertEqual(log['lr'],0x15a7c)
                if stop==p.SUCCESS:self.assertEqual(log['lr'],0xa40c)
    def test_confirmation(self):
        self.assertEqual(CODE[0x7cd0],0)
        self.assertEqual(L['rejoin_confirm'],0x1514c)
        self.assertEqual(L['rejoin_phase'],0x15154)
        if REAL:
            self.assertEqual(REAL.word(0x669c),0x48000014)
            self.assertEqual(REAL.word(0x15148),0)
        for fault,steps in [('',2),('final_reuse',2),('final_error',1),('final_no_ptr',1),
                ('final_no_count',1),('final_other',1),('final_release',2),('final_extra',1),
                ('final_detached',1),('zero_late',0),('one_late',0),('extra_req',2),('worker',2)]:
            with self.subTest(fault=fault):
                log={}
                got=machine(fault,5,trace=log)[0]
                self.assertEqual(got,errors.get(fault,p.SUCCESS))
                self.assertEqual(log['confirm'],['query','release'][:steps])
                self.assertEqual(log['child'],0)
                self.assertEqual(log['replies'],1)
                if steps:
                    self.assertEqual(log['delivery'][-1],'timeout')
                    self.assertEqual(log['measured'],[2,1,0])
                if got==p.SUCCESS:self.assertEqual(log['lr'],0xa40c)
                if steps==1:self.assertEqual(log['lr'],0x1558c)
                if fault=='final_release':self.assertEqual(log['lr'],0x156d0)
    def test_queued_detach(self):
        self.assertEqual(CODE[0x66a0],0)
        self.assertEqual(L['queued_sent'],0x15ac8)
        self.assertEqual(L['queued_removed'],0x15ad4)
        self.assertEqual(L['queued_done'],0x15ae8)
        if REAL:
            self.assertEqual(REAL.word(0x15ac4),0x48000038)
            self.assertEqual(REAL.word(0x669c),0x48000014)
        path=['send','detach','query','isolate','receive','timeout']
        for fault,n in [('',6),('qd_noise',6),('qd_scratch',6),('final_release',0),
                        ('qd_send',1),('qd_move',2),('qd_stale',3),('qd_query',3),
                        ('qd_unwritten',3),('qd_leak',4),('qd_low',4),('qd_old',5),
                        ('qd_loss',2),('qd_steal',4),('qd_double',2),('qd_skip_5',5),
                        ('qd_late',6),('extra_req',6),('worker',6)]:
            with self.subTest(fault=fault):
                log={}
                got=machine(fault,5,trace=log)[0]
                self.assertEqual(got,errors.get(fault,p.SUCCESS))
                expected=path[:n]
                if got==0x7500:expected[-1]='unexpected'
                self.assertEqual(log['queued'],expected)
                self.assertEqual(log['confirm'],['query','release'])
                self.assertEqual(log['measured'],[2,1,0])
                self.assertEqual(log['child'],0)
                self.assertEqual(log['replies'],1)
                if got==p.SUCCESS:
                    self.assertEqual(log['members'],[0x447] if log['restored'] else [])
                    self.assertEqual(log['lr'],0xa40c)
    def test_detach_depth(self):
        self.assertEqual(CODE[0x66a4],0)
        self.assertEqual(L['depth_dispatch'],0x15160)
        self.assertEqual(L['queued_before'],0x15978)
        self.assertEqual(L['queued_after'],0x155c4)
        self.assertEqual(L['queued_empty'],0x15658)
        if REAL:
            self.assertEqual(REAL.word(0x158cc),0)
            self.assertEqual(REAL.word(0x669c),0x48000014)
        for fault,depths,n in [
                ('',[1,1,1,0,0],6),('qd_send',[],1),('qd_move',[1],2),('qd_query',[1],3),
                ('dd_no_send',[0],1),('dd_extra_send',[2],1),('before_error',[1],1),
                ('before_unwritten',[1],1),('before_noise',[1,1,1,0,0],6),('qd_loss',[1],2),
                ('qd_double',[1],2),('after_short',[1,1],3),('after_unwritten',[1,1],3),
                ('after_noise',[1,1,1,0,0],6),('qd_old',[1,1,1],5),('dd_race_loss',[1,1,0],4),
                ('dd_race_double',[1,1,2],4),('dd_arrival',[1,1,1,0,1],6),('qd_late',[1,1,1,0],6),
                ('empty_noise',[1,1,1,0,0],6),('empty_long',[1,1,1,0,0],6),('empty_unwritten',[1,1,1,0,0],6),
                ('extra_req',[1,1,1,0,0],6),('worker',[1,1,1,0,0],6)]:
            with self.subTest(fault=fault):
                log={}
                stop=machine(fault,5,trace=log)[0]
                self.assertEqual(stop,errors.get(fault,p.SUCCESS))
                self.assertEqual(log['samples'],depths)
                self.assertEqual(len(log['queued']),n)
                self.assertEqual(log['measured'],[2,1,0])
                self.assertEqual(log['child'],0)
                if stop in (0x15af8,0x156f8,0x15b18,0x156fc):self.assertEqual(log['lr'],0x15a7c)
                if stop==p.SUCCESS:self.assertEqual(log['lr'],0xa40c)
    def test_isolation_depth(self):
        self.assertEqual(CODE[0x66a8],0)
        self.assertEqual(L['queued_probe_checked'],0x15428)
        self.assertEqual(L['queued_direct'],0x15438)
        if REAL:self.assertEqual(REAL.word(0x15424),0x48000044)
        for fault,stop,depths,n in [
                ('',p.SUCCESS,[1,1,1,0,0],6),('isolated_noise',p.SUCCESS,[1,1,1,0,0],6),
                ('qd_scratch',p.SUCCESS,[1,1,1,0,0],6),
                ('qd_low',0x750c,[1,1],4),('qd_leak',0x7508,[1,1],4),
                ('qd_steal',0x158c4,[1,1,0],4),('probe_double',0x158c4,[1,1,2],4),
                ('isolated_error',0x15af8,[1,1,1],4),('isolated_short',0x156f8,[1,1,1],4),
                ('isolated_unwritten',0x158c4,[1,1,1],4),('isolated_bit_0',0x158c4,[1,1,1],4),
                ('post_loss',0x76e4,[1,1,1],5),('post_double',0x156fc,[1,1,1,1],5),
                ('post_swap',0x7698,[1,1,1],5),('dd_arrival',0x156fc,[1,1,1,0,1],6)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual(log['samples'],depths)
                self.assertEqual(len(log['queued']),n)
                self.assertEqual(log['direct'],['send','receive','timeout'])
                self.assertEqual(log['measured'],[2,1,0])
                if stop in (0x15af8,0x156f8,0x15b18,0x156fc):self.assertEqual(log['lr'],0x15a7c)
                if stop==p.SUCCESS:self.assertEqual(log['lr'],0xa40c)
    def test_direct_depth(self):
        self.assertEqual(CODE[0x66ac],0)
        self.assertEqual(CODE[0x157a0],0)
        self.assertEqual(L['queued_id_checked'],0x157a4)
        self.assertEqual(L['queued_zero_checked'],0x157b4)
        self.assertEqual(L['queued_probe_setup'],0x157bc)
        self.assertEqual(L['direct_probe'],0x8b44)
        self.assertEqual(CODE[0x157bc],0x38f10000)
        if REAL:self.assertEqual(REAL.word(0x9404),0x4bff8acc)
        for fault,stop,depths,tail in [
                ('',p.SUCCESS,[1,1,1,0,0],['timeout']),
                ('received_noise',p.SUCCESS,[1,1,1,0,0],['timeout']),
                ('post_double',0x156fc,[1,1,1,1],[]),
                ('between_arrival',0x7500,[1,1,1,0],['unexpected']),
                ('dd_arrival',0x156fc,[1,1,1,0,1],['timeout']),
                ('received_error',0x15af8,[1,1,1,0],[]),
                ('received_short',0x156f8,[1,1,1,0],[]),
                ('received_unwritten',0x156fc,[1,1,1,0],[]),
                ('received_bit_31',0x156fc,[1,1,1,0],[]),
                ('post_swap',0x7698,[1,1,1],[])]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual(log['samples'],depths)
                self.assertEqual(log['queued'],['send','detach','query','isolate','receive']+tail)
                self.assertEqual(log['measured'],[2,1,0])
                self.assertEqual(log['direct'],['send','receive','timeout'])
                self.assertEqual(log['child'],0)
                if stop==p.SUCCESS:self.assertEqual(log['lr'],0xa40c)
    def test_detach_confirm(self):
        self.assertEqual(CODE[0x9408],0)
        self.assertEqual(CODE[0xb6ac],0x4800a460)
        self.assertEqual(CODE[0x15658],0x48000244)
        self.assertEqual(L['queued_rechecked'],0x15b0c)
        self.assertEqual(L['queued_clear'],0x1589c)
        if REAL:self.assertEqual(REAL.word(0x15b08),0)
        for fault,stop,nmembers in [
                ('',p.SUCCESS,1),('dc_noise',p.SUCCESS,1),
                ('dc_error',0x7a7c,0),('dc_high',0x7a7c,0),
                ('dc_unwritten',0x7a80,0),('dc_count_31',0x7a80,0),
                ('dc_rejoin',0x7a80,1),('dc_other',0x7a80,1),
                ('dc_both',0x7a80,2),('extra_req',0x7b8c,1),('worker',0x7ac0,1)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual((log['detaches'],log['rechecks']),(2,4))
                self.assertEqual(log['samples'],[1,1,1,0,0])
                self.assertEqual(len(log['members']),nmembers)
                self.assertEqual(log['measured'],[2,1,0])
                self.assertEqual(log['child'],0)
                self.assertEqual(log['replies'],1)
                if stop in (0x7a7c,0x7a80):self.assertEqual(log['lr'],0xb698)
                if stop==p.SUCCESS:self.assertEqual(log['lr'],0xa40c)
        for fault in ('empty_error','empty_unwritten','dd_arrival','between_arrival'):
            log={}
            self.assertEqual(machine(fault,5,trace=log)[0],errors[fault])
            self.assertEqual(log['rechecks'],3)
    def test_second_rejoin(self):
        self.assertEqual(CODE[0xb6b0],0x4800a21c)
        self.assertEqual(CODE[0x15b14],0x4bfffa40)
        self.assertEqual(CODE[0x1515c],0x48000708)
        self.assertEqual(L['rejoin_select'],0x157c4)
        self.assertEqual(CODE[0x157c8],0x41820010)
        self.assertEqual(CODE[0x158cc],0)
        for fault,n in [('',3),('again_reuse',3),('again_first',3),
                ('again_move',1),('again_after',1),('again_noop',2),('again_extra',2),
                ('again_query',2),('again_no_ptr',2),('again_other',2),
                ('again_unwritten',2),('again_release',3),('dc_rejoin',0),
                ('dc_error',0),('extra_req',3),('worker',3)]:
            with self.subTest(fault=fault):
                log={}
                got=machine(fault,5,trace=log)[0]
                self.assertEqual(got,errors.get(fault,p.SUCCESS))
                self.assertEqual(log['restored'],['move','query','release'][:n])
                self.assertEqual(log['rejoin'],['move','query','release'])
                self.assertEqual(log['samples'],[1,1,1,0,0])
                self.assertEqual(log['measured'],[2,1,0])
                self.assertEqual(log['rechecks'],4)
                self.assertEqual(log['child'],0)
                if n==1:self.assertEqual(log['lr'],0x15564)
                if n==2:self.assertEqual(log['lr'],0x1558c)
                if fault=='again_release':self.assertEqual(log['lr'],0x156d0)
                if got==p.SUCCESS:
                    self.assertEqual(log['members'],[0x447])
                    self.assertEqual(log['lr'],0xa40c)
    def test_second_delivery(self):
        self.assertEqual(CODE[0x157d4],0)
        self.assertEqual(CODE[0x157d0],0x4bff5de0)
        self.assertEqual(CODE[0x15530],0x480002b4)
        self.assertEqual(CODE[0x1564c],0x480001a4)
        self.assertEqual(L['delivery_again'],0x157d8)
        self.assertEqual(L['delivery_checked'],0x157e4)
        self.assertEqual(L['delivery_drained'],0x157f0)
        for fault,n,ids in [
                ('',3,[0x5348]),('repeat_scratch',3,[0x5348]),('repeat_unused',3,[0x5348]),
                ('again_release',0,[]),('repeat_send',1,[]),('repeat_loss',1,[]),
                ('repeat_detached',2,[]),('repeat_skip_5',2,[0]),('repeat_old_direct',2,[0x5343]),
                ('repeat_old_set',2,[0x5347]),('repeat_set_name',2,[0x5348]),
                ('repeat_duplicate',1,[]),('repeat_late',2,[0x5348]),
                ('repeat_short',3,[0x5348]),('extra_req',3,[0x5348]),('worker',3,[0x5348])]:
            with self.subTest(fault=fault):
                log={}
                got=machine(fault,5,trace=log)[0]
                self.assertEqual(got,errors.get(fault,p.SUCCESS))
                end='unexpected' if got==0x15654 else 'timeout'
                self.assertEqual(log['repeat'],['send','receive',end][:n])
                self.assertEqual(log['repeat_ids'],ids)
                self.assertEqual(log['restored'],['move','query','release'])
                self.assertEqual(log['samples'],[1,1,1,0,0])
                self.assertEqual(log['measured'],[2,1,0])
                self.assertEqual(log['child'],0)
                if n==1 and got!=0x156fc:self.assertEqual(log['lr'],0x15790)
                if n==2 and got!=0x156fc:self.assertEqual(log['lr'],0x15744)
                if got==0x15654:self.assertEqual(log['lr'],0x1553c)
                if got==p.SUCCESS:self.assertEqual(log['lr'],0xa40c)
    def test_second_depth(self):
        self.assertEqual(CODE[0x157fc],0)
        self.assertEqual(CODE[0x15794],0x4800006c)
        self.assertEqual(L['delivery_sent'],0x15800)
        self.assertEqual(L['delivery_consumed'],0x15810)
        self.assertEqual(L['delivery_complete'],0x15814)
        self.assertEqual(L['depth_repeat'],0x15828)
        self.assertEqual(L['depth_earlier'],0x1583c)
        for fault,stop,depths,n in [
                ('',p.SUCCESS,[1,0,0],3),('rsent_noise',p.SUCCESS,[1,0,0],3),
                ('rread_noise',p.SUCCESS,[1,0,0],3),('rdone_noise',p.SUCCESS,[1,0,0],3),
                ('again_release',0x156f0,[],0),('repeat_send',0x15798,[],1),
                ('repeat_loss',0x156fc,[0],1),('repeat_duplicate',0x156fc,[2],1),
                ('repeat_race_loss',0x1579c,[1],2),('repeat_race_swap',0x15650,[1],2),
                ('repeat_race_double',0x156fc,[1,1],2),('repeat_late',0x156fc,[1,1],2),
                ('repeat_during_probe',0x15654,[1,0],3),('repeat_after_probe',0x156fc,[1,0,1],3),
                ('rsent_error',0x15af8,[1],1),('rread_short',0x156f8,[1,0],2),
                ('rdone_unwritten',0x156fc,[1,0,0],3),('extra_req',0x7b8c,[1,0,0],3),
                ('worker',0x7ac0,[1,0,0],3)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual(log['repeat_depths'],depths)
                self.assertEqual(len(log['repeat']),n)
                self.assertEqual(log['samples'],[1,1,1,0,0])
                self.assertEqual(log['measured'],[2,1,0])
                self.assertEqual(log['child'],0)
                if stop in (0x15af8,0x156f8,0x15b18,0x156fc):self.assertEqual(log['lr'],0x15a7c)
                if stop==p.SUCCESS:self.assertEqual(log['lr'],0xa40c)
    def test_second_confirm(self):
        self.assertEqual(CODE[0x15844],0)
        self.assertEqual(CODE[0x15838],0x48000010)
        self.assertEqual(L['depth_finish'],0x15848)
        for fault,n in [('',2),('rc_reuse',2),('rc_prior',2),('rc_extra',1),
                ('rc_detach',1),('rc_unwritten',1),('rc_odd',1),('rc_other',1),
                ('rc_release',2),('rc_query',1),('repeat_after_probe',0),
                ('rdone_unwritten',0),('repeat_during_probe',0),('extra_req',2),
                ('worker',2)]:
            with self.subTest(fault=fault):
                log={}
                got=machine(fault,5,trace=log)[0]
                self.assertEqual(got,errors.get(fault,p.SUCCESS))
                self.assertEqual(log['reconfirmed'],['query','release'][:n])
                self.assertEqual(log['restored'],['move','query','release'])
                self.assertEqual(log['child'],0)
                self.assertEqual(log['replies'],1)
                if n:self.assertEqual(log['repeat_depths'],[1,0,0])
                if n==1:self.assertEqual(log['lr'],0x1558c)
                if got==0x156f0:self.assertEqual(log['lr'],0x156d0)
                if got==p.SUCCESS:self.assertEqual(log['lr'],0xa40c)
    def test_final_depth(self):
        self.assertEqual(CODE[0x15854],0)
        self.assertEqual(CODE[0x157cc],0x41810048)
        self.assertEqual(CODE[0x15814],0x3a940001)
        self.assertEqual(CODE[0x1584c],0x4182fd20)
        for fault,stop,depths in [
                ('',p.SUCCESS,[0]),('post_noise',p.SUCCESS,[0]),('rc_reuse',p.SUCCESS,[0]),
                ('rc_query',0x156e0,[]),('rc_other',0x156ec,[]),('rc_release',0x156f0,[]),
                ('rdone_unwritten',0x156fc,[]),('repeat_after_probe',0x156fc,[]),
                ('post_during_query',0x15708,[1]),('post_during_release',0x15708,[1]),
                ('post_two_arrivals',0x15708,[2]),('post_unwritten',0x1570c,[0]),
                ('post_error',0x15af8,[0]),('post_long',0x15b18,[0]),
                ('extra_req',0x7b8c,[0]),('worker',0x7ac0,[0])]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],stop)
                self.assertEqual(log['post_depths'],depths)
                self.assertEqual(log['child'],0)
                self.assertEqual(log['replies'],1)
                if depths:
                    self.assertEqual(log['reconfirmed'],['query','release'])
                    self.assertEqual(log['repeat_depths'],[1,0,0])
                if fault.startswith('post_') and stop!=p.SUCCESS:
                    self.assertEqual(log['lr'],0x15a7c)
                if stop==p.SUCCESS:self.assertEqual(log['lr'],0xa40c)
    def test_post_release_stop(self):
        self.assertEqual(CODE[0x15858],0)
        self.assertEqual(L['depth_post_count'],0x15708)
        self.assertEqual(CODE[0x15708],0)
        self.assertEqual(CODE[0x1581c],0x2c140008)
        self.assertEqual(CODE[0x15820],0x4180fedc)
        for fault,want in [('rdone_unwritten',0x156fc),('repeat_after_probe',0x156fc),
                ('post_unwritten',0x1570c),('post_during_query',0x15708),
                ('post_during_release',0x15708),('post_bit_31',0x15708),
                ('post_short',0x156f8),('post_error',0x15af8),('',0x158cc)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],want)
                self.assertEqual(log['lr'],0x15a7c if fault else 0xa40c)
                self.assertEqual(log['reconfirmed'],[] if want==0x156fc else ['query','release'])
                self.assertEqual(len(log['post_depths']),int(want!=0x156fc))
                self.assertEqual(log['child'],0)
                self.assertEqual(log['replies'],1)
    def test_count_sentinel(self):
        self.assertEqual(CODE[0x15900],0)
        self.assertEqual(CODE[0x15824],0x480002f8)
        self.assertEqual(L['depth_classify'],0x15700)
        self.assertEqual(CODE[0x15700],0x2c09ffff)
        self.assertEqual(CODE[0x15704],0x41820008)
        self.assertEqual(L['depth_sentinel'],0x1570c)
        self.assertEqual(CODE[0x1570c],0)
        cases=[('post_max',0x1570c),('post_unwritten',0x1570c),
               ('post_during_query',0x15708),('post_during_release',0x15708),
               ('post_two_arrivals',0x15708),('rdone_max',0x156fc),
               ('rdone_unwritten',0x156fc),('post_bad',0x15af8),
               ('post_wide',0x15b18),('',0x158cc)]
        cases.extend(('post_near_%d'%i,0x15708) for i in range(32))
        for fault,want in cases:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],want)
                self.assertEqual(log['lr'],0x15a7c if fault else 0xa40c)
                self.assertEqual(log['reconfirmed'],[] if want==0x156fc else ['query','release'])
                self.assertEqual(log['child'],0)
                self.assertEqual(log['replies'],1)
                if want==0x1570c:self.assertEqual(log['post_depths'],[0])
    def test_status_width(self):
        self.assertEqual(CODE[0x15710],0)
        self.assertEqual(CODE[0x15bb4],0x2809000a)
        self.assertEqual(CODE[0x156f4],0x41810424)
        self.assertEqual(L['depth_error'],0x15af8)
        self.assertEqual(L['depth_short'],0x156f8)
        self.assertEqual(L['depth_long'],0x15b18)
        for key in ('depth_error','depth_short','depth_long'):
            self.assertEqual(CODE[L[key]],0)
        for fault,want in [('depth_zero_width',0x156f8),('one_short',0x156f8),
                ('zero_long',0x15b18),('after_wide',0x15b18),('rread_length_31',0x15b18),
                ('rdone_length_3',0x156f8),('post_short_stale',0x156f8),
                ('post_long_stale',0x15b18),('post_error_long',0x15af8),
                ('post_error_short',0x15af8),('post_unwritten',0x1570c),
                ('post_during_release',0x15708),('',0x158cc)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],want)
                self.assertEqual(log['lr'],0x15a7c if fault else 0xa40c)
                self.assertEqual(log['child'],0)
                self.assertEqual(log['replies'],1)
                self.assertEqual(len(log['post_depths']),int(not fault or fault.startswith('post_')))
    def test_queued_member(self):
        self.assertEqual(CODE[0x15018],0)
        self.assertEqual(CODE[0x15178],0x480006e4)
        self.assertEqual(L['queued_member'],0x1585c)
        self.assertEqual(L['queued_released'],0x15864)
        for fault,n in [('',2),('qm_reuse',2),('qm_first',2),('qm_extra',1),
                ('qm_lost',1),('qm_unwritten',1),('qm_odd',1),('qm_swapped',1),
                ('qm_release',2),('qm_query',1),('qd_send',0),('before_unwritten',0),
                ('before_short',0),('dd_extra_send',0),('qd_move',2),('qd_loss',2)]:
            with self.subTest(fault=fault):
                log={}
                got=machine(fault,5,trace=log)[0]
                self.assertEqual(got,errors.get(fault,p.SUCCESS))
                self.assertEqual(log['pending_member'],['query','release'][:n])
                self.assertEqual(log['child'],0)
                self.assertEqual(log['replies'],1)
                if got in (0x156e0,0x156e4,0x156e8,0x156ec,0x156f0):
                    self.assertEqual(log['queued'],['send'])
                    self.assertEqual(log['samples'],[1])
                    self.assertEqual(log['detaches'],1)
                    self.assertEqual(log['lr'],0x156d0 if n==2 else 0x1558c)
                if got==p.SUCCESS:
                    self.assertEqual(log['samples'],[1,1,1,0,0])
                    self.assertEqual(log['lr'],0xa40c)
    def test_pre_detach_depth(self):
        self.assertEqual(CODE[0x15874],0)
        self.assertEqual(CODE[0x15870],0x48000188)
        self.assertEqual(L['queued_checked'],0x15878)
        self.assertEqual(L['queued_count_error'],0x15890)
        self.assertEqual(CODE[0x15890],0)
        for fault,want,depth in [
                ('',0x158cc,[1]),('pd_noise',0x158cc,[1]),('qm_reuse',0x158cc,[1]),
                ('qm_release',0x156f0,[]),('qm_swapped',0x156ec,[]),('before_unwritten',0x156fc,[]),
                ('pd_query_loss',0x15890,[0]),('pd_query_double',0x15890,[2]),
                ('pd_release_loss',0x15890,[0]),('pd_release_double',0x15890,[2]),
                ('pd_unwritten',0x15890,[1]),('pd_count_31',0x15890,[1]),
                ('pd_error_short',0x15af8,[1]),('pd_short_stale',0x156f8,[1]),
                ('pd_long_stale',0x15b18,[1]),('pd_release_swap',0x7698,[1]),
                ('qd_move',0x7a78,[1]),('qd_loss',0x15b28,[1])]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],want)
                self.assertEqual(log['pre_detach'],depth)
                self.assertEqual(log['child'],0)
                self.assertEqual(log['replies'],1)
                if depth:self.assertEqual(log['pending_member'],['query','release'])
                if want in (0x15890,0x156f8,0x15b18,0x15af8):
                    self.assertEqual(log['queued'],['send'])
                    self.assertEqual(log['detaches'],1)
                    self.assertEqual(log['lr'],0x15a7c)
                if want==p.SUCCESS:
                    self.assertEqual(log['samples'],[1,1,1,0,0])
                    self.assertEqual(log['lr'],0xa40c)
    def test_post_detach_depth(self):
        self.assertEqual(CODE[0x15894],0)
        self.assertEqual(L['queued_moved'],0x15898)
        self.assertEqual(L['queued_move_count_error'],0x15b28)
        self.assertEqual(CODE[0x15b28],0)
        self.assertEqual(CODE[0xb640],0x2c140009)
        self.assertEqual(CODE[0x15898],0x4182ff7c)
        for fault,want,depth,n in [
                ('',p.SUCCESS,[1],4),('ad_noise',p.SUCCESS,[1],4),
                ('pd_unwritten',0x15890,[],1),('qd_move',0x7a78,[],1),
                ('qd_move_after',0x7a78,[],1),('qd_loss',0x15b28,[0],1),
                ('qd_double',0x15b28,[2],1),('ad_unwritten',0x15b28,[1],1),
                ('ad_count_31',0x15b28,[1],1),('ad_error_long',0x15af8,[1],1),
                ('ad_short_stale',0x156f8,[1],1),('ad_long_stale',0x15b18,[1],1),
                ('qd_query',0x7a7c,[1],2),('qd_stale',0x7a80,[1],2),
                ('ad_query_loss',0x156fc,[1],2),('ad_query_double',0x156fc,[1],2),
                ('ad_query_swap',0x7698,[1],3),('qd_old',0x7698,[1],3)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],want)
                self.assertEqual(log['post_detach'],depth)
                self.assertEqual(log['pre_detach'],[1])
                self.assertEqual(log['rechecks'],n)
                self.assertEqual((log['child'],log['replies']),(0,1))
                if depth and n==1:
                    self.assertEqual(log['queued'],['send','detach'])
                    self.assertEqual(log['samples'],[1])
                    self.assertEqual(log['lr'],0x15a7c)
                if want==0x156fc:self.assertEqual(log['samples'],[1,0 if fault=='ad_query_loss' else 2])
                if want==p.SUCCESS:
                    self.assertEqual(log['samples'],[1,1,1,0,0])
                    self.assertEqual(log['lr'],0xa40c)
    def test_isolation_membership(self):
        self.assertEqual(CODE[0x158a4],0)
        self.assertEqual(L['queued_check_phase'],0x158a8)
        self.assertEqual(CODE[0x15174],0x418102c4)
        self.assertEqual(CODE[0x15b10],0x4082fd98)
        self.assertEqual(CODE[0x158ac],0x4182000c)
        for fault,want,actual,n in [
                ('',p.SUCCESS,[0],4),('ic_noise',p.SUCCESS,[0],4),('ic_scratch',p.SUCCESS,[0],4),
                ('qd_reattach',0x7508,[],2),('qd_low',0x750c,[],2),
                ('qd_steal',0x158c4,[],2),('isolated_unwritten',0x158c4,[],2),
                ('ic_unwritten',0x7a80,[0],3),('ic_count_31',0x7a80,[0],3),
                ('ic_error',0x7a7c,[0],3),('ic_error_member',0x7a7c,[1],3),
                ('ic_rejoin',0x7a80,[1],3),('ic_other',0x7a80,[1],3),('ic_both',0x7a80,[2],3),
                ('ic_loss',0x156fc,[0],3),('ic_double',0x156fc,[0],3),('ic_swap',0x7698,[0],3),
                ('qd_in_set',0x76e4,[0],3),('dc_error',0x7a7c,[0],4)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],want)
                self.assertEqual(log['isolation_members'],actual)
                self.assertEqual((log['detaches'],log['rechecks']),(2,n))
                self.assertEqual((log['child'],log['replies']),(0,1))
                if n==3 and want in (0x7a7c,0x7a80):
                    self.assertEqual(log['samples'],[1,1,1])
                    self.assertEqual(log['queued'],['send','detach','query','isolate'])
                    self.assertEqual(log['lr'],0xb698)
                    self.assertEqual(log['restored'],[])
                if want==p.SUCCESS:
                    self.assertEqual(log['samples'],[1,1,1,0,0])
                    self.assertEqual(log['lr'],0xa40c)
    def test_pre_receive_depth(self):
        self.assertEqual(CODE[0x158b4],0)
        self.assertEqual(L['queued_pre_receive'],0x158b8)
        self.assertEqual(L['queued_isolation_count_error'],0x158c4)
        self.assertEqual(CODE[0x158c4],0)
        self.assertEqual(CODE[0x15430],0x3a80000b)
        self.assertEqual(CODE[0x158bc],0x4800013c)
        for fault,want,depth,n in [
                ('',p.SUCCESS,[1],4),('pr_noise',p.SUCCESS,[1],4),('ic_noise',p.SUCCESS,[1],4),
                ('qd_steal',0x158c4,[],2),('probe_double',0x158c4,[],2),
                ('isolated_unwritten',0x158c4,[],2),('ic_error',0x7a7c,[],3),
                ('ic_unwritten',0x7a80,[],3),('ic_rejoin',0x7a80,[],3),
                ('ic_loss',0x156fc,[0],3),('ic_double',0x156fc,[2],3),
                ('pr_early_loss',0x156fc,[0],3),('pr_early_double',0x156fc,[2],3),
                ('pr_unwritten',0x156fc,[1],3),('pr_count_31',0x156fc,[1],3),
                ('pr_short_stale',0x156f8,[1],3),('pr_long_stale',0x15b18,[1],3),
                ('pr_error_short',0x15af8,[1],3),('ic_swap',0x7698,[1],3),
                ('pr_early_swap',0x7698,[1],3),('post_loss',0x76e4,[1],3),
                ('post_double',0x156fc,[1],3),('post_swap',0x7698,[1],3)]:
            with self.subTest(fault=fault):
                log={}
                self.assertEqual(machine(fault,5,trace=log)[0],want)
                self.assertEqual(log['pre_receive'],depth)
                self.assertEqual((log['detaches'],log['rechecks']),(2,n))
                self.assertEqual((log['child'],log['replies']),(0,1))
                if depth:self.assertEqual(log['isolation_members'],[0])
                if n==2 or (want in (0x156fc,0x156f8,0x15b18,0x15af8) and fault!='post_double'):
                    self.assertEqual(log['queued'],['send','detach','query','isolate'])
                    self.assertEqual(log['lr'],0x15a7c)
                if want==p.SUCCESS:
                    self.assertEqual(log['samples'],[1,1,1,0,0])
                    self.assertEqual(log['lr'],0xa40c)
    def test_g3_candidate_marker(self):
        self.assertEqual(p.SUCCESS,0x158cc)
        self.assertEqual(CODE[0x158c8],0)
        self.assertEqual(CODE[0x158cc],0)
        self.assertEqual(CODE[0xb6b0],0x4800a21c)
        self.assertEqual(0xb6b0+(CODE[0xb6b0]&0x3fffffc),p.SUCCESS)
        for fault,expected in [('',0x158cc),('worker',0x7ac0),('extra_req',0x7b8c),
                ('pd_unwritten',0x15890),('qd_loss',0x15b28),('isolated_unwritten',0x158c4),
                ('ic_rejoin',0x7a80),('pr_unwritten',0x156fc),('post_unwritten',0x1570c)]:
            for rev in (False,True):
                for reuse in (False,True):
                    with self.subTest(fault=fault,reverse=rev,recycle=reuse):
                        tr={}
                        got=machine(fault,5,rev,reuse,trace=tr)[0]
                        self.assertEqual(got,expected)
                        self.assertNotEqual(got,0x158c8)
                        if REAL:self.assertEqual(tr['pc'],got)
                        if not fault:
                            self.assertEqual(tr['lr'],0xa40c)
                            self.assertEqual([tr[k] for k in ('pre_detach','post_detach','pre_receive')],[[1],[1],[1]])
                            self.assertEqual(tr['isolation_members'],[0])
                            self.assertEqual(tr['samples'],[1,1,1,0,0])
                            self.assertEqual(tr['repeat_depths'],[1,0,0])
                            self.assertEqual(tr['post_depths'],[0])
                            self.assertEqual(tr['child'],0)
                            self.assertEqual(tr['replies'],1)

    def test_milestone_guard(self):
        import tempfile, pathlib, milestone71
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp).resolve()
            stage=root/'s70'
            stage.mkdir()
            manifest=[]
            for name,mode,digest in milestone71.REFERENCE70:
                data=(name.encode('ascii')+b'.')*32
                (stage/name).write_bytes(data)
                (stage/name).chmod(int(mode,8))
                manifest.append((name,mode,hashlib.sha256(data).hexdigest()))
            with patch.object(milestone71,'REFERENCE70',manifest):
                self.assertTrue(milestone71.check(str(root)))
                for name,mode,digest in manifest:
                    path=stage/name
                    original=path.read_bytes()
                    path.write_bytes(original[:-1]+b'X')
                    with self.assertRaisesRegex(ValueError,'content mismatch'):
                        milestone71.check(str(root))
                    self.assertNotEqual(path.read_bytes(),original)
                    path.write_bytes(original)
                    path.chmod(int(mode,8)|2)
                    with self.assertRaisesRegex(ValueError,'mode mismatch'):
                        milestone71.check(str(root))
                    path.chmod(int(mode,8))
                    path.rename(root/name)
                    with self.assertRaises(OSError):milestone71.check(str(root))
                    path.symlink_to(root/name)
                    with self.assertRaises(ValueError):milestone71.check(str(root))
                    path.unlink()
                    (root/name).rename(path)
                self.assertTrue(milestone71.check(str(root)))
                stage.rename(root/'other')
                stage.symlink_to(root/'other')
                with self.assertRaises(ValueError):milestone71.check(str(root))

    def test_mount_readback(self):
        import tempfile, pathlib, mountcheck72
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp).resolve()
            folder=root/'SaharaMount24'
            folder.mkdir()
            manifest=[]
            for name,digest in mountcheck72.HELPERS:
                data=name.encode('ascii')*8
                (root/name).write_bytes(data)
                (root/name).chmod(0o755 if name.endswith('/mount') else 0o644)
                manifest.append((name,hashlib.sha256(data).hexdigest()))
            with patch.object(mountcheck72,'HELPERS',tuple(manifest)):
                self.assertTrue(mountcheck72.check(str(root)))
                for name,digest in manifest:
                    path=root/name
                    data=path.read_bytes()
                    path.write_bytes(data[:-1]+b'X')
                    with self.assertRaisesRegex(ValueError,'readback mismatch'):
                        mountcheck72.check(str(root))
                    path.write_bytes(data)
                    path.rename(root/'other')
                    with self.assertRaises(OSError):mountcheck72.check(str(root))
                    path.symlink_to(root/'other')
                    with self.assertRaises(ValueError):mountcheck72.check(str(root))
                    path.unlink()
                    (root/'other').rename(path)
                self.assertTrue(mountcheck72.check(str(root)))
                (folder/'mount').chmod(0o644)
                with self.assertRaisesRegex(ValueError,'executable'):
                    mountcheck72.check(str(root))

    def test_source_readback(self):
        import tempfile, pathlib, sourcecheck73 as source
        from unittest.mock import patch
        self.assertEqual(source.SOURCES, prep.FILES[:2]+tuple(
            (n,prep.prev.HASHES[n]) for n in (prep.prev.LAUNCHD,prep.prev.BSM)))
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp).resolve()
            manifest=[]
            for name,_ in source.SOURCES:
                path=root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                data=name.encode("ascii")*8
                path.write_bytes(data)
                manifest.append((name,hashlib.sha256(data).hexdigest()))
            with patch.object(source,'SOURCES',tuple(manifest)):
                self.assertTrue(source.check(str(root)))
                for name,_ in manifest:
                    path=root/name
                    data=path.read_bytes()
                    path.write_bytes(data[:-1]+b'X')
                    with self.assertRaisesRegex(ValueError,'source readback mismatch'):
                        source.check(str(root))
                    path.write_bytes(data)
                    path.rename(root/'saved')
                    with self.assertRaises(OSError):source.check(str(root))
                    path.symlink_to(root/'saved')
                    with self.assertRaises(ValueError):source.check(str(root))
                    path.unlink()
                    (root/'saved').rename(path)
                (root/'s36').rename(root/'old')
                (root/'s36').symlink_to(root/'old')
                with self.assertRaises(ValueError):source.check(str(root))
            with patch.object(source,'SOURCES',tuple(manifest[:-1])):
                with self.assertRaisesRegex(ValueError,'source list'):source.check(str(root))

    def test_stage_layout(self):
        import os, tempfile, pathlib, verify126
        from unittest.mock import patch
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder).resolve()
            stage = root/'s126'
            stage.mkdir()
            stage.chmod(0o755)
            with patch.object(verify126,'ROOT',str(root)), patch.object(prep.fm,'out'):
                self.assertTrue(verify126.check_layout(True))
                for name,_,_ in verify126.INSTALLED:
                    (stage/name).write_bytes(b'x')
                with self.assertRaisesRegex(ValueError,'contents'):verify126.check_layout(True)
                self.assertTrue(verify126.check_layout())
                for mode in (0o777,0o775,0o700,0o1755):
                    stage.chmod(mode)
                    with self.assertRaisesRegex(ValueError,'directory mode'):verify126.check_layout()
                stage.chmod(0o755)
                for name in ('.DS_Store','extra.dylib','C.SH.old'):
                    (stage/name).touch()
                    with self.assertRaisesRegex(ValueError,'contents'):verify126.check_layout()
                    (stage/name).unlink()
                (stage/'other').mkdir()
                with self.assertRaisesRegex(ValueError,'contents'):verify126.check_layout()
                (stage/'other').rmdir()
                for name,_,_ in verify126.INSTALLED:
                    os.link(stage/name,root/'duplicate')
                    with self.assertRaisesRegex(ValueError,'hard link'):verify126.check_layout()
                    (root/'duplicate').unlink()
                real_lstat = os.lstat
                for target in (stage,stage/'libbsm.dylib'):
                    def changed(path):
                        st = real_lstat(path)
                        if str(path)==str(target):
                            return SimpleNamespace(st_dev=st.st_dev+1,st_mode=st.st_mode,st_nlink=st.st_nlink)
                        return st
                    with patch.object(verify126.os,'lstat',changed):
                        with self.assertRaisesRegex(ValueError,'volume'):verify126.check_layout()
                self.assertTrue(verify126.check_layout())
                stage.rename(root/'saved')
                stage.symlink_to(root/'saved')
                with self.assertRaisesRegex(ValueError,'linked'):verify126.check_layout()

    def test_volume_guard(self):
        import volume75 as v
        dev='/dev/disk1s3'
        row=dev+' on '+v.ROOT+' (hfs, local, nodev, nosuid, journaled, noowners)'
        other='/dev/disk0s2 on / (hfs, local, journaled)'
        self.assertEqual(v.device(other+'\n'+row+'\n','install'),dev)
        self.assertEqual(v.device(row,'install',dev),dev)
        self.assertEqual(v.device(row.replace(dev,'/dev/disk12s14s1'),'verify'),'/dev/disk12s14s1')
        ro=row.replace('nodev','read-only')
        self.assertEqual(v.device(ro,'verify',dev),dev)
        with self.assertRaisesRegex(ValueError,'read-only'):v.device(ro,'install')
        with self.assertRaisesRegex(ValueError,'changed'):
            v.device(row.replace(dev,'/dev/disk2s3'),'install',dev)
        for table in ('',other,row+'\n'+row,row.replace('local','remote'),
                      row.replace('hfs','ufs'),row.replace(dev,'/dev/disk1sX'),
                      row.replace(v.ROOT,v.ROOT+'-copy'),row[:-1],row+' junk',
                      row+'\n'+row.replace(dev,'server:/share')):
            with self.assertRaises(ValueError):v.device(table,'verify')

    def test_report_guard(self):
        import report126 as report
        volume="Verified local HFS test volume on /dev/disk1s3."
        old=["Earlier s45/c.sh mode 0645, content matches package",
             "Earlier s46/c.sh unavailable","Earlier s47/c.sh skipped (linked path)"]
        for action in ("install","verify"):
            lines=report.expected(action,volume,old)
            def validate(rows):
                return report.check(action,"\n".join(rows)+"\n")
            self.assertTrue(validate(lines))
            for i in range(len(lines)):
                with self.assertRaises(ValueError):validate(lines[:i]+lines[i+1:])
                with self.assertRaises(ValueError):validate(lines[:i+1]+lines[i:])
            with self.assertRaises(ValueError):report.check(action,"\n".join(lines))
            with self.assertRaises(ValueError):validate(lines+["unexpected"])
            with self.assertRaises(ValueError):validate([volume.replace("disk1","disk2")]+lines[1:])
            with self.assertRaises(ValueError):validate(lines[:-1]+["x"*65537])
            with self.assertRaises(ValueError):validate(["ERROR"]+lines[1:])

    def test_copy_guard(self):
        import pathlib, tempfile, verify126 as v
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp).resolve()
            stage=root/'s126'
            stage.mkdir()
            stage.chmod(0o755)
            pkg=root/'package'
            (pkg/'generated').mkdir(parents=True)
            entries=[]
            sources={}
            for name,mode,_ in v.INSTALLED:
                path=pkg/'c_126.sh' if name=='c.sh' else pkg/'generated'/name
                data=name.encode('ascii')*12
                path.write_bytes(data)
                entries.append((name,mode,hashlib.sha256(data).hexdigest()))
                sources[name]=path
            with patch.object(v,'ROOT',str(root)),patch.object(v,'PACKAGE',str(pkg)),patch.object(v,'INSTALLED',entries),patch.object(prep.fm,'out'):
                with self.assertRaises(ValueError):v.check_copy('other')
                with self.assertRaises(ValueError):v.check_copy('c.sh')
                last=None
                for name in v.COPY_ORDER:
                    src=sources[name]
                    dst=stage/name
                    data=src.read_bytes()
                    self.assertTrue(v.check_copy(name))
                    src.write_bytes(data+b'x')
                    with self.assertRaisesRegex(ValueError,'source changed'):v.check_copy(name)
                    src.write_bytes(data)
                    src.rename(pkg/'backup')
                    src.symlink_to(pkg/'backup')
                    with self.assertRaisesRegex(ValueError,'source changed'):v.check_copy(name)
                    src.unlink()
                    (pkg/'backup').rename(src)
                    dst.write_bytes(b'keep')
                    with self.assertRaisesRegex(ValueError,'contents'):v.check_copy(name)
                    self.assertEqual(dst.read_bytes(),b'keep')
                    dst.unlink()
                    if last:
                        prior=last.read_bytes()
                        last.write_bytes(prior+b'x')
                        with self.assertRaisesRegex(ValueError,'previous copy'):v.check_copy(name)
                        last.write_bytes(prior)
                        last.chmod(0o777)
                        with self.assertRaisesRegex(ValueError,'previous copy'):v.check_copy(name)
                        last.chmod(0o755)
                    self.assertTrue(v.check_copy(name))
                    dst.write_bytes(data)
                    dst.chmod(0o644 if name=='c.sh' else 0o755)
                    last=dst
                with self.assertRaises(ValueError):v.check_copy('c.sh')

    def test_exclusive_copy(self):
        import pathlib, tempfile, subprocess, verify126
        pkg = pathlib.Path(verify126.PACKAGE)
        text = (pkg/'install_childfollowgate.sh').read_text()
        code = text.split("/usr/bin/python -E -S -c '",1)[1].split("' \"$1\"",1)[0]
        for name,mode,digest in verify126.INSTALLED:
            self.assertIn('"%s": ("%s", "%s")'%(name,mode,digest),code)
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp).resolve()
            stage=root/'s126'
            stage.mkdir()
            stage.chmod(0o755)
            code=code.replace('/Volumes/SorbetG3-Test',str(root))
            original=(pkg/'c_126.sh').read_bytes()
            def run(data=original,name='c.sh'):
                return subprocess.run([sys.executable,'-E','-S','-c',code,name],input=data,capture_output=True,cwd='/')
            target=stage/'c.sh'
            self.assertNotEqual(run(original+b'x').returncode,0)
            self.assertNotEqual(run(name='../other').returncode,0)
            self.assertFalse(target.exists())
            self.assertFalse((root/'other').exists())
            target.symlink_to(root/'missing')
            self.assertIn(b'Preserved',run().stderr)
            self.assertFalse((root/'missing').exists())
            target.unlink()
            first=run()
            self.assertEqual(first.returncode,0,first.stderr)
            self.assertEqual(first.stdout,b"Created s126/c.sh exclusively.\n")
            self.assertEqual(target.read_bytes(),original)
            self.assertEqual(target.stat().st_mode&0o777,0o644)
            target.write_bytes(b'keep')
            self.assertIn(b'Preserved',run().stderr)
            self.assertEqual(target.read_bytes(),b'keep')

    def test_host_child_lifecycle(self):
        import child79 as c
        from unittest.mock import patch
        self.assertTrue(c.trial(0))
        self.assertTrue(c.trial(7))
        with self.assertRaises(ValueError):c.trial(-1)
        with patch.object(c,"CHILD",c.CHILD.replace("READY","WRONG")):
            with self.assertRaisesRegex(ValueError,"readiness missing"):c.trial(0)
        with patch.object(c,"CHILD",c.CHILD.replace("int(sys.argv[1])","3")):
            with self.assertRaisesRegex(ValueError,"unexpected child status"):c.trial(0)
        with patch.object(c.select,"select",return_value=([],[],[])):
            with self.assertRaisesRegex(ValueError,"timeout"):c.trial(7)

    def test_shell_children(self):
        import subprocess, pathlib
        source=(pathlib.Path(__file__).resolve().parent/'c_126.sh').read_text()
        def run(s,command):
            return subprocess.run(['bash','--noprofile','--norc','-c',s+'\n'+command],
                                  stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.assertNotIn(b'S126 PASS',run(source,':').stdout)
        self.assertEqual(run(source,'s126').returncode,2)
        self.assertEqual(run(source,'s126 wrong').returncode,2)
        for flags in ('','set -eu; '):
            result=run(source,flags+'_sahara126_children')
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout.count(b'S126 PASS'),1)
            self.assertFalse(result.stderr)
        for old,new in [("printf 'S126-A'","printf 'S126-B'"),("printf 'S126-B'","printf 'S126-A'"),
                        ('exit 0)','exit 7)'),('exit 7)','exit 0)'),("printf 'S126-A'","false"),
                        ("printf 'S126-B'","false"),('exit 7)','exit 127)')]:
            self.assertEqual(source.count(old),1)
            result=run(source.replace(old,new),'_sahara126_children')
            self.assertEqual(result.returncode,2)
            self.assertNotIn(b'S126 PASS',result.stdout)
        self.assertLess(source.index('_sahara126_mount_verify "$mounts" || return 2'),
                        source.index('_sahara126_children || return 2'))
        self.assertLess(source.index('_sahara126_children || return 2'),
                        source.index('exec /s126/launchd-checkpoint'))

    def test_host_child_order(self):
        import child81 as pair
        from unittest.mock import patch
        self.assertTrue(pair.trial())
        for original, change in [('label.encode','"X".encode'),('"Y".encode','"X".encode'),
                                 ('int(sys.argv[2])','0'),('int(sys.argv[2])','7'),
                                 ('"Y".encode','"YY".encode')]:
            self.assertEqual(pair.CHILD.count(original),1)
            with patch.object(pair,'CHILD',pair.CHILD.replace(original,change)):
                with self.assertRaises(ValueError):pair.trial()
        with patch.object(pair.select,'select',return_value=([],[],[])):
            with self.assertRaisesRegex(ValueError,'timeout'):pair.trial()
        started=[]
        real=pair.start
        def fail_second(label,status):
            if started:raise OSError('second child unavailable')
            started.append(real(label,status))
            return started[0]
        with patch.object(pair,'start',fail_second):
            with self.assertRaises(OSError):pair.trial()
        self.assertIsNotNone(started[0].returncode)
        self.assertTrue(started[0].stdin.closed and started[0].stdout.closed)

    def test_one_replacement(self):
        import child82 as replacement
        from unittest.mock import patch
        pair=replacement.pair
        real=pair.start
        started=[]
        def launch(label,status):
            if label=="C":
                self.assertEqual([name for name,child in started],["A","B"])
                self.assertEqual(started[1][1].returncode,7)
                self.assertIsNone(started[0][1].poll())
            child=real(label,status)
            started.append((label,child))
            return child
        with patch.object(pair,'start',launch):
            self.assertTrue(replacement.trial())
        self.assertEqual([(name,c.returncode) for name,c in started],[("A",0),("B",7),("C",0)])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed for name,c in started))

    def test_replacement_failures(self):
        import child82 as replacement
        from unittest.mock import patch
        pair=replacement.pair
        real=pair.start
        for fault in ("wrong B","no C","C token","C status","A reply","C extra","timeout"):
            started=[]
            def launch(label,status):
                if label=="C" and fault=="no C":raise OSError("no replacement")
                if label=="B" and fault=="wrong B":status=0
                if label=="C" and fault=="C status":status=7
                code=pair.CHILD
                if fault=="C token" and label=="C":code=code.replace("label.encode",'"B".encode')
                if fault=="C extra" and label=="C":code=code.replace("label.encode",'"CC".encode')
                if fault=="A reply" and label=="A":code=code.replace('"Y".encode','"Z".encode')
                with patch.object(pair,"CHILD",code):child=real(label,status)
                started.append(child)
                return child
            read=pair.expect
            def expect(child,token):
                if token=="C" and fault=="timeout":
                    with patch.object(pair.select,'select',return_value=([],[],[])):
                        return read(child,token)
                return read(child,token)
            with patch.object(pair,'start',launch),patch.object(pair,'expect',expect):
                with self.assertRaises((ValueError,OSError)):replacement.trial()
            self.assertEqual(len(started),2 if fault in ("wrong B","no C") else 3,fault)
            self.assertTrue(all(c.returncode is not None and c.stdin.closed and c.stdout.closed for c in started))

    def test_host_limit(self):
        import child83 as limit
        from unittest.mock import patch
        started=[]
        real=limit.pair.start
        def launch(label,status):
            if started:
                self.assertIsNotNone(started[-1][1].returncode)
                self.assertTrue(started[-1][1].stdout.closed)
            child=real(label,status)
            started.append((label,child))
            return child
        with patch.object(limit.pair,'start',launch):
            self.assertTrue(limit.trial())
        self.assertEqual([(label,c.returncode) for label,c in started],
                         [('B',0),('B',7),('C',0),('B',7),('C',7)])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed for label,c in started))

    def test_host_limit_failures(self):
        import child83 as limit
        from unittest.mock import patch
        with patch.object(limit,'collect',return_value=0) as observed:
            self.assertEqual(limit.run_case(7,7),(0,))
            self.assertEqual(observed.call_count,1)
        with patch.object(limit,'collect',side_effect=[7,7]) as observed:
            self.assertEqual(limit.run_case(0,0),(7,7))
            self.assertEqual(observed.call_count,2)
        with patch.object(limit,'collect',return_value=7):
            with self.assertRaisesRegex(ValueError,'wrong exit sequence'):limit.trial()
        with self.assertRaises(ValueError):limit.run_case(3,0)
        pair=limit.pair
        for old,new in [('int(sys.argv[2])','4'),('label.encode','"X".encode'),('label.encode','"BB".encode')]:
            with patch.object(pair,"CHILD",pair.CHILD.replace(old,new)),patch.object(pair,'start',wraps=pair.start) as start:
                with self.assertRaises(ValueError):limit.run_case(7,7)
                self.assertEqual(start.call_count,1)
        with patch.object(pair.select,'select',return_value=([],[],[])):
            with self.assertRaisesRegex(ValueError,'timeout'):limit.trial()
        with patch.object(pair,'start',side_effect=[pair.start("B",7),OSError('second launch failed')]) as start:
            with self.assertRaises(OSError):limit.run_case(7,0)
            self.assertEqual(start.call_count,2)

    def test_host_exit_order(self):
        import child84 as exits
        from unittest.mock import patch
        seen=[]
        started=[]
        real=exits.pair.start
        read=exits.observe
        def launch(label,code):
            child=real(label,code)
            started.append(child)
            return child
        def observe(pending):
            seen.append(sorted(pending))
            return read(pending)
        with patch.object(exits.pair,"start",launch),patch.object(exits,"observe",observe):
            self.assertTrue(exits.trial())
        self.assertEqual(seen,[['B','C'],['C'],['B','C'],['B']])
        self.assertEqual([c.returncode for c in started],[7,0,7,0])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed for c in started))
        with self.assertRaises(ValueError):exits.run_case("D")

    def test_exit_order_failures(self):
        import child84 as exits
        from unittest.mock import patch, Mock
        pending={'B':Mock(),'C':Mock()}
        pending['B'].stdout.fileno.return_value=10
        pending['C'].stdout.fileno.return_value=11
        for ready in ([],[10,11],[99]):
            with patch.object(exits.select,'select',return_value=(ready,[],[])):
                with self.assertRaises(ValueError):exits.observe(pending)
        with patch.object(exits.select,'select',return_value=([11],[],[])),patch.object(exits.os,'read',return_value=b'X'):
            with self.assertRaisesRegex(ValueError,'unexpected child output'):exits.observe(pending)
        for child in pending.values():child.wait.assert_not_called()
        with patch.object(exits,'observe',return_value=('C',0)):
            with self.assertRaisesRegex(ValueError,'finished first'):exits.run_case('B')
        with patch.object(exits,'run_case',return_value=(('B',0),('C',7))):
            with self.assertRaisesRegex(ValueError,'B-first'):exits.trial()
        with patch.object(exits,'run_case',side_effect=[(('B',7),('C',0)),(('C',7),('B',0))]):
            with self.assertRaisesRegex(ValueError,'C-first'):exits.trial()
        real=exits.pair.start
        started=[]
        def fail_second(label,code):
            if started:raise OSError('second child unavailable')
            started.append(real(label,code))
            return started[0]
        with patch.object(exits.pair,'start',fail_second):
            with self.assertRaises(OSError):exits.run_case("B")
        self.assertTrue(started[0].stdout.closed and started[0].stdin.closed)
        self.assertIsNotNone(started[0].returncode)

    def test_host_exit_batch(self):
        import child85 as batch
        from unittest.mock import patch
        real=batch.pair.start
        started=[]
        def launch(label,code):
            child=real(label,code)
            started.append((label,child))
            return child
        with patch.object(batch.pair,'start',launch):
            self.assertTrue(batch.trial())
        self.assertEqual([(label,c.returncode) for label,c in started],[("B",7),("C",0),("C",0),("B",7)])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed for label,c in started))
        with self.assertRaises(ValueError):batch.run_case(("B","B"))
        started=[]
        def fail_second(label,code):
            if started:raise OSError("second launch failed")
            return launch(label,code)
        with patch.object(batch.pair,'start',fail_second):
            with self.assertRaises(OSError):batch.run_case(("B","C"))
        child=started[0][1]
        self.assertIsNotNone(child.returncode)
        self.assertTrue(child.stdin.closed and child.stdout.closed)

    def test_exit_batch_notifications(self):
        import child85 as batch
        from unittest.mock import Mock,patch
        children={'B':Mock(),'C':Mock()}
        for label,fd,code in [('B',11,7),('C',13,0)]:
            children[label].stdout.fileno.return_value=fd
            children[label].wait.return_value=code
        def run(events,data=b''):
            for child in children.values():child.wait.reset_mock()
            with patch.object(batch.select,'select',side_effect=[(e,[],[]) for e in events]),patch.object(batch.os,'read',return_value=data):
                return batch.collect(children)
        for events in [([13],[11],[11,13]),([11],[13],[13,11]),([13,11],[13,11])]:
            self.assertEqual(run(events),{'B':7,'C':0})
            for child in children.values():child.wait.assert_called_once_with()
        for events in [([],),([13],[]),([11],[11]),([11,11],),([99],),([11,13],[13]),([11,13],[11,11]),([11,13],[11,99])]:
            with self.assertRaises(ValueError):run(events)
            for child in children.values():child.wait.assert_not_called()
        with self.assertRaisesRegex(ValueError,'child output'):run(([11,13],[11,13]),b'X')
        children['C'].wait.return_value=7
        with self.assertRaisesRegex(ValueError,'exit status'):run(([11,13],[11,13]))
        children['C'].stdout.fileno.return_value=11
        with self.assertRaisesRegex(ValueError,'distinct'):batch.collect(children)

    def test_host_early_eof(self):
        import child86 as early
        from unittest.mock import patch
        started=[]
        events=[]
        launch=early.start
        send=early.pair.send
        observe=early.check_eof
        def tracked_start():
            child=launch()
            started.append(child)
            return child
        def tracked_send(child,token):
            events.append(token)
            return send(child,token)
        def tracked_eof(child):
            observe(child)
            self.assertIsNone(child.poll())
            events.append('EOF')
        with patch.object(early,'start',tracked_start),patch.object(early.pair,'send',tracked_send),patch.object(early,'check_eof',tracked_eof):
            self.assertTrue(early.trial())
        self.assertEqual(events,['C','EOF','0','C','EOF','7'])
        self.assertEqual([c.returncode for c in started],[0,7])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed for c in started))
        with self.assertRaises(ValueError):early.run_case(1)

    def test_host_early_eof_failures(self):
        import child86 as early
        from unittest.mock import patch,Mock
        child=Mock()
        child.stdout.fileno.return_value=11
        with patch.object(early.select,'select',return_value=([],[],[])):
            with self.assertRaisesRegex(ValueError,'timeout'):early.check_eof(child)
        for status in (0,7,-1):
            child.poll.return_value=status
            with patch.object(early.select,'select',return_value=([11],[],[])),patch.object(early.os,'read',return_value=b''):
                with self.assertRaisesRegex(ValueError,'before release'):early.check_eof(child)
        for old,new,error in [('os.close(1)','os.write(1, "X".encode("ascii"))\nos.close(1)','extra data'),
                              ('sys.exit(7)','sys.exit(0)','wrong status'),
                              ('"R".encode','"X".encode','wrong child reply')]:
            started=[]
            launch=early.start
            def tracked():
                started.append(launch())
                return started[-1]
            with patch.object(early,'start',tracked),patch.object(early,'CHILD',early.CHILD.replace(old,new)):
                with self.assertRaisesRegex(ValueError,error):early.run_case(7)
            self.assertIsNotNone(started[0].returncode)
            self.assertTrue(started[0].stdin.closed and started[0].stdout.closed)

    def test_host_late_eof(self):
        import child87 as late
        from unittest.mock import patch
        spawn=late.launch
        release=late.release
        expect=late.expect
        children=[]
        events=[]
        def tracked_spawn(writer,label,code):
            child=spawn(writer,label,code)
            children.append(child)
            return child
        def tracked_release(child):
            result=release(child)
            events.append(('exit',result))
            return result
        def tracked_expect(reader,token):
            expect(reader,token)
            events.append(token)
        with patch.object(late,'launch',tracked_spawn),patch.object(late,'release',tracked_release),patch.object(late,'expect',tracked_expect):
            self.assertTrue(late.trial())
        self.assertEqual(events,['A','B',('exit',7),'Y',('exit',0),'',
                                  'B','A',('exit',0),'Y',('exit',7),''])
        self.assertTrue(all(c.stdin.closed and c.returncode is not None for c in children))
        with self.assertRaises(ValueError):late.run_case(('B','B'),7,0)

    def test_host_late_eof_failures(self):
        import child87 as late
        from unittest.mock import patch
        spawn=late.launch
        for fault in ('B','A','reply','extra','launch'):
            started=[]
            def faulty(writer,label,code):
                if fault=='launch' and label=='B':
                    raise OSError('second launch unavailable')
                body=late.pair.CHILD
                if fault=='reply':
                    body=body.replace('"Y".encode','"X".encode')
                if fault=='extra' and label=='A':
                    body=body.replace('sys.exit(int(sys.argv[2]))','os.write(1,"X".encode("ascii"))\nsys.exit(int(sys.argv[2]))')
                with patch.object(late.pair,'CHILD',body):
                    child=spawn(writer,label,5 if label==fault else code)
                started.append(child)
                return child
            with patch.object(late,'launch',faulty):
                with self.assertRaisesRegex(OSError if fault=='launch' else ValueError,
                                           {'B':'wrong B','A':'wrong A','reply':'unexpected shared',
                                            'extra':'unexpected shared','launch':'unavailable'}[fault]):
                    late.run_case(('A','B'),7,0)
            self.assertTrue(all(c.stdin.closed and c.returncode is not None for c in started))
        with patch.object(late.select,'select',return_value=([],[],[])):
            with self.assertRaisesRegex(ValueError,'timeout'):late.expect(12,'')

    def test_host_output_drain(self):
        import child88 as stream
        from unittest.mock import patch
        started=[]
        spawn=stream.launch
        def launch(label,code):
            child=spawn(label,code)
            started.append(child)
            return child
        with patch.object(stream,'launch',launch):
            self.assertTrue(stream.trial())
        self.assertEqual([child.returncode for child in started],[7,0])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed for c in started))
        started=[]
        def second_fails(label,code):
            if label=='C':raise OSError("second launch failed")
            return launch(label,code)
        with patch.object(stream,'launch',second_fails):
            with self.assertRaises(OSError):stream.trial()
        self.assertTrue(started[0].stdin.closed and started[0].stdout.closed)
        self.assertIsNotNone(started[0].returncode)

    def test_host_output_failures(self):
        import child88 as stream
        from unittest.mock import patch,Mock
        for old,new,err in [('range(64)','range(63)','short stream'),
                            ('range(64)','range(65)','stream mismatch'),
                            ('(label, number)','(label, 63-number)','stream mismatch'),
                            ('int(sys.argv[2])','0','wrong output child status')]:
            with patch.object(stream,'CHILD',stream.CHILD.replace(old,new)):
                with self.assertRaisesRegex(ValueError,err):stream.trial()
        children={'B':Mock(),'C':Mock()}
        children['B'].stdout.fileno.return_value=10
        children['C'].stdout.fileno.return_value=11
        for ready in ([],[10,10],[12]):
            with patch.object(stream.select,'select',return_value=(ready,[],[])):
                with self.assertRaises(ValueError):stream.drain(children)
        children['C'].stdout.fileno.return_value=10
        with self.assertRaisesRegex(ValueError,'separate'):stream.drain(children)

    def test_fragmented_output_drain(self):
        import child88 as stream
        from unittest.mock import patch,Mock
        children={'B':Mock(),'C':Mock()}
        data={}
        for fd,label in ((10,'B'),(11,'C')):
            children[label].stdout.fileno.return_value=fd
            data[fd]=b''.join((('%s%02d:'%(label,i))*1024).encode('ascii') for i in range(64))
        counts={10:0,11:0}
        def read(fd,size):
            part=data[fd][:min(size,{10:1003,11:6001}[fd])]
            data[fd]=data[fd][len(part):]
            counts[fd]+=1
            return part
        def ready(r,w,x,t):
            return list(reversed(r)),[],[]
        with patch.object(stream.select,'select',ready),patch.object(stream.os,'read',read):
            self.assertEqual(stream.drain(children),{'B':262144,'C':262144})
        self.assertGreater(counts[10],counts[11])
        self.assertEqual(data,{10:b'',11:b''})

    def test_host_buffered_exit(self):
        import child89 as stream
        from unittest.mock import patch
        orig,check=stream.launch,stream.check_tail
        for reverse,codes,order in [(False,[7,0],['B','C']),(True,[0,7],['C','B'])]:
            started=[]
            reads=[]
            def launch(label,status):
                if label=='C':
                    self.assertEqual(started[0].returncode,codes[0])
                    self.assertFalse(started[0].stdout.closed)
                    self.assertFalse(reads)
                child=orig(label,status)
                started.append(child)
                return child
            def read(child,label,status):
                self.assertEqual([c.returncode for c in started],codes)
                reads.append(label)
                return check(child,label,status)
            with patch.object(stream,'launch',launch),patch.object(stream,'check_tail',read):
                self.assertTrue(stream.run_case(reverse))
            self.assertEqual(reads,order)
            self.assertTrue(all(c.stdin.closed and c.stdout.closed for c in started))

    def test_host_buffered_errors(self):
        import child89 as stream
        from unittest.mock import patch
        for old,new,err in [('range(16)','range(15)','short tail'),
                            ('range(16)','range(17)','tail mismatch'),
                            ('(label, i, code)','(label, 15-i, code)','tail mismatch'),
                            ('(label, i, code)','("C", i, code)','tail mismatch B'),
                            ('int(code)','0','wrong tail exit B')]:
            with patch.object(stream,'CHILD',stream.CHILD.replace(old,new)):
                with self.assertRaisesRegex(ValueError,err):stream.run_case(False)
        saved=[]
        orig=stream.launch
        def fail(label,status):
            if label=='C':raise OSError("replacement failed")
            saved.append(orig(label,status))
            return saved[0]
        with patch.object(stream,'launch',fail):
            with self.assertRaises(OSError):stream.trial()
        self.assertEqual(saved[0].returncode,7)
        self.assertTrue(saved[0].stdout.closed and saved[0].stdin.closed)

    def test_buffered_tail_reads(self):
        import child89 as stream
        from unittest.mock import patch,Mock
        child=Mock()
        child.stdout.fileno.return_value=12
        child.returncode=None
        with self.assertRaisesRegex(ValueError,'unconfirmed exit'):stream.check_tail(child,'B',7)
        child.returncode=7
        data=b''.join(('B%02d=7\n'%i).encode('ascii') for i in range(16))
        parts=[data[i:i+3] for i in range(0,96,3)]+[b'']
        with patch.object(stream.select,'select',return_value=([12],[],[])),patch.object(stream.os,'read',side_effect=parts):
            self.assertEqual(stream.check_tail(child,'B',7),96)
        with patch.object(stream.select,'select',side_effect=[([12],[],[])]*32+[([],[],[])]),patch.object(stream.os,'read',side_effect=parts):
            with self.assertRaisesRegex(ValueError,'tail timeout'):stream.check_tail(child,'B',7)

    def test_shell_wait_order(self):
        import pathlib,subprocess
        script=(pathlib.Path(__file__).resolve().parent/'c_126.sh').read_text()
        trace=r'''wait() {
            if [ "${FUNCNAME[1]}" = "_sahara126_follow_gate" ]; then
                printf "job_c %s %s %s\n" "$1" "$child_pid" "$result" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_follow_retry" ]; then
                printf "b_retry %s %s %s %s\n" "$1" "$retry_pid" "$retry_code" "$pair" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_after" ]; then
                printf "after %s %s %s %s\n" "$1" "$follow_pid" "$peer_pid" "$record" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_groups" ]; then
                if [ -n "$repeat_pid" ]; then
                    printf "repeated %s %s %s %s %s\n" "$1" "$repeat_pid" "$final_pid" "$ga" "$gb" >&3
                elif [ -n "${final_pid:-}" ]; then
                    printf "barrier %s %s %s %s\n" "$1" "$final_pid" "$ga" "$gb" >&3
                elif [ -n "$retry_pid" ]; then
                    printf "retried %s %s %s %s %s\n" "$1" "$retry_pid" "$retry_id" "$ga" "$gb" >&3
                else
                    printf "groups %s %s %s\n" "$1" "$ga" "$gb" >&3
                fi
            elif [ "${FUNCNAME[1]}" = "_sahara126_join" ] && [ -n "${group_id:-}" ]; then
                printf "inside %s %s %s %s %s\n" "$group_id" "$1" "$jl" "$jr" "$jp" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_isolate" ]; then
                printf "independent %s %s %s\n" "$1" "$other_pid" "$other_code" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_join" ]; then
                printf "join %s %s %s %s\n" "$1" "$jl" "$jr" "$jp" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_end" ] && [ -n "${lane:-}" ]; then
                printf "branch %s %s %s %s\n" "$lane" "$1" "$endpid" "$newpid" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_end" ]; then
                printf "end %s %s %s\n" "$1" "$endpid" "$newpid" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_chain" ]; then
                printf "chain %s %s %s %s\n" "$1" "$mid" "$again" "${last:-none}" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_pair" ] && [ "$mode" != gate ]; then
                printf "prereq %s %s %s %s %s\n" "$1" "$pl" "$pr" "$nl" "$nr" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_follow" ]; then
                printf "follow %s %s\n" "$1" "$pid" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_pair" ]; then
                printf "dual %s %s %s %s %s\n" "$1" "$pl" "$pr" "$nl" "$nr" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_limit" ]; then
                printf "limit %s %s %s %s\n" "$1" "$initial" "$retry" "$partner" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_replace" ]; then
                printf "replace %s %s %s %s\n" "$1" "$lp" "$rp" "${replacement:-none}" >&3
            elif [ "${FUNCNAME[1]}" = "_sahara126_jobs" ]; then
                printf "wait %s %s %s jobs\n" "$1" "$left" "$right" >&3
            else
                printf "wait %s %s %s %s\n" "$1" "$a" "$b" "${c:-none}" >&3
            fi
            builtin wait "$1"
        }'''
        result=subprocess.run(['bash','--noprofile','--norc','-c',script+'\nexec 3>&1\n'+trace+'\n_sahara126_children'],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout)
        rows=[line.split() for line in result.stdout.splitlines() if line.startswith('wait ')]
        self.assertEqual(len(rows),7)
        events=[line.split() for line in result.stdout.splitlines() if line.startswith(('prereq ','chain ','end '))]
        joins=[line.split() for line in result.stdout.splitlines() if line.startswith('join ')]
        branches=[line.split() for line in result.stdout.splitlines() if line.startswith('branch ')]
        original = [True]+[False]*11+[True]+[False]*3+[True]+[False]*7+[True]
        orders = [('RL',follow) for follow in original]
        orders += [(order,i==15) for order in ('LR','RL') for i in range(16)]
        independent=[line.split() for line in result.stdout.splitlines() if line.startswith(('join ','independent '))][-12:]
        for code in ('9','11'):
            group,independent=independent[:6],independent[6:]
            row=group[-1]
            self.assertEqual(row,['independent',row[1],row[1],code])
            self.assertTrue(row[1].isdigit())
            self.assertEqual([e[0] for e in group[:-1]],['join']*5)
            self.assertEqual(len({e[1] for e in group}),6)
        self.assertFalse(independent)
        orders += [('LR',False),('RL',True),('RL',False),('LR',True)]
        dependents=[line.split() for line in result.stdout.splitlines() if line.startswith('job_c ')]
        for order in ('AB','BA'):
            row=dependents.pop(0)
            self.assertTrue(row[1].isdigit())
            self.assertEqual(row,['job_c',row[1],row[1],order+'=0/0/exit-0/skip/run/0/7/0'])
        self.assertFalse(dependents)
        attempts=[line.split() for line in result.stdout.splitlines() if line.startswith('b_retry ')]
        for order in ('AB','BA'):
            for code in ('0','7'):
                attempt=attempts.pop(0)
                self.assertTrue(attempt[1].isdigit())
                self.assertEqual(attempt,['b_retry',attempt[1],attempt[1],code,order+'=0/0/exit-0/skip/run/0/7'])
        self.assertFalse(attempts)
        follows=[line.split() for line in result.stdout.splitlines() if line.startswith('after ')]
        for order in ('AB','BA'):
            for outcome in ('0/skip','0/skip','7/0'):
                left,right=follows[0][2:4]
                self.assertTrue(left.isdigit() and right.isdigit() and left!=right)
                for pid in ((left,right) if order=='AB' else (right,left)):
                    self.assertEqual(follows.pop(0),['after',pid,left,right,order+'=0/0/exit-'+outcome])
        self.assertFalse(follows)
        parents=[line.split() for line in result.stdout.splitlines() if line.startswith('groups ')]
        kids=[line.split() for line in result.stdout.splitlines() if line.startswith('inside ')]
        finals=[line.split() for line in result.stdout.splitlines() if line.startswith('barrier ')]
        retries=[line.split() for line in result.stdout.splitlines() if line.startswith('retried ')]
        stages=[(b,o,None) for b in ('A','B','both','none') for o in ('AB','BA')]
        stages.extend((b,o,m) for b in ('A','B') for o in ('AB','BA') for m in ('recover','limit'))
        for initial in ('AB','BA'):
            for remaining in ('none','A','B','both'):
                stages.extend([('both',initial,None),(remaining,initial[::-1],None)])
        stages.extend(('none',o,None) for o in ('AB','BA') for _ in range(4))
        repeat_rows=[line.split() for line in result.stdout.splitlines() if line.startswith('repeated ')]
        repeat_indices={len(stages)+i for i in (2,3,8,9)}
        stages.extend(('none',o,None) for o in ('AB','BA') for _ in range(6))
        for stage_index,(blocked,order,mode) in enumerate(stages):
            _,_,ga,gb=parents[0]
            self.assertTrue(ga.isdigit() and gb.isdigit() and ga!=gb)
            for pid in ((ga,gb) if order=='AB' else (gb,ga)):
                self.assertEqual(parents.pop(0),['groups',pid,ga,gb])
            n={'A':5,'B':5,'both':4,'none':6}[blocked]
            chunk,kids=kids[:n],kids[n:]
            pids={ga,gb}|{e[2] for e in chunk}
            self.assertEqual(len(pids),n+2)
            if mode:
                row=retries.pop(0)
                self.assertEqual(row,['retried',row[1],row[1],blocked,ga,gb])
                m=3 if mode=='recover' else 2
                second,kids=kids[:m],kids[m:]
                _,_,_,lpid,rpid,_=second[0]
                expected=[lpid,rpid] if blocked=='A' else [rpid,lpid]
                self.assertEqual(second[:2],[['inside',blocked,pid,lpid,rpid,'none'] for pid in expected])
                if m==3:
                    follow=second[2][-1]
                    self.assertEqual(second[2],['inside',blocked,follow,lpid,rpid,follow])
                pids.update([row[1]]+[e[2] for e in second])
                self.assertEqual(len(pids),n+3+m)
                self.assertTrue(all(p.isdigit() for p in pids))
            if blocked=='none' or mode=='recover':
                event=finals.pop(0)
                self.assertTrue(event[1].isdigit() and event[1] not in pids)
                self.assertEqual(event,['barrier',event[1],event[1],ga,gb])
                if stage_index in repeat_indices:
                    nxt=repeat_rows.pop(0)
                    self.assertTrue(nxt[1].isdigit() and nxt[1] not in pids and nxt[1]!=event[1])
                    self.assertEqual(nxt,['repeated',nxt[1],nxt[1],event[1],ga,gb])
            for group in ('A','B'):
                rows_in=[e for e in chunk if e[1]==group]
                _,_,_,lp,rp,_=rows_in[0]
                for pid in ((lp,rp) if group=='A' else (rp,lp)):
                    self.assertEqual(rows_in.pop(0),['inside',group,pid,lp,rp,'none'])
                if blocked not in (group,'both'):
                    last=rows_in[0][-1]
                    self.assertEqual(rows_in.pop(0),['inside',group,last,lp,rp,last])
                self.assertFalse(rows_in)
        self.assertFalse(parents or kids or finals or retries or repeat_rows)
        for order,follow in orders:
            _,_,left,right,_=joins[0]
            for pid in ((left,right) if order=='LR' else (right,left)):
                self.assertEqual(joins.pop(0),['join',pid,left,right,'none'])
            self.assertTrue(left.isdigit() and right.isdigit() and left!=right)
            if follow:
                last=joins[0][-1]
                self.assertTrue(last.isdigit() and last not in (left,right))
                self.assertEqual(joins.pop(0),['join',last,left,right,last])
        self.assertFalse(joins)
        self.assertEqual(len(branches),38)
        for side in ('L','R'):
            trace=[e for e in branches if e[1]==side]
            for count in ([2, 2, 2, 2, 1, 1, 1, 2, 2, 2, 2] if side=='L' else [2, 2, 1, 2, 2, 1, 2, 1, 2, 2, 2]):
                first=trace[0][2]
                self.assertTrue(first.isdigit())
                self.assertEqual(trace.pop(0),['branch',side,first,first,'none'])
                if count==2:
                    new=trace[0][2]
                    self.assertTrue(new.isdigit() and first!=new)
                    self.assertEqual(trace.pop(0),['branch',side,new,first,new])
            self.assertFalse(trace)
        self.assertEqual(len(events),38)
        for count,steps,finals in [(2,'MF',0),(4,'MRF',0),(4,'MR',0),(4,'',0),(4,'MR',2),(2,'M',2),(2,'M',1)]:
            group,events=events[:count],events[count:]
            lp,rp=group[0][2:4]
            self.assertEqual(group[:2],[['prereq',pid,lp,rp,'none','none'] for pid in (lp,rp)])
            if count==4:
                l,r=group[-1][4:]
                self.assertEqual(group[2:],[['prereq',pid,lp,rp,l,r] for pid in (r,l)])
            ids=[e[1] for e in group]
            seen=['none']*3
            for step in steps:
                e=events.pop(0)
                ids.append(e[1])
                seen['MRF'.index(step)]=e[1]
                self.assertEqual(e,['chain',e[1]]+seen)
            if finals:
                _,pid,_,_=events[0]
                self.assertEqual(events.pop(0),['end',pid,pid,'none'])
                ids.append(pid)
                if finals==2:
                    retry=events[0][1]
                    self.assertEqual(events.pop(0),['end',retry,pid,retry])
                    ids.append(retry)
            self.assertTrue(all(pid.isdigit() for pid in ids))
            self.assertEqual(len(ids),len(set(ids)))
        self.assertFalse(events)
        dual=[line.split() for line in result.stdout.splitlines() if line.startswith('dual ')]
        self.assertEqual(len(dual),24)
        trace_rows=[line.split() for line in result.stdout.splitlines() if line.startswith(('dual ','follow '))]
        for count,run in [(2,True),(3,True),(3,True),(4,False),(4,False),(4,True),(4,False)]:
            group,trace_rows=trace_rows[:count],trace_rows[count:]
            self.assertTrue(all(r[0]=='dual' for r in group))
            if run:
                name,actual,pid=trace_rows.pop(0)
                self.assertEqual((name,actual),('follow',pid))
                self.assertTrue(pid.isdigit() and pid not in [r[1] for r in group])
        self.assertEqual(trace_rows,[])
        for i,sides in [(0,''),(2,'L'),(5,'R'),(8,'RL'),(12,'RL'),(16,'RL'),(20,'RL')]:
            _,_,pl,pr,_,_=dual[i]
            self.assertTrue(pl.isdigit() and pr.isdigit() and pl!=pr)
            self.assertEqual(dual[i:i+2],[['dual',pid,pl,pr,'none','none'] for pid in (pl,pr)])
            if sides:
                nl,nr=dual[i+2][-2:]
                self.assertEqual((nl!='none',nr!='none'),('L' in sides,'R' in sides))
                retries=[nr if side=='R' else nl for side in sides]
                self.assertTrue(all(pid.isdigit() for pid in retries))
                self.assertEqual(len(set([pl,pr]+retries)),2+len(sides))
                self.assertEqual(dual[i+2:i+2+len(sides)],[['dual',pid,pl,pr,nl,nr] for pid in retries])
        limits=[line.split() for line in result.stdout.splitlines() if line.startswith('limit ')]
        self.assertEqual(len(limits),8)
        for i in (0,2,5):
            _,_,initial,_,partner=limits[i]
            self.assertTrue(initial.isdigit() and partner.isdigit() and initial!=partner)
            self.assertEqual(limits[i],['limit',initial,initial,'none',partner])
            retry=limits[i+1][3]
            if i==0:
                self.assertEqual(retry,'none')
            else:
                self.assertTrue(retry.isdigit() and retry not in (initial,partner))
                self.assertEqual(limits[i+1],['limit',retry,initial,retry,partner])
            self.assertEqual(limits[i+(2 if i else 1)],['limit',partner,initial,retry,partner])
        pairs=[line.split() for line in result.stdout.splitlines() if line.startswith('replace ')]
        self.assertEqual(len(pairs),6)
        for i in (0,3):
            _,_,lp,rp,_=pairs[i]
            new=pairs[i+1][-1]
            self.assertTrue(all(pid.isdigit() for pid in [lp,rp,new]))
            self.assertEqual(len({lp,rp,new}),3)
            first,last=(lp,rp) if i==0 else (rp,lp)
            self.assertEqual(pairs[i:i+3],[['replace',first,lp,rp,'none'],['replace',new,lp,rp,new],['replace',last,lp,rp,new]])
        _,_,a,b,c=rows[2]
        self.assertTrue(all(pid.isdigit() for pid in [a,b,c]))
        self.assertEqual(len({a,b,c}),3)
        self.assertEqual(rows[:3],[['wait',b,a,b,'none'],['wait',c,a,b,c],['wait',a,a,b,c]])
        for offset in (3,5):
            _,_,left,right,_=rows[offset]
            self.assertTrue(left.isdigit() and right.isdigit())
            self.assertNotEqual(left,right)
            order=(left,right) if offset==3 else (right,left)
            self.assertEqual(rows[offset:offset+2],[['wait',pid,left,right,'jobs'] for pid in order])
        self.assertIn('S126 PASS: tokens OK, waited B=7 C=3 A=0.',result.stdout)
        self.assertFalse(result.stderr)

    def test_shell_wait_errors(self):
        import pathlib,subprocess
        script=(pathlib.Path(__file__).resolve().parent/'c_126.sh').read_text()
        for old,new in [('( exit 0 )','( exit 3 )'),('( exit 7 )','( exit 0 )'),
                        ('( exit 3 )','( exit 7 )'),('if wait "$a"','if wait "$c"'),
                        ('if wait "$c"','if wait "$a"'),('if wait "$b"','if wait "$a"'),
                        ('c=$!','c=$b'),('local a b c sa sb sc','local a b c sa sb sc; echo noise >&2'),
                        ('local left right first second one two','local left right first second one two; echo noise >&2')]:
            self.assertEqual(script.count(old),1)
            result=subprocess.run(['bash','--noprofile','--norc','-c',script.replace(old,new)+'\n_sahara126_children'],capture_output=True,text=True)
            self.assertEqual(result.returncode,2,(old,result.stdout))
            self.assertNotIn('S126 PASS',result.stdout)

    def test_host_bash(self):
        import waitcheck126 as host, pathlib
        from unittest.mock import patch,Mock
        self.assertTrue(host.trial())
        self.assertEqual(host.SCRIPT_HASH,hashlib.sha256((pathlib.Path(host.__file__).parent/'c_126.sh').read_bytes()).hexdigest())
        with patch.object(host,'SCRIPT_HASH','0'*64),patch.object(host.subprocess,'Popen') as launch:
            with self.assertRaisesRegex(ValueError,'script content'):host.trial()
            launch.assert_not_called()
        output=host.EXPECTED.encode('ascii')
        for rc,out,err in [(2,output,b''),(0,output,b'error'),(0,output+b'X',b''),(0,b'',b'')]:
            proc=Mock(returncode=rc)
            proc.communicate.return_value=(out,err)
            with patch.object(host.subprocess,'Popen',return_value=proc):
                with self.assertRaisesRegex(ValueError,'Bash child output'):host.trial()

    def test_host_streams(self):
        import child91 as s
        from unittest.mock import patch
        started=[]
        launch=s.subprocess.Popen
        def spawn(*args,**kwargs):
            child=launch(*args,**kwargs)
            started.append(child)
            return child
        with patch.object(s.subprocess,'Popen',spawn):
            self.assertTrue(s.trial())
        self.assertEqual([c.args[-2:] for c in started],[['1','0'],['2','7']])
        self.assertEqual([c.returncode for c in started],[0,7])
        self.assertTrue(all(c.stdout.closed and c.stderr.closed for c in started))

    def test_stream_failures(self):
        import child91 as s
        from unittest.mock import patch
        for before,after,why in [('range(32)','range(31)','short stream'),
                                ('range(32)','range(33)','wrong stream data'),
                                ('fd == 1','fd == 2','wrong stream data'),
                                ('(tag, n)','(tag, 31-n)','wrong stream data'),
                                ('int(sys.argv[2])','4','wrong stream exit')]:
            self.assertIn(before,s.CHILD)
            with patch.object(s,'CHILD',s.CHILD.replace(before,after)):
                for first in (1,2):
                    with self.assertRaisesRegex(ValueError,why):s.run_case(first,0)

    def test_stream_guards(self):
        import child91 as s
        from unittest.mock import Mock,patch
        out,err=Mock(),Mock()
        out.fileno.return_value=13
        err.fileno.return_value=14
        with self.assertRaisesRegex(ValueError,'merged'):s.drain(out,out)
        for fds,msg in [([], 'timeout'),([12], 'unexpected')]:
            with patch.object(s.select,'select',return_value=(fds,[],[])):
                with self.assertRaisesRegex(ValueError,msg):s.drain(out,err)
        data={13:b''.join((('O%02d:'%i)*1024).encode('ascii') for i in range(32)),
              14:b''.join((('E%02d:'%i)*1024).encode('ascii') for i in range(32))}
        def read(fd,n):
            chunk=data[fd][:min(n,1701 if fd==13 else 5103)]
            data[fd]=data[fd][len(chunk):]
            return chunk
        with patch.object(s.select,'select',lambda r,w,x,t:(r[::-1],[],[])),patch.object(s.os,'read',read):
            self.assertEqual(s.drain(out,err),{'O':131072,'E':131072})

    def test_host_interleave(self):
        import child92 as s
        from unittest.mock import patch
        started=[]
        launch=s.subprocess.Popen
        def spawn(*args,**kwargs):
            child=launch(*args,**kwargs)
            started.append(child)
            return child
        with patch.object(s.subprocess,'Popen',spawn):
            self.assertTrue(s.trial())
        self.assertEqual([c.args[-2:] for c in started],[['1','0'],['2','7']])
        self.assertEqual([c.returncode for c in started],[0,7])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed and c.stderr.closed for c in started))

    def test_interleave_failures(self):
        import child92 as s
        from unittest.mock import patch
        for before,after,why in [('range(32)','range(31)','early EOF'),
                                ('fd == 1','fd == 2','wrong block'),
                                ('(tag, n)','(tag, 31-n)','wrong block'),
                                ('chr(65+n)','chr(66+n)','early EOF'),
                                ('sys.exit(int(sys.argv[2]))','os.write(2,bad_byte)\nsys.exit(0)'.replace('bad_byte','"X".encode("ascii")'),'trailing output'),
                                ('int(sys.argv[2])','4','wrong child exit')]:
            self.assertIn(before,s.CHILD)
            with patch.object(s,'CHILD',s.CHILD.replace(before,after)):
                for first in (1,2):
                    with self.assertRaisesRegex(ValueError,why):s.run_case(first,0)

    def test_interleave_ack(self):
        import child92 as s
        from unittest.mock import Mock,patch
        child=Mock()
        child.stdin.fileno.return_value=11
        child.stdout.fileno.return_value=12
        child.stderr.fileno.return_value=13
        with patch.object(s.select,'select',return_value=([],[],[])):
            with self.assertRaisesRegex(ValueError,'timeout'):s.exchange(child)
        positions={12:0,13:0}
        acks=[]
        def read(fd,size):
            if len(acks)==32:return b''
            tag={12:'O',13:'E'}[fd]
            data=(('%s%02d:'%(tag,len(acks)))*1024).encode('ascii')
            offset=positions[fd]
            chunk=data[offset:offset+min(size,1001 if fd==12 else 1503)]
            positions[fd]+=len(chunk)
            return chunk
        def write(fd,data):
            self.assertEqual(fd,11)
            self.assertEqual(positions,{12:4096,13:4096})
            self.assertEqual(data,bytes([65+len(acks)]))
            acks.append(data)
            positions.update({12:0,13:0})
            return 1
        with patch.object(s.select,'select',lambda r,w,x,t:(r[::-1],[],[])),patch.object(s.os,'read',read),patch.object(s.os,'write',write):
            self.assertTrue(s.exchange(child))
        self.assertEqual(len(acks),32)
        child.stdin.close.assert_called_once()

    def test_host_halfclose(self):
        import child93 as s
        from unittest.mock import patch
        started=[]
        launch=s.subprocess.Popen
        def spawn(*args,**kwargs):
            child=launch(*args,**kwargs)
            started.append(child)
            return child
        with patch.object(s.subprocess,'Popen',spawn):
            self.assertTrue(s.trial())
        self.assertEqual([c.args[-2:] for c in started],[['1','0'],['2','7']])
        self.assertEqual([c.returncode for c in started],[0,7])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed and c.stderr.closed for c in started))

    def test_halfclose_failures(self):
        import child93 as s
        from unittest.mock import patch
        for before,after,why in [('os.close(first)','os.write(first, "X".encode("ascii"))\n    os.close(first)','closed pipe'),
                                ('other == 1','other == 2','wrong reply'),
                                ('(tag, n)','(tag, 31-n)','wrong reply'),
                                ('range(32)','range(33)','wrong reply|unexpected output|trailing output'),
                                ('sys.exit(int(sys.argv[2]))','os.write(other,"X".encode("ascii"))\nsys.exit(0)','trailing output'),
                                ('int(sys.argv[2])','4','wrong exit status')]:
            self.assertIn(before,s.CHILD)
            with patch.object(s,'CHILD',s.CHILD.replace(before,after)):
                for first in (1,2):
                    with self.assertRaisesRegex(ValueError,why):s.run_case(first,0)

    def test_halfclose_protocol(self):
        import child93 as s
        from unittest.mock import Mock,patch
        child=Mock()
        child.poll.return_value=None
        child.stdin.fileno.return_value=11
        child.stdout.fileno.return_value=12
        child.stderr.fileno.return_value=13
        with patch.object(s.select,'select',return_value=([],[],[])):
            with self.assertRaisesRegex(ValueError,'timeout'):s.exchange(child,1)
        with patch.object(s,'read_ready',return_value=b''),patch.object(s.select,'select',return_value=([13],[],[])):
            with self.assertRaisesRegex(ValueError,'before P'):s.exchange(child,1)
        child.poll.return_value=7
        with patch.object(s,'read_ready',return_value=b''):
            with self.assertRaisesRegex(ValueError,'early child exit'):s.exchange(child,1)
        child.poll.return_value=None
        events=[]
        payload=b''.join((('E%02d:'%i)*1024).encode('ascii') for i in range(32))
        pending=[payload[i:i+1001] for i in range(0,len(payload),1001)]
        def read(fd):
            if not events:
                self.assertEqual(fd,12)
                events.append('EOF1')
                return b''
            self.assertEqual(fd,13)
            if pending:
                self.assertEqual(events[-1],b'P')
                return pending.pop(0)
            self.assertEqual(events[-1],b'Q')
            events.append('EOF2')
            return b''
        def write(fd,data):
            self.assertEqual(fd,11)
            if data==b'Q':self.assertFalse(pending)
            events.append(data)
            return 1
        with patch.object(s.select,'select',return_value=([],[],[])),patch.object(s,'read_ready',read),patch.object(s.os,'write',write):
            self.assertEqual(s.exchange(child,1),131072)
        self.assertEqual(events,['EOF1',b'P',b'Q','EOF2'])
        child.stdin.close.assert_called_once()

    def test_host_input_eof(self):
        import child94 as s
        from unittest.mock import patch
        started=[]
        launch=s.subprocess.Popen
        drain=s.child91.drain
        def spawn(*args,**kwargs):
            child=launch(*args,**kwargs)
            started.append(child)
            return child
        def read(out,err):
            self.assertTrue(started[-1].stdin.closed)
            return drain(out,err)
        with patch.object(s.subprocess,'Popen',spawn),patch.object(s.child91,'drain',read):
            self.assertTrue(s.trial())
        self.assertEqual([c.args[-2:] for c in started],[['1','0'],['2','7']])
        self.assertEqual([c.returncode for c in started],[0,7])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed and c.stderr.closed for c in started))

    def test_input_eof_failures(self):
        import child94 as s
        from unittest.mock import patch
        for old,new,why in [('"R".encode','"X".encode','acknowledgement'),
                            ('fd == 1','fd == 2','wrong stream data'),
                            ('(tag, n)','(tag, 31-n)','wrong stream data'),
                            ('int(sys.argv[2])','4','wrong exit status')]:
            self.assertIn(old,s.CHILD)
            with patch.object(s,'CHILD',s.CHILD.replace(old,new)):
                for first in (1,2):
                    with self.assertRaisesRegex(ValueError,why):s.run_case(first,0)
        with patch.object(s,'CHILD',s.CHILD.replace('I%02d:', 'X%02d:')):
            with self.assertRaises((OSError,ValueError)):s.run_case(1,0)

    def test_input_eof_protocol(self):
        import child94 as s
        from unittest.mock import patch,Mock
        captured=bytearray()
        def write(fd,data):
            self.assertEqual(fd,11)
            self.assertLessEqual(len(data),512)
            captured.extend(data[:137])
            return min(len(data),137)
        with patch.object(s.select,'select',return_value=([],[11],[])),patch.object(s.os,'write',write):
            self.assertEqual(s.send_input(11),131072)
        self.assertEqual(captured,b''.join((('I%02d:'%i)*1024).encode('ascii') for i in range(32)))
        with patch.object(s.select,'select',return_value=([],[],[])):
            with self.assertRaisesRegex(ValueError,'timeout'):s.send_input(11)
        with patch.object(s.select,'select',return_value=([],[11],[])),patch.object(s.os,'write',return_value=0):
            with self.assertRaisesRegex(ValueError,'write failed'):s.send_input(11)
        child=Mock()
        child.poll.return_value=None
        child.stdout.fileno.return_value=12
        child.stderr.fileno.return_value=13
        for fd in (12,13):
            with patch.object(s,'send_input',return_value=131072),patch.object(s.select,'select',side_effect=[([12],[],[]),([fd],[],[])]),patch.object(s.os,'read',return_value=b'R'):
                with self.assertRaisesRegex(ValueError,'before input close'):s.exchange(child)
        child.stdin.close.assert_not_called()

    def test_host_duplex(self):
        import child95 as s
        from unittest.mock import patch
        started=[]
        launch=s.subprocess.Popen
        def spawn(*args,**kwargs):
            child=launch(*args,**kwargs)
            started.append(child)
            return child
        with patch.object(s.subprocess,'Popen',spawn):
            self.assertTrue(s.trial())
        self.assertEqual([c.args[-2:] for c in started],[['1','0'],['2','7']])
        self.assertEqual([c.returncode for c in started],[0,7])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed and c.stderr.closed for c in started))

    def test_duplex_failures(self):
        import child95 as s
        from unittest.mock import patch,Mock
        for old,new,why in [('fd == 1','fd == 2','wrong reply'),
                            ('(tag, n)','(tag, 31-n)','wrong reply'),
                            ('int(sys.argv[2])','4','wrong duplex exit')]:
            self.assertIn(old,s.CHILD)
            with patch.object(s,'CHILD',s.CHILD.replace(old,new)):
                for first in (1,2):
                    with self.assertRaisesRegex(ValueError,why):s.run_case(first,0)
        child=Mock()
        child.stdin.fileno.return_value=11
        child.stdout.fileno.return_value=12
        child.stderr.fileno.return_value=13
        for result,msg in [(([],[],[]),'timeout'),(([12],[],[]),'short reply'),
                           (([],[11],[]),'write failed'),(([],[15],[]),'unexpected input')]:
            with patch.object(s.select,'select',return_value=result),patch.object(s.os,'read',return_value=b''),patch.object(s.os,'write',return_value=0):
                with self.assertRaisesRegex(ValueError,msg):s.exchange(child)
        child.stderr.fileno.return_value=12
        with self.assertRaisesRegex(ValueError,'separate pipes'):s.exchange(child)

    def test_duplex_protocol(self):
        import child95 as s
        from unittest.mock import patch,Mock
        child=Mock()
        child.stdin.fileno.return_value=11
        child.stdout.fileno.return_value=12
        child.stderr.fileno.return_value=13
        packets={fd:b''.join((('%s%02d:'%(tag,i))*1024).encode('ascii') for i in range(32))
                 for fd,tag in [(11,'I'),(12,'O'),(13,'E')]}
        pos={11:0,12:0,13:0}
        mixed=[]
        def select(r,w,x,t):
            ready=[fd for fd in reversed(r) if pos[fd]<pos[11]//4096*4096 or pos[11]==131072]
            if pos[11]>=4096 and min(pos[12],pos[13])<4096:self.assertFalse(w)
            if ready and w:mixed.append(True)
            return ready,w,[]
        def read(fd,size):
            idx=pos[fd]
            end=min(idx+size,idx+(317 if fd==12 else 1703),pos[11]//4096*4096)
            pos[fd]=end
            return packets[fd][idx:end]
        def write(fd,data):
            self.assertEqual(fd,11)
            self.assertLessEqual(len(data),512)
            if pos[11]>=4096:self.assertGreaterEqual(min(pos[12],pos[13]),4096)
            count=min(157,len(data))
            self.assertEqual(data[:count],packets[fd][pos[fd]:pos[fd]+count])
            pos[fd]+=count
            return count
        with patch.object(s.select,'select',select),patch.object(s.os,'read',read),patch.object(s.os,'write',write):
            self.assertEqual(s.exchange(child),{'I':131072,'O':131072,'E':131072})
        self.assertTrue(mixed)
        child.stdin.close.assert_called_once()

    def test_host_early_close(self):
        import child96 as s
        from unittest.mock import patch
        started=[]
        events=[]
        launch=s.subprocess.Popen
        closed=s.check_closed
        drain=s.child91.drain
        def spawn(*args,**kwargs):
            child=launch(*args,**kwargs)
            started.append(child)
            return child
        def check(fd):
            self.assertTrue(closed(fd))
            events.append('EPIPE')
            return True
        def read(out,err):
            self.assertTrue(started[-1].stdin.closed)
            counts=drain(out,err)
            events.append('EOF')
            return counts
        with patch.object(s.subprocess,'Popen',spawn),patch.object(s,'check_closed',check),patch.object(s.child91,'drain',read):
            self.assertTrue(s.trial())
        self.assertEqual(events,['EPIPE','EOF']*2)
        self.assertEqual([c.args[-2:] for c in started],[['1','0'],['2','7']])
        self.assertEqual([c.returncode for c in started],[0,7])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed and c.stderr.closed for c in started))

    def test_early_close_failures(self):
        import child96 as s
        from unittest.mock import patch
        for old,new,why in [('"R".encode','"X".encode','acknowledgement'),
                            ('fd == 1','fd == 2','wrong stream data'),
                            ('range(32)','range(31)','short stream'),
                            ('int(sys.argv[2])','4','wrong child exit')]:
            self.assertIn(old,s.CHILD)
            with patch.object(s,'CHILD',s.CHILD.replace(old,new)):
                for first in (1,2):
                    with self.assertRaisesRegex(ValueError,why):s.run_case(first,0)
        # Keep the reader open until the extra byte arrives.
        bad=s.CHILD.replace('os.close(0)','pass').replace('for fd in (first, 3-first):','os.read(0,1)\n    sys.exit(3)\n    for fd in (first, 3-first):')
        with patch.object(s,'CHILD',bad):
            with self.assertRaisesRegex(ValueError,'still accepted'):s.run_case(1,0)

    def test_early_close_errors(self):
        import child96 as s
        from unittest.mock import patch
        import errno
        with patch.object(s.signal,'getsignal',return_value=s.signal.SIG_DFL),patch.object(s.os,'write') as write:
            with self.assertRaisesRegex(ValueError,'SIGPIPE'):s.check_closed(11)
            write.assert_not_called()
        with patch.object(s.signal,'getsignal',return_value=s.signal.SIG_IGN):
            for code in (errno.EBADF,errno.EIO,errno.EINTR):
                with patch.object(s.os,'write',side_effect=OSError(code,'test')):
                    with self.assertRaises(OSError) as err:s.check_closed(11)
                    self.assertEqual(err.exception.errno,code)
            with patch.object(s.os,'write',side_effect=OSError(errno.EPIPE,'closed')) as write:
                self.assertTrue(s.check_closed(11))
                write.assert_called_once_with(11,b'X')
            for count in (0,1):
                with patch.object(s.os,'write',return_value=count):
                    with self.assertRaisesRegex(ValueError,'still accepted'):s.check_closed(11)

    def test_host_sibling(self):
        import child97 as s
        from unittest.mock import patch
        children=[]
        events=[]
        spawn=s.subprocess.Popen
        check=s.early.check_closed
        expect=s.pair.expect
        send=s.pair.send
        drain=s.streams.drain
        def launch(*args,**kwargs):
            c=spawn(*args,**kwargs)
            children.append(c)
            return c
        def closed(fd):
            self.assertEqual(fd,children[-1].stdin.fileno())
            self.assertTrue(check(fd))
            events.append('EPIPE')
        def reply(c,token):
            expect(c,token)
            events.append(token)
        def command(c,token):
            if token=='Q':self.assertIsNotNone(children[-1].returncode)
            events.append(token)
            send(c,token)
        def collect(out,err):
            self.assertTrue(children[-1].stdin.closed)
            self.assertIs(out,children[-1].stdout)
            self.assertIs(err,children[-1].stderr)
            events.append('drain')
            return drain(out,err)
        with patch.object(s.subprocess,'Popen',launch),patch.object(s.early,'check_closed',closed),patch.object(s.pair,'expect',reply),patch.object(s.pair,'send',command),patch.object(s.streams,'drain',collect):
            self.assertTrue(s.trial())
        self.assertEqual(events,['A','EPIPE','P','Y','drain','Q']*2)
        self.assertEqual([c.returncode for c in children],[0,7,7,0])
        self.assertEqual([c.args[-2] for c in children[1::2]],['1','2'])
        self.assertTrue(all(p.closed for c in children for p in (c.stdin,c.stdout,c.stderr) if p is not None))

    def test_sibling_failures(self):
        import child97 as s
        from unittest.mock import patch
        for old,new,msg in [('"R".encode','"X".encode','acknowledgement'),
                            ('fd == 1','fd == 2','wrong stream data'),
                            ('range(32)','range(31)','short stream'),
                            ('int(sys.argv[2])','4','wrong B exit')]:
            self.assertIn(old,s.early.CHILD)
            with patch.object(s.early,'CHILD',s.early.CHILD.replace(old,new)):
                with self.assertRaisesRegex(ValueError,msg):s.run_case(1,0,7)
        with patch.object(s.pair,'CHILD',s.pair.CHILD.replace('int(sys.argv[2])','4')):
            with self.assertRaisesRegex(ValueError,'exit status'):s.run_case(2,7,0)

    def test_sibling_cleanup(self):
        import child97 as s
        from unittest.mock import patch
        spawn=s.subprocess.Popen
        for failed_launch in (True,False):
            children=[]
            def launch(*args,**kwargs):
                if children and failed_launch:raise OSError('second launch failed')
                c=spawn(*args,**kwargs)
                children.append(c)
                return c
            bad=s.pair.CHILD.replace('"Y".encode','"N".encode')
            self.assertNotEqual(bad,s.pair.CHILD)
            with patch.object(s.subprocess,'Popen',launch),patch.object(s.pair,'CHILD',bad),patch.object(s.streams,'drain') as collect:
                if failed_launch:
                    with self.assertRaisesRegex(OSError,'second launch'):s.run_case(1,0,7)
                else:
                    with self.assertRaisesRegex(ValueError,'wrong child reply'):s.run_case(2,7,0)
                collect.assert_not_called()
            self.assertEqual(len(children),1 if failed_launch else 2)
            for c in children:
                self.assertIsNotNone(c.returncode)
                self.assertTrue(all(p.closed for p in (c.stdin,c.stdout,c.stderr) if p is not None))

    def test_host_four_pipes(self):
        import child98 as s
        from unittest.mock import patch
        started=[]
        launch=s.launch
        def spawn(label,code):
            c=launch(label,code)
            started.append(c)
            return c
        with patch.object(s,'launch',spawn):
            self.assertTrue(s.trial())
        self.assertEqual([c.args[-2] for c in started],['B','C','C','B'])
        self.assertEqual([c.returncode for c in started],[7,0,7,0])
        self.assertTrue(all(c.stdin.closed and c.stdout.closed and c.stderr.closed for c in started))
        started=[]
        def fail(label,code):
            if started:raise OSError("second launch failed")
            return spawn(label,code)
        with patch.object(s,'launch',fail):
            with self.assertRaisesRegex(OSError,'second launch'):s.run_case(False)
        self.assertIsNotNone(started[0].returncode)
        self.assertTrue(started[0].stdin.closed and started[0].stdout.closed and started[0].stderr.closed)

    def test_four_pipe_failures(self):
        import child98 as s
        from unittest.mock import patch
        for old,new,msg in [('(label, tag, n)','("X", tag, n)','wrong block'),
                            ('fd == 1','fd == 2','wrong block'),
                            ('(label, tag, n)','(label, tag, 31-n)','wrong block'),
                            ('range(32)','range(31)','early EOF'),
                            ('chr(65+n)','chr(66+n)','early EOF'),
                            ('int(sys.argv[2])','4','wrong exit status'),
                            ('sys.exit(int(sys.argv[2]))','os.write(2,"X".encode("ascii"))\nsys.exit(0)','trailing data')]:
            self.assertIn(old,s.CHILD)
            with patch.object(s,'CHILD',s.CHILD.replace(old,new)):
                with self.assertRaisesRegex(ValueError,msg):s.run_case(False)

    def test_four_pipe_rounds(self):
        import child98 as s
        from unittest.mock import Mock,patch
        children={'B':Mock(),'C':Mock()}
        tags={12:'BO',13:'BE',14:'CO',15:'CE'}
        for label,fd in [('B',12),('C',14)]:
            children[label].stdout.fileno.return_value=fd
            children[label].stderr.fileno.return_value=fd+1
        with patch.object(s.select,'select',return_value=([],[],[])),patch.object(s.pair,'send') as send:
            with self.assertRaisesRegex(ValueError,'timeout'):s.exchange(children)
            send.assert_not_called()
        counts=dict.fromkeys(tags,0)
        acks=[]
        def read(fd,size):
            n=len(acks)//2
            if n==32:return b''
            block=(('%s%02d'%(tags[fd],n))*1024).encode('ascii')
            start=counts[fd]
            chunk=block[start:start+min(size,331+(fd-12)*421)]
            counts[fd]+=len(chunk)
            return chunk
        def send(child,value):
            self.assertTrue(all(x==4096 for x in counts.values()))
            self.assertIs(child,children['BC'[len(acks)%2]])
            self.assertEqual(value,chr(65+len(acks)//2))
            acks.append(value)
            if len(acks)%2==0:counts.update(dict.fromkeys(tags,0))
        with patch.object(s.select,'select',lambda r,w,x,t:(r[::-1],[],[])),patch.object(s.os,'read',read),patch.object(s.pair,'send',send):
            self.assertTrue(s.exchange(children))
        self.assertEqual(len(acks),64)
        children['C'].stderr.fileno.return_value=12
        with self.assertRaisesRegex(ValueError,'four separate'):s.exchange(children)

    def test_host_handoff(self):
        import child99 as s
        from unittest.mock import patch
        launch,read,send,expect=s.launch,s.read_round,s.pair.send,s.pair.expect
        for keep,retire in [('B','C'),('C','B')]:
            children={}
            rounds=[]
            ready=[]
            def spawn(label,start,stop,code):
                if label=='D':
                    self.assertEqual(children[retire].returncode,7)
                    self.assertIsNone(children[keep].poll())
                    self.assertEqual(len(rounds),16)
                children[label]=launch(label,start,stop,code)
                return children[label]
            def check(active,n):
                self.assertEqual(n,len(rounds))
                self.assertEqual(set(active),{'B','C'} if n<16 else {keep,'D'})
                self.assertIs(active[keep],children[keep])
                read(active,n)
                rounds.append(n)
            def signal(child,token):
                if child is children[keep] and token==chr(65+15):
                    self.assertIn('D',ready)
                send(child,token)
            def greeting(child,token):
                expect(child,token)
                ready.append(token)
            with patch.object(s,'launch',spawn),patch.object(s,'read_round',check),patch.object(s.pair,'send',signal),patch.object(s.pair,'expect',greeting):
                self.assertTrue(s.run_case(keep,retire))
            self.assertEqual(rounds,list(range(32)))
            self.assertEqual(ready,['B','C','D'])
            self.assertEqual([children[k].returncode for k in (keep,retire,'D')],[0,7,0])
            self.assertTrue(all(p.closed for c in children.values() for p in (c.stdin,c.stdout,c.stderr)))

    def test_handoff_failures(self):
        import child99 as s
        from unittest.mock import patch
        for a,b,msg in [('(label, tag, n)','(label, tag, n-1 if n==16 else n)','round 17'),
                        ('(label, tag, n)','("C" if label=="D" else label, tag, n)','round 17'),
                        ('sys.exit(code)','sys.exit(0)','wrong exit code'),
                        ('sys.exit(code)','os.write(2,"X".encode("ascii"))\nsys.exit(code)','extra data')]:
            self.assertIn(a,s.CHILD)
            with patch.object(s,'CHILD',s.CHILD.replace(a,b)):
                with self.assertRaisesRegex(ValueError,msg):s.run_case('B','C')

    def test_handoff_cleanup(self):
        import child99 as s
        from unittest.mock import patch
        launch=s.launch
        for fail in ('C','D'):
            started=[]
            def spawn(label,*args):
                if label==fail:raise OSError('launch failed')
                child=launch(label,*args)
                started.append(child)
                return child
            with patch.object(s,'launch',spawn):
                with self.assertRaisesRegex(OSError,'launch failed'):s.run_case('C','B')
            self.assertEqual(len(started),1 if fail=='C' else 2)
            self.assertTrue(all(c.returncode is not None for c in started))
            self.assertTrue(all(p.closed for c in started for p in (c.stdin,c.stdout,c.stderr)))

    def test_pipeline_statuses(self):
        import subprocess,pathlib
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            for a,b in [(0,0),(0,7),(7,0),(7,7),(3,4)]:
                cmd=src+'\n'+flags+'\n_sahara126_pipe T %d %d'%(a,b)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],text=True,capture_output=True,timeout=8)
                self.assertEqual(p.returncode,0,p.stderr)
                self.assertEqual(p.stdout.splitlines()[-1],'T/32/%d/%d'%(a,b))
                self.assertFalse(p.stderr)

    def test_pipeline_failures(self):
        import subprocess,pathlib
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('-lt 32','-lt 31'),('-lt 32','-lt 33'),
                        ('"$1" "$i" || return 125','"$1" "0" || return 125'),
                        ('return "$2"','printf extra; return "$2"'),
                        ('_sahara126_pipe X 7 0','_sahara126_pipe X 0 0'),
                        ('_sahara126_pipe Y 0 7','_sahara126_pipe Y 0 0'),
                        ('_sahara126_pipe Y 0 7','_sahara126_pipe Y 7 0'),
                        ('return "$2"','printf noise >&2; return "$2"')]:
            self.assertIn(old,src)
            p=subprocess.run(['bash','--noprofile','--norc','-c',src.replace(old,new,1)+'\n_sahara126_children'],capture_output=True,text=True,timeout=8)
            self.assertEqual(p.returncode,2,(old,new,p.stdout))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_pipeline_wrapper(self):
        import subprocess,pathlib
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src=src.replace('"$PPID"','1').replace('"$$"','2')
        src=src.replace('/SaharaMount24/mount 2>&1','mock_mount 2>&1').replace('exec /s126/launchd-checkpoint','mock_checkpoint')
        self.assertNotIn('exec /s126',src)
        self.assertNotIn('/SaharaMount24/mount',src)
        src+='\nmock_mount(){ echo "root_device on / (hfs, local, read-only, journaled)"; }\nmock_checkpoint(){ echo MOCK-END; exit 0; }\n'
        # Both successful paths run the full child suite, including both rounds of group retries.
        for arg,rc,count in [('check',0,0),('acc',0,1),('wrong',2,0),('check acc',2,0),('acc check',2,0),('',2,0)]:
            for failed in (False,True):
                cmd=src.replace('_sahara126_pipe Y 0 7','_sahara126_pipe Y 0 0') if failed else src
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd+'s126 '+arg],capture_output=True,text=True,timeout=45)
                self.assertEqual(p.returncode,2 if failed else rc,p.stdout)
                self.assertEqual(p.stdout.count('MOCK-END'),0 if failed else count)
                self.assertEqual('S126 PASS' in p.stdout,rc==0 and not failed)
    def test_relay(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            for code in (0,7,3):
                cmd=src+'\n'+flags+'\n_sahara126_three %d'%code
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],text=True,capture_output=True,timeout=8)
                self.assertEqual(p.returncode,0,p.stderr)
                self.assertEqual(p.stdout.splitlines()[-1],'Z/32/0/%d/0'%code)
                self.assertFalse(p.stderr)

    def test_relay_rejections(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('_sahara126_three 7','_sahara126_three 0'),
                        ('_sahara126_three 0','_sahara126_three 7'),
                        ('_sahara126_produce R 0','_sahara126_produce R 7'),
                        ('_sahara126_consume Z 0','_sahara126_consume Z 7'),
                        ('_sahara126_produce R 0','_sahara126_produce W 0'),
                        ('_sahara126_produce R 0','( _sahara126_produce R 0; printf X )'),
                        ('_sahara126_produce R 0','( _sahara126_produce R 0; echo X )'),
                        ("printf 'Z-%s","printf 'Q-%s"),
                        ('return 113','return 113; if [ "$i" = 12 ]; then return 7; fi')]:
            self.assertIn(old,src)
            p=subprocess.run(['bash','--noprofile','--norc','-c',src.replace(old,new,1)+'\n_sahara126_children'],capture_output=True,text=True,timeout=8)
            self.assertEqual(p.returncode,2,(old,new,p.stdout))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_pipefail_results(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            cmd=src+'\n'+flags+'\nbefore=$SHELLOPTS\n_sahara126_results || exit 1\n[ "$before" = "$SHELLOPTS" ] || exit 2\n'
            for mode in ('normal','strict'):
                for a,b in ((3,7),(7,3),(0,0),(7,0),(0,7)):
                    cmd+='answer=$(_sahara126_result %s %s %s) || exit 3\n'%(mode,a,b)
                    cmd+='[ "$answer" = "Z/32/%s/%s/0=%s" ] || exit 4\n'%(a,b,(b or a) if mode=='strict' else 0)
            cmd+='[ "$before" = "$SHELLOPTS" ]'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],text=True,capture_output=True,timeout=10)
            self.assertEqual(p.returncode,0,(flags,p.stdout,p.stderr))
            self.assertFalse(p.stderr)

    def test_pipefail_rejections(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('normal) set +o','normal) set -o'),('strict) set -o','strict) set +o'),
                        ('_sahara126_result strict 3 7','_sahara126_result strict 7 3'),
                        ('_sahara126_result normal 7 3','_sahara126_result normal 3 7'),
                        ('_sahara126_result strict 7 3','_sahara126_result wrong 7 3'),
                        ('codes=("$?"','codes=("0"'),
                        ('_sahara126_produce R "$2"','_sahara126_produce R 0'),
                        ('_sahara126_relay "$3"','_sahara126_relay 0')]:
            self.assertIn(old,src)
            p=subprocess.run(['bash','--noprofile','--norc','-c',src.replace(old,new)+'\n_sahara126_children'],capture_output=True,text=True,timeout=8)
            self.assertEqual(p.returncode,2,(old,p.stdout))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_job_waits(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            cmd=src+'\n'+flags+'\nbefore=$SHELLOPTS\n'
            for order,answer in [('LR','7,3'),('RL','3,7')]:
                cmd+='got=$(_sahara126_jobs %s) || exit 2\n'%order
                cmd+='[ "$got" = "%s=%s" ] || exit 3\n'%(order,answer)
            cmd+='[ "$before" = "$SHELLOPTS" ] || exit 4\n'
            cmd+='if got=$(_sahara126_jobs LL); then exit 5; else [ "$?" = 115 ] && [ -z "$got" ]; fi'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],text=True,capture_output=True,timeout=12)
            self.assertEqual(p.returncode,0,(flags,p.stdout,p.stderr))
            self.assertFalse(p.stderr)

    def test_worker_status(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for a,b,want in [(3,7,7),(7,3,3),(0,0,0),(7,0,7),(0,3,3)]:
            p=subprocess.run(['bash','--noprofile','--norc','-c',src+'\n_sahara126_worker %d %d'%(a,b)],capture_output=True,text=True,timeout=8)
            self.assertEqual(p.returncode,want)
            self.assertEqual(len(p.stdout.splitlines()),1)
            self.assertFalse(p.stderr)

    def test_job_rejections(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('_sahara126_worker 3 7 &','_sahara126_worker 7 3 &'),
                        ('_sahara126_worker 7 3 &','_sahara126_worker 3 7 &'),
                        ('first=$right','first=$left'),
                        ('second=$right','second=$left'),
                        ('set -o pipefail || return 118','set +o pipefail || return 118'),
                        ('_sahara126_produce R "$1"','_sahara126_produce R 0'),
                        ('_sahara126_consume Z 0 >/dev/null','_sahara126_consume Z 7 >/dev/null'),
                        ('_sahara126_consume Z 0 >/dev/null','_sahara126_consume X 0 >/dev/null'),
                        ('left=$!','left=$!; echo extra >&2')]:
            self.assertIn(old,src)
            p=subprocess.run(['bash','--noprofile','--norc','-c',src.replace(old,new)+'\n_sahara126_children'],capture_output=True,text=True,timeout=12)
            self.assertEqual(p.returncode,2,(old,p.stdout))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_replace_jobs(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            cmd=src+'\n'+flags+'\nbefore=$SHELLOPTS\n'
            for slot,answer in [('L','7,0,3'),('R','3,0,7')]:
                cmd+='got=$(_sahara126_replace %s) || exit 2\n'%slot
                cmd+='[ "$got" = "%s=%s" ] || exit 3\n'%(slot,answer)
            cmd+='[ "$before" = "$SHELLOPTS" ] || exit 4\n'
            cmd+='if got=$(_sahara126_replace X); then exit 5; else [ "$?" = 112 ] && [ -z "$got" ]; fi'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
            self.assertEqual(p.returncode,0,(flags,p.stdout,p.stderr))
            self.assertFalse(p.stderr)

    def test_replace_cleanup(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        trace=r'''wait() {
            printf "%s %s %s %s\n" "$1" "$lp" "$rp" "${replacement:-none}" >&3
            builtin wait "$1"
        }'''
        for side in ('L','R'):
            for failure in ('none','first','new','saved'):
                s=src
                if failure=='first':
                    s=s.replace('expected=7','expected=9').replace('expected=3','expected=9')
                if failure=='new':s=s.replace('_sahara126_worker 0 0 &','_sahara126_worker 0 5 &')
                if failure=='saved':
                    old='_sahara126_worker 7 3 &' if side=='L' else '_sahara126_worker 3 7 &'
                    s=s.replace(old,'_sahara126_worker 0 6 &')
                cmd=s+'\nexec 3>&1\n'+trace+'\n_sahara126_replace '+side
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],text=True,capture_output=True,timeout=12)
                self.assertFalse(p.stderr)
                rows=p.stdout.splitlines()[1:]
                first,left,right,marker=rows[0].split()
                retired,pending=(left,right) if side=='L' else (right,left)
                self.assertEqual((first,marker),(retired,'none'))
                self.assertNotEqual(left,right)
                if failure=='first':
                    self.assertEqual(p.returncode,110)
                    self.assertEqual(len(rows),3)
                    self.assertEqual(rows[1].split(),[pending,left,right,'none'])
                    self.assertIn('Unexpected first status',rows[2])
                else:
                    self.assertEqual(p.returncode,0)
                    self.assertEqual(len(rows),4)
                    fresh=rows[1].split()[-1]
                    self.assertTrue(fresh.isdigit() and fresh not in (left,right))
                    self.assertEqual(rows[1].split(),[fresh,left,right,fresh])
                    self.assertEqual(rows[2].split(),[pending,left,right,fresh])
                    a,b=(7,3) if side=='L' else (3,7)
                    self.assertEqual(rows[3],'%s=%d,%d,%d'%(side,a,5 if failure=='new' else 0,6 if failure=='saved' else b))

    def test_replace_rejections(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('expected=7\n','expected=9\n'),('expected=3\n','expected=9\n'),
                        ('_sahara126_worker 0 0 &','_sahara126_worker 0 7 &'),
                        ('_sahara126_replace R 2>&1','_sahara126_replace L 2>&1'),
                        ('pending=$rp','pending=$lp'),('pending=$lp','pending=$rp'),
                        ('if wait "$replacement"','if wait "$pending"'),
                        ('replacement=$!','replacement=$!; echo noise >&2')]:
            self.assertEqual(src.count(old),1)
            p=subprocess.run(['bash','--noprofile','--norc','-c',src.replace(old,new)+'\n_sahara126_children'],capture_output=True,text=True,timeout=12)
            self.assertEqual(p.returncode,2,(old,p.stdout))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_job_limit(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            cmd=src+'\n'+flags+'\nbefore=$SHELLOPTS\n'
            for args,answer in [('0 7','0/skip/3'),('7 0','7/0/3'),('7 7','7/7/3')]:
                cmd+='got=$(_sahara126_limit %s) || exit 2\n'%args
                cmd+='[ "$got" = "%s" ] || exit 3\n'%answer
            cmd+='[ "$before" = "$SHELLOPTS" ] || exit 4\n'
            cmd+='if got=$(_sahara126_limit 3 7); then exit 5; else [ "$?" = 108 ] && [ -z "$got" ]; fi'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
            self.assertEqual(p.returncode,0,(flags,p.stdout,p.stderr))
            self.assertFalse(p.stderr)

    def test_limit_observed_status(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        # Alter the actual first exit independently of the requested exit.
        trace=r'''wait() {
            printf "%s %s %s %s\n" "$1" "$initial" "$retry" "$partner" >&3
            builtin wait "$1"
        }'''
        for args,observed,want in [('7 0',0,'0/skip/3'),('0 7',7,'7/7/3'),
                                   ('7 7',3,'3/skip/3'),('7 0',7,'7/0/3')]:
            script=src.replace('_sahara126_worker 0 "$1" &','_sahara126_worker 0 %d &'%observed)
            cmd=script+'\nexec 3>&1\n'+trace+'\n_sahara126_limit '+args
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],text=True,capture_output=True,timeout=12)
            self.assertEqual(p.returncode,0,p.stdout)
            self.assertFalse(p.stderr)
            rows=p.stdout.splitlines()[1:]
            self.assertEqual(rows[-1],want)
            _,initial,marker,partner=rows[0].split()
            self.assertEqual(marker,'none')
            self.assertNotEqual(initial,partner)
            self.assertEqual(rows[0].split(),[initial,initial,'none',partner])
            if observed==7:
                self.assertEqual(len(rows),4)
                retry=rows[1].split()[0]
                self.assertTrue(retry.isdigit() and retry not in (initial,partner))
                self.assertEqual(rows[1].split(),[retry,initial,retry,partner])
            else:
                self.assertEqual(len(rows),3)
                retry='none'
            self.assertEqual(rows[-2].split(),[partner,initial,retry,partner])

    def test_limit_rejections(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('if [ "$rc" = 7 ]; then','if [ "$rc" = 0 ]; then'),
                        ('_sahara126_worker 0 "$2" &','_sahara126_worker 0 7 &'),
                        ('_sahara126_worker 0 "$1" &','_sahara126_worker 0 3 &'),
                        ('_sahara126_worker 0 3 &','_sahara126_worker 0 0 &'),
                        ('if wait "$retry"','if wait "$partner"'),
                        ('if wait "$partner"','if wait "$initial"'),
                        ('retry=$!','retry=$!; echo noise >&2')]:
            self.assertEqual(src.count(old),1,old)
            p=subprocess.run(['bash','--noprofile','--norc','-c',src.replace(old,new)+'\n_sahara126_children'],capture_output=True,text=True,timeout=12)
            self.assertEqual(p.returncode,2,(old,p.stdout))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_pair_retries(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            cmd=src+'\n'+flags+'\nbefore=$SHELLOPTS\n'
            for args,answer in [('0 0 7 7','0/-+0/-'),('7 0 0 7','7/0+0/-'),('0 7 7 0','0/-+7/0'),
                                ('7 7 0 7','7/0+7/7'),('7 7 7 0','7/7+7/0')]:
                cmd+='got=$(_sahara126_pair %s) || exit 2\n'%args
                cmd+='[ "$got" = "%s" ] || exit 3\n'%answer
            cmd+='[ "$before" = "$SHELLOPTS" ] || exit 4\n'
            cmd+='if got=$(_sahara126_pair 3 7 0 7); then exit 5; else [ "$?" = 104 ] && [ -z "$got" ]; fi'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
            self.assertEqual(p.returncode,0,(flags,p.stdout,p.stderr))
            self.assertFalse(p.stderr)

    def test_pair_observed_status(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for a,b,want in [(0,0,'0/-+0/-'),(0,7,'0/-+7/7'),(7,0,'7/0+0/-'),
                         (3,7,'3/-+7/7'),(7,3,'7/0+3/-'),(7,7,'7/0+7/7')]:
            s=src.replace('_sahara126_worker 0 "$x" &','_sahara126_worker 0 %d &'%a)
            s=s.replace('_sahara126_worker 0 "$y" &','_sahara126_worker 0 %d &'%b)
            p=subprocess.run(['bash','--noprofile','--norc','-c',s+'\n_sahara126_pair 7 7 0 7'],text=True,capture_output=True,timeout=12)
            self.assertEqual(p.returncode,0,p.stdout)
            self.assertEqual(p.stdout.splitlines()[-1],want)
            self.assertFalse(p.stderr)

    def test_pair_rejections(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('if [ "$sl" = 7 ]; then','if [ "$sr" = 7 ]; then'),
                        ('if [ "$sr" = 7 ]; then','if [ "$sl" = 7 ]; then'),
                        ('_sahara126_worker 0 "$3" &','_sahara126_worker 0 "$4" &'),
                        ('_sahara126_worker 0 "$4" &','_sahara126_worker 0 "$3" &'),
                        ('if wait "$nl"','if wait "$pl"'),
                        ('if wait "$nr"','if wait "$pr"'),
                        ('_sahara126_worker 0 "$x" &','_sahara126_worker 0 3 &'),
                        ('nr=$!','nr=$!; echo extra >&2')]:
            self.assertEqual(src.count(old),1,old)
            p=subprocess.run(['bash','--noprofile','--norc','-c',src.replace(old,new)+'\n_sahara126_children'],capture_output=True,text=True,timeout=12)
            self.assertEqual(p.returncode,2,(old,p.stdout))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_follow_table(self):
        import pathlib,subprocess,itertools
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for left,right in itertools.product(('0/-','7/0','7/7','3/-','0/7'),repeat=2):
            valid=left in ('0/-','7/0','7/7') and right in ('0/-','7/0','7/7')
            want=('/skip' if '7/7' in (left,right) else '/run') if valid else ''
            cmd=src+'\n_sahara126_worker() { echo called >&2; return 0; }\n_sahara126_follow '+left+' '+right
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,0 if valid else 99,(left,right,p.stdout))
            self.assertEqual(p.stdout.partition('\n')[2],want)
            self.assertEqual(p.stderr,'called\n' if want=='/run' else '')

    def test_follow_observed(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for l,r,expected in [(0,0,'run'),(7,0,'skip'),(0,7,'skip'),(7,7,'skip'),(3,0,'error'),(0,3,'error')]:
            s=src.replace('_sahara126_worker 0 "$3" &','_sahara126_worker 0 %s &'%l)
            s=s.replace('_sahara126_worker 0 "$4" &','_sahara126_worker 0 %s &'%r)
            cmd=s.replace('( _sahara126_worker 0 0 ) &','( echo started >&2; _sahara126_worker 0 0 ) &')+'\n_sahara126_pair 7 7 0 0 gate'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,99 if expected=='error' else 0)
            self.assertEqual(p.stderr,'started\n' if expected=='run' else '')
            if expected!='error':self.assertEqual(p.stdout.splitlines()[-1],'7/%d+7/%d/%s'%(l,r,expected))

    def test_follow_rejections(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('7/7) held=1','7/7) held=0'),
                        ('0/-|7/0) ;;','0/-|7/0) held=1 ;;'),
                        ('for outcome in "$1" "$2"','for outcome in "$1"'),
                        ('for outcome in "$1" "$2"','for outcome in "$2"'),
                        ('( _sahara126_worker 0 0 ) &','( _sahara126_worker 0 7 ) &'),
                        ('( _sahara126_worker 0 0 ) &','( echo extra >&2; _sahara126_worker 0 0 ) &')]:
            self.assertEqual(src.count(old),1,old)
            p=subprocess.run(['bash','--noprofile','--norc','-c',src.replace(old,new)+'\n_sahara126_children'],capture_output=True,text=True,timeout=14)
            self.assertEqual(p.returncode,2,(old,p.stdout))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_chain_results(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            cmd=src+'\n'+flags+'\nbefore=$SHELLOPTS\n'
            for args,answer in [('0 0 7 7 direct','0/-+0/-/0/-/run'),('7 7 0 0 recover','7/0+7/0/7/0/run'),
                                ('7 7 0 0 exhaust','7/0+7/0/7/7/skip'),('7 7 0 7 direct','7/0+7/7/skip'),
                                ('7 7 7 0 recover','7/7+7/0/skip'),('7 7 7 7 direct','7/7+7/7/skip')]:
                cmd+='got=$(_sahara126_pair %s) || exit 2\n'%args
                cmd+='[ "$got" = "%s" ] || exit 3\n'%answer
            cmd+='[ "$before" = "$SHELLOPTS" ] || exit 4\n'
            cmd+='if got=$(_sahara126_pair 7 7 0 0 bad); then exit 5; else [ "$?" = 104 ] && [ -z "$got" ]; fi'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=15)
            self.assertEqual(p.returncode,0,(flags,p.stdout,p.stderr))
            self.assertFalse(p.stderr)

    def test_chain_observed(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for a,b,rc,expected,starts in [(0,7,0,'/0/-/run','MF'),(7,0,0,'/7/0/run','MRF'),
                                       (7,7,0,'/7/7/skip','MR'),(3,0,93,'','M'),(7,3,94,'','MR')]:
            s=src.replace('_sahara126_worker 0 "$first_code" &','( printf M >&2; _sahara126_worker 0 %d ) &'%a)
            s=s.replace('_sahara126_worker 0 "$retry_code" &','( printf R >&2; _sahara126_worker 0 %d ) &'%b)
            s=s.replace('_sahara126_worker 0 0 >/dev/null &','( printf F >&2; _sahara126_worker 0 0 ) &')
            p=subprocess.run(['bash','--noprofile','--norc','-c',s+'\n_sahara126_chain recover'],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,rc)
            self.assertEqual(p.stderr,starts)
            self.assertEqual(p.stdout.partition('\n')[2],expected)

    def test_chain_rejections(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('_sahara126_worker 0 "$first_code" &','_sahara126_worker 0 3 &'),
                        ('_sahara126_worker 0 "$retry_code" &','_sahara126_worker 0 7 &'),
                        ('_sahara126_worker 0 0 >/dev/null &','_sahara126_worker 0 7 >/dev/null &'),
                        ('if wait "$again"','if wait "$mid"'),
                        ('if wait "$last"','if wait "$again"'),
                        ('mid=$!','mid=$!; echo extra >&2')]:
            self.assertEqual(src.count(old),1,old)
            p=subprocess.run(['bash','--noprofile','--norc','-c',src.replace(old,new)+'\n_sahara126_children'],capture_output=True,text=True,timeout=16)
            self.assertEqual(p.returncode,2,(old,p.stdout))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_end_results(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            cmd=src+'\n'+flags+'\nbefore=$SHELLOPTS\n'
            for args,answer in [('7 7 0 0 endrecover','7/0+7/0/7/0/7/0'),
                                ('0 0 7 7 endlimit','0/-+0/-/0/-/7/7'),
                                ('0 0 7 7 endstop','0/-+0/-/0/-/3/-'),
                                ('7 7 7 0 endrecover','7/7+7/0/skip'),
                                ('7 7 0 7 endlimit','7/0+7/7/skip'),
                                ('7 7 7 7 endstop','7/7+7/7/skip')]:
                cmd+='got=$(_sahara126_pair %s) || exit 2\n'%args
                cmd+='[ "$got" = "%s" ] || exit 3\n'%answer
            cmd+='[ "$before" = "$SHELLOPTS" ] || exit 4\n'
            cmd+='if got=$(_sahara126_end unknown); then exit 5; else [ "$?" = 91 ] && [ -z "$got" ]; fi'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=15)
            self.assertEqual(p.returncode,0,(flags,p.stdout,p.stderr))
            self.assertFalse(p.stderr)

    def test_end_observed(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for a,b,rc,expected,starts in [(0,7,0,'/0/-','F'),(3,0,0,'/3/-','F'),(7,0,0,'/7/0','FR'),
                                       (7,7,0,'/7/7','FR'),(7,3,0,'/7/3','FR'),(4,0,88,'','F'),(7,4,89,'','FR')]:
            s=src.replace('_sahara126_worker 0 "$code" &','( printf F >&2; _sahara126_worker 0 %d ) &'%a)
            s=s.replace('_sahara126_worker 0 "$repeat" &','( printf R >&2; _sahara126_worker 0 %d ) &'%b)
            p=subprocess.run(['bash','--noprofile','--norc','-c',s+'\n_sahara126_end endrecover'],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,rc)
            self.assertEqual(p.stderr,starts)
            self.assertEqual(p.stdout.partition('\n')[2],expected)

    def test_end_rejections(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('_sahara126_worker 0 "$code" &','_sahara126_worker 0 3 &'),
                        ('_sahara126_worker 0 "$repeat" &','_sahara126_worker 0 7 &'),
                        ('0|3) ;;','0) ;;'),
                        ('if wait "$newpid"','if wait "$endpid"'),
                        ('endpid=$!','endpid=$!; echo extra >&2')]:
            self.assertEqual(src.count(old),1,old)
            p=subprocess.run(['bash','--noprofile','--norc','-c',src.replace(old,new)+'\n_sahara126_children'],capture_output=True,text=True,timeout=20)
            self.assertEqual(p.returncode,2,(old,p.stdout))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_join_results(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            cmd=src+'\n'+flags+'\nbefore=$SHELLOPTS\n'
            for args,expected in [('endrecover endrecover','0/0/run'),('endlimit endrecover','7/0/skip'),
                                  ('endrecover endstop','0/3/skip'),('endrecover endrecover','0/0/run')]:
                cmd+='ans=$(_sahara126_join %s) || exit 8\n'%args
                cmd+='[ "$ans" = "%s" ] || exit 9\n'%expected
            cmd+='[ "$before" = "$SHELLOPTS" ] || exit 10\n'
            cmd+='if ans=$(_sahara126_join unknown endlimit); then exit 11; else [ "$?" = 84 ] && [ -z "$ans" ]; fi'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=15)
            self.assertEqual(p.returncode,0,(flags,p.stdout,p.stderr))
            self.assertFalse(p.stderr)

    def test_join_observed(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for left,right,child,rc,answer in [(0,0,0,0,'0/0/run'),(7,0,0,0,'7/0/skip'),
                                           (0,3,0,0,'0/3/skip'),(7,3,0,0,'7/3/skip'),(3,7,0,0,'3/7/skip'),(3,3,0,0,'3/3/skip'),(7,7,0,0,'7/7/skip'),(86,0,0,80,''),
                                           (0,85,0,80,''),(0,0,7,81,'')]:
            cmd=src+'\n_sahara126_branch(){ if [ "$1" = L ]; then return %d; else return %d; fi; }\n'%(left,right)
            cmd+='_sahara126_worker(){ echo started >&2; return %d; }\n'%child
            cmd+='_sahara126_join endrecover endrecover'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,rc)
            self.assertEqual(p.stderr,'started\n' if left==right==0 else '')
            self.assertEqual(p.stdout.partition('\n')[2],answer)

    def test_join_rejections(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('endstop:/3/-) return 3','endstop:/3/-) return 0'),
                        ('endlimit:/7/7) return 7','endlimit:/7/7) return 0'),
                        ('_sahara126_worker 0 0 </dev/null &','_sahara126_worker 0 7 </dev/null &'),
                        ('if wait "$jp"','if wait "$jl"'),('jt=$?','jt=0'),
                        ('jl=$!','jl=$!; echo noise >&2')]:
            self.assertEqual(src.count(old),1,old)
            # Duplicate waits may yield cached success, so also check the PID via a trace.
            test=src.replace(old,new)+'\n'
            if old=='if wait "$jp"':
                test+='wait(){ if [ "\044{FUNCNAME[1]}" = _sahara126_join ] && [ "$jp" != none ] && [ "$1" != "$jp" ]; then builtin wait "$jp" || :; return 92; fi; builtin wait "$1"; }\n'
            p=subprocess.run(['bash','--noprofile','--norc','-c',test+'_sahara126_children'],capture_output=True,text=True,timeout=20)
            self.assertEqual(p.returncode,2,(old,p.stdout))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_matrix_complete(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        jobs=[('endlimit',7),('endstop',3),('endrecover',0)]
        for flags in ('','set -eu -o pipefail'):
            cmd=src+'\n'+flags+'\noriginal=$SHELLOPTS\n'
            for a,x in jobs:
                for b,y in jobs:
                    want='%d/%d/%s'%(x,y,'run' if x==y==0 else 'skip')
                    cmd+='got=$(_sahara126_join %s %s) || exit 2\n'%(a,b)
                    cmd+='[ "$got" = "%s" ] || exit 3\n'%want
            for args in ('','endstop','endrecover bad','bad endstop','endlimit endstop extra'):
                cmd+='if got=$(_sahara126_join %s); then exit 4; else [ "$?" = 84 ] && [ -z "$got" ] || exit 5; fi\n'%args
            cmd+='[ "$original" = "$SHELLOPTS" ]'
            r=subprocess.run(['bash','--noprofile','--norc','-c',cmd],text=True,capture_output=True,timeout=25)
            self.assertEqual(r.returncode,0,(r.stdout,r.stderr))
            self.assertFalse(r.stderr)

    def test_matrix_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('3/7|7/3|7/7) printf','3/7|7/3) printf'),
                        ("printf '%s/%s/skip' \"$js\" \"$jt\"","printf '%s/%s/skip' \"$jt\" \"$js\""),
                        ('_sahara126_join endstop endlimit 2>&1','_sahara126_join endlimit endstop 2>&1')]:
            self.assertEqual(src.count(old),1)
            cmd=src.replace(old,new)+'\n_sahara126_children'
            r=subprocess.run(['bash','--noprofile','--norc','-c',cmd],text=True,capture_output=True,timeout=25)
            self.assertEqual(r.returncode,2)
            self.assertNotIn('S126 PASS',r.stdout)
            self.assertNotIn('S126 MATRIX',r.stdout)

    def test_drain_streams(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            for stream,code in [('short',121),('extra',123),('invalid',79)]:
                cmd=src+'\n'+flags+'\n_sahara126_badstream '+stream
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
                self.assertEqual(p.returncode,code,(flags,p.stderr))
                self.assertFalse(p.stdout.partition('\n')[2] or p.stderr)
            cmd=src+'\n'+flags+'\nprior=$SHELLOPTS\n'+'''
for n in 1 2; do
    data=$(_sahara126_drain) || exit 11
    [ "$data" = '121/0/reject 0/123/reject 123/121/reject 0/0/run' ] || exit 12
done
[ "$prior" = "$SHELLOPTS" ]
'''
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
            self.assertEqual(p.returncode,0,(flags,p.stderr))
            self.assertFalse(p.stderr)

    def test_drain_follow(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        cmd=src.replace('_sahara126_worker 0 0 </dev/null &','echo follow >&2; _sahara126_worker 0 0 </dev/null &')
        for args,code,out in [('short endrecover',80,'121/0/reject '),('endrecover extra',80,'0/123/reject '),
                             ('extra short',80,'123/121/reject '),('endrecover endrecover',0,'0/0/run'),
                             ('short endstop',80,''),('extra extra',80,'')]:
            r=subprocess.run(['bash','--noprofile','--norc','-c',cmd+'\n_sahara126_join '+args],capture_output=True,text=True,timeout=15)
            self.assertEqual(r.returncode,code)
            self.assertEqual(r.stderr,'follow\n' if code==0 else '')
            self.assertEqual(r.stdout.partition('\n')[2],out)

    def test_drain_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('total=31','total=32'),('total=33','total=31'),('expected=123','expected=121'),
                        ("printf 'D-%s","printf 'Q-%s"),('return 80 ;;\n        *) return 80','return 0 ;;\n        *) return 80'),
                        ('_sahara126_join extra short;','_sahara126_join short extra;')]:
            self.assertEqual(src.count(old),1,old)
            cmd=src.replace(old,new)+'\n_sahara126_children'
            r=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=28)
            self.assertEqual(r.returncode,2,(old,r.stdout,r.stderr))
            self.assertNotIn('S126 PASS',r.stdout)

    def test_sender_receipts(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            for args,code in [('L late',5),('R late',5),('L clean',0),('R clean',0),
                              ('R unknown',73),('X late',73)]:
                cmd=src+'\n'+flags+'\n_sahara126_sender '+args
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
                self.assertEqual(p.returncode,code,(flags,p.stderr))
                self.assertFalse(p.stdout.partition('\n')[2] or p.stderr)
            for proof,code in [('R/32/5/0',71),('L/31/5/0',71),('L/32/0/0',71),('L/32/5/7',71),
                               ('L/32/5/0extra',71),('L/32/5/0',5),('L/32/5/0',72)]:
                cmd=src+'\n'+flags+'\n_sahara126_pipe(){ printf "%s"; return %d; }\n_sahara126_sender L late'%(proof,1 if code==72 else 0)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
                self.assertEqual(p.returncode,code,(proof,flags,p.stderr))
                self.assertFalse(p.stdout.partition('\n')[2] or p.stderr)

    def test_sender_decisions(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        cmd=src.replace('_sahara126_worker 0 0 </dev/null &','echo follow >&2; _sahara126_worker 0 0 </dev/null &')
        for args,code,out in [('late clean',80,'5/0/reject '),('clean late',80,'0/5/reject '),
                              ('late late',80,'5/5/reject '),('clean clean',0,'0/0/run')]:
            r=subprocess.run(['bash','--noprofile','--norc','-c',cmd+'\n_sahara126_join '+args],capture_output=True,text=True,timeout=15)
            self.assertEqual(r.returncode,code)
            self.assertEqual(r.stderr,'follow\n' if code==0 else '')
            self.assertEqual(r.stdout.partition('\n')[2],out)
        cmd+='''
set -eu -o pipefail
before=$SHELLOPTS
for round in 1 2; do
    result=$(_sahara126_delivery) || exit 7
    [ "$result" = '5/0/reject 0/5/reject 5/5/reject 0/0/run' ] || exit 8
done
[ "$before" = "$SHELLOPTS" ]
'''
        r=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=18)
        self.assertEqual(r.returncode,0)
        self.assertEqual(r.stderr,'follow\nfollow\n')

    def test_sender_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('late) requested=5','late) requested=0'),('clean) requested=0','clean) requested=5'),
                        ('_sahara126_pipe "$1" "$requested" 0','_sahara126_pipe "$1" "$requested" 3'),
                        ('_sahara126_pipe "$1" "$requested" 0','_sahara126_pipe "$1" 0 0'),
                        ('_sahara126_join late clean;','_sahara126_join clean late;')]:
            self.assertEqual(src.count(old),1,old)
            cmd=src.replace(old,new)+'\n_sahara126_children'
            r=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=35)
            self.assertEqual(r.returncode,2,(old,r.stdout,r.stderr))
            self.assertNotIn('S126 PASS',r.stdout)

    def test_receiver_receipts(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            for args,code in [('L recv',6),('R recv',6),('L both',56),('R both',56),
                              ('R unknown',67),('X both',67)]:
                cmd=src+'\n'+flags+'\n_sahara126_receiver '+args
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
                self.assertEqual(p.returncode,code,(flags,p.stderr))
                self.assertFalse(p.stdout.partition('\n')[2] or p.stderr)
            for proof,code in [('R/32/5/6',65),('L/31/5/6',65),('L/32/0/6',65),('L/32/5/0',65),
                               ('L/32/6/5',65),('L/32/5/6extra',65),('L/32/5/6',56),('L/32/5/6',66)]:
                cmd=src+'\n'+flags+'\n_sahara126_pipe(){ printf "%s"; return %d; }\n_sahara126_receiver L both'%(proof,1 if code==66 else 0)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
                self.assertEqual(p.returncode,code,(proof,flags,p.stderr))
                self.assertFalse(p.stdout.partition('\n')[2] or p.stderr)

    def test_receiver_decisions(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        cmd=src.replace('_sahara126_worker 0 0 </dev/null &','echo follow >&2; _sahara126_worker 0 0 </dev/null &')
        for args,expected in [('recv clean','6/0'),('clean recv','0/6'),('late recv','5/6'),('recv late','6/5'),
                              ('both clean','56/0'),('clean both','0/56'),('both both','56/56'),('clean clean','0/0')]:
            run=expected=='0/0'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd+'\n_sahara126_join '+args],capture_output=True,text=True,timeout=15)
            self.assertEqual(p.returncode,0 if run else 80)
            self.assertEqual(p.stderr,'follow\n' if run else '')
            self.assertEqual(p.stdout.partition('\n')[2],expected+('/run' if run else '/reject '))
        cmd+='''
set -eu -o pipefail
before=$SHELLOPTS
for round in 1 2; do
    result=$(_sahara126_endpoints) || exit 7
    [ "$result" = '6/0/reject 0/6/reject 5/6/reject 6/5/reject 56/0/reject 0/56/reject 56/56/reject 0/0/run' ] || exit 8
done
[ "$before" = "$SHELLOPTS" ]
'''
        p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
        self.assertEqual(p.returncode,0)
        self.assertEqual(p.stderr,'follow\nfollow\n')

    def test_receiver_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('recv) send=0','recv) send=5'),('both) send=5','both) send=0'),
                        ('_sahara126_pipe "$1" "$send" 6','_sahara126_pipe "$1" "$send" 0'),
                        ('"both:$1/32/5/6") return 56','"both:$1/32/5/6") return 6'),
                        ('_sahara126_join recv late;','_sahara126_join late recv;')]:
            self.assertEqual(src.count(old),1,old)
            cmd=src.replace(old,new)+'\n_sahara126_children'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=35)
            self.assertEqual(p.returncode,2,(old,p.stdout,p.stderr))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_grid_decisions(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src=src.replace('_sahara126_worker 0 0 </dev/null &','echo follow >&3; _sahara126_worker 0 0 </dev/null &')
        src=src.replace('    case "$js/$jt" in','    echo "$1 $2 $3 $js $jt" >&3\n    case "$js/$jt" in')
        cases=[('late',5),('recv',6),('both',56),('clean',0)]
        for flags in ('','set -eu -o pipefail'):
            for order in ('LR','RL'):
                cmd=src+'\n'+flags+'\nexec 3>&2\nbefore=$SHELLOPTS\n'
                cmd+='out=$(_sahara126_grid %s) || exit 2\n'%order
                cmd+='[ "$out" = "%s=15/1" ] && [ "$before" = "$SHELLOPTS" ]'%order
                r=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=30)
                self.assertEqual(r.returncode,0,(r.stderr,flags))
                expected=['%s %s %s %d %d'%(x,y,order,a,b) for x,a in cases for y,b in cases]
                self.assertEqual(r.stderr.splitlines(),expected+['follow'])

    def test_grid_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('56/5|56/6|5/56','56/5|5/56'),
                        ('"$left_job" "$right_job" "$order"','"$right_job" "$left_job" "$order"'),
                        ('[ "$rc" = 80 ] &&','[ "$rc" = 81 ] &&'),
                        ('3/LR) first_side','3/LL) first_side')]:
            self.assertEqual(src.count(old),1,old)
            cmd=src.replace(old,new)+'\n_sahara126_grid LR'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=30)
            self.assertEqual(p.returncode,61,(old,p.stdout,p.stderr))
            self.assertNotIn('LR=15/1',p.stdout)

    def test_grid_errors(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        cmd=src+'\nset -eu\n_sahara126_branch(){ echo unexpected >&2; return 7; }\n'
        for args in ('','L','RR','LR RL'):
            cmd+='if out=$(_sahara126_grid %s); then exit 2; else [ "$?" = 63 ] && [ -z "$out" ] || exit 3; fi\n'%args
        for args in ('clean late LL','late clean LR R','clean both ""','bad bad LR'):
            cmd+='if out=$(_sahara126_join %s); then exit 4; else [ "$?" = 84 ] && [ -z "$out" ] || exit 5; fi\n'%args
        r=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=10)
        self.assertEqual(r.returncode,0)
        self.assertFalse(r.stderr)

    def test_isolate_status(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            cmd=src+'\n'+flags+'\nbefore=$SHELLOPTS\n'
            for order,answer in [('LR','5/6/reject 0/0/run independent=9'),
                                 ('RL','6/5/reject 0/0/run independent=11')]:
                cmd+='got=$(_sahara126_isolate %s) || exit 2\n'%order
                cmd+='[ "$got" = "%s" ] || exit 3\n'%answer
            for args in ('','LL','LR RL'):
                cmd+='if got=$(_sahara126_isolate %s); then exit 4; else [ "$?" = 60 ] && [ -z "$got" ] || exit 5; fi\n'%args
            cmd+='[ "$before" = "$SHELLOPTS" ]'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
            self.assertEqual(p.returncode,0,(flags,p.stdout,p.stderr))
            self.assertFalse(p.stderr)

    def test_isolate_cleanup(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        harness=r'''
wait() {
    [ "$#" = 1 ] && [ "$1" = "$other_pid" ] || exit 93
    printf 'collect\n' >&2
    builtin wait "$1"
}
_sahara126_join() {
    printf '%s\n' "$3" >&2
    if [ "$1" = clean ]; then return "$second_rc"; fi
    return "$first_rc"
}
'''
        for order,other in [('LR','RL'),('RL','LR')]:
            for first,second,rc in [(80,0,0),(80,81,58),(82,0,58),(0,0,58)]:
                cmd=src+harness+'\nset -eu\nfirst_rc=%d\nsecond_rc=%d\n_sahara126_isolate %s'%(first,second,order)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
                self.assertEqual(p.returncode,rc,(p.stdout,p.stderr))
                self.assertEqual(p.stderr.splitlines(),[order]+([other] if first==80 else [])+['collect'])

    def test_isolate_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for old,new in [('_sahara126_worker 0 "$other_code" &','_sahara126_worker 0 0 &'),
                        ('other_code=11','other_code=9'),('other_code=9','other_code=11'),
                        ('if wait "$other_pid"','if wait "$!"'),
                        ('other_pid=$!','other_pid=$!; echo noise >&2')]:
            self.assertEqual(src.count(old),1,old)
            cmd=src.replace(old,new)+'\n_sahara126_children'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=45)
            self.assertEqual(p.returncode,2,(old,p.stdout,p.stderr))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_group_results(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src=src.replace('_sahara126_worker 0 0 </dev/null &','echo "$group_id" >&3; _sahara126_worker 0 0 </dev/null &')
        for flags in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            cmd=src+'\n'+flags+'\nexec 3>&2\nbefore=$SHELLOPTS\n'
            for fail,answer in [('A','80/0/skip'),('B','0/80/skip')]:
                for order in ('AB','BA'):
                    cmd+='got=$(_sahara126_groups %s %s) || exit 2\n'%(fail,order)
                    cmd+='[ "$got" = "%s=%s" ] || exit 3\n'%(order,answer)
            for args in ('','A','C AB','B BB','A AB BA'):
                cmd+='if got=$(_sahara126_groups %s); then exit 4; else [ "$?" = 53 ] && [ -z "$got" ] || exit 5; fi\n'%args
            cmd+='[ "$before" = "$SHELLOPTS" ]'
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
            self.assertEqual(p.returncode,0,(flags,p.stdout,p.stderr))
            self.assertEqual(p.stderr.splitlines(),['B','B','A','A'])

    def test_group_cleanup(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        harness=r'''
wait() {
    [ "$#" = 1 ] || exit 94
    if [ "$1" = "$ga" ]; then echo A >&2
    elif [ "$1" = "$gb" ]; then echo B >&2
    else exit 95; fi
    builtin wait "$1"
}
_sahara126_group() {
    if [ "$1" = A ]; then return "$ar"; else return "$br"; fi
}
'''
        for order in ('AB','BA'):
            for ar,br in [(54,0),(80,54),(54,54),(0,80),(0,0),(80,80)]:
                cmd=src+harness+'\nset -eu\nar=%d\nbr=%d\n_sahara126_groups A %s'%(ar,br,order)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
                self.assertEqual(p.returncode,50,(p.stdout,p.stderr))
                self.assertEqual(p.stderr.splitlines(),list(order))
                self.assertFalse(p.stdout.partition('\n')[2])

    def test_group_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for role,data,code in [('blocked','5/6/reject ',0),('blocked','6/5/reject ',80),
                               ('blocked','',80),('blocked','5/6/reject noise',80),
                               ('ready','0/0/run',80),('ready','0/0/run extra',0)]:
            cmd=src+'\n_sahara126_join(){ printf "%s"; return %d; }\n_sahara126_group A %s'%(data,code,role)
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,54,(role,data,code,p.stdout,p.stderr))
        for old,new in [('mode_a=blocked','mode_a=ready'),('mode_b=blocked','mode_b=ready'),
                        ('if wait "$gb"','if wait "$ga"'),('ga=$!','ga=$!; echo extra >&2')]:
            self.assertEqual(src.count(old),1,old)
            p=subprocess.run(['bash','--noprofile','--norc','-c',src.replace(old,new)+'\n_sahara126_children'],capture_output=True,text=True,timeout=45)
            self.assertEqual(p.returncode,2,(old,p.stdout,p.stderr))
            self.assertNotIn('S126 PASS',p.stdout)

    def test_barrier_decisions(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src=src.replace('_sahara126_worker 0 0 < /dev/null &',
            'echo final >&3; _sahara126_worker 0 0 < /dev/null &')
        for opts in ('','set -eu','set -o pipefail','set -eu -o pipefail'):
            cmd=src+'\n'+opts+'\nexec 3>&2\n'
            for role,expected in [('none','0/0/run'),('A','80/0/skip'),('B','0/80/skip'),('both','80/80/skip')]:
                for order in ('AB','BA'):
                    cmd+='echo %s-%s >&3\n'%(role,order)
                    cmd+='ans=$(_sahara126_groups %s %s) || exit 1\n'%(role,order)
                    cmd+='[ "$ans" = "%s=%s" ] || exit 2\n'%(order,expected)
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=40)
            self.assertEqual(p.returncode,0,(opts,p.stdout,p.stderr))
            self.assertEqual(p.stderr.splitlines(),['none-AB','final','none-BA','final',
                'A-AB','A-BA','B-AB','B-BA','both-AB','both-BA'])

    def test_barrier_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for order in ('AB','BA'):
            for status in (1,7,80,127):
                cmd=src.replace('_sahara126_worker 0 0 < /dev/null &','(exit %d) &'%status)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd+'\nset -eu\n_sahara126_groups none '+order],
                    capture_output=True,text=True,timeout=15)
                self.assertEqual(p.returncode,48,(status,p.stdout,p.stderr))
                self.assertEqual(p.stdout.splitlines()[1:],[])
                self.assertFalse(p.stderr)

    def test_barrier_cleanup(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        harness=r'''
_sahara126_group() {
    if [ "$1" = A ]; then return "$ar"; else return "$br"; fi
}
_sahara126_worker() { echo early >&2; return 0; }
wait() {
    if [ "$1" = "$ga" ]; then echo A >&2
    elif [ "$1" = "$gb" ]; then echo B >&2
    else echo final >&2; fi
    builtin wait "$1"
}
'''
        for order in ('AB','BA'):
            for role,ar,br in [('both',0,0),('none',80,0),('none',0,80),('none',54,0),('none',0,54),('both',80,54)]:
                cmd=src+harness+'\nset -eu\nar=%d\nbr=%d\n_sahara126_groups %s %s'%(ar,br,role,order)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
                self.assertEqual(p.returncode,50,(p.stdout,p.stderr))
                self.assertEqual(p.stderr.splitlines(),list(order))
                self.assertFalse(p.stdout.partition('\n')[2])

    def test_retry_group_runs(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src=src.replace('_sahara126_group() {','_sahara126_group() {\n    echo "$1-$2" >&3')
        src=src.replace('_sahara126_worker 0 0 < /dev/null &','echo final >&3; _sahara126_worker 0 0 < /dev/null &')
        for side,peer in [('A','B'),('B','A')]:
            for order in ('AB','BA'):
                for mode in ('recover','limit'):
                    cmd=src+'\nexec 3>&2\nset -eu -o pipefail\n_sahara126_groups %s %s %s'%(side,order,mode)
                    p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
                    self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
                    rows=p.stderr.splitlines()
                    self.assertCountEqual(rows[:2],[side+'-blocked',peer+'-ready'])
                    self.assertEqual(rows[2:],[side+'-ready','final'] if mode=='recover' else [side+'-blocked'])
                    result='0/0/run' if mode=='recover' else ('80/0/skip' if side=='A' else '0/80/skip')
                    self.assertEqual(p.stdout.splitlines()[1:],[order+'='+result+'/'+side+('-0' if mode=='recover' else '-80')])

    def test_retry_group_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for mode,bad in [('recover',(7,54,80,127)),('limit',(0,7,54,127))]:
            for rc in bad:
                for side,order in [('A','BA'),('B','AB')]:
                    cmd=src.replace('_sahara126_group "$retry_id" "$retry_mode" &','( exit %d ) &'%rc)
                    cmd=cmd.replace('_sahara126_worker 0 0 < /dev/null &','echo early >&2; ( exit 0 ) &')
                    cmd+='\nset -eu\n_sahara126_groups %s %s %s'%(side,order,mode)
                    p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
                    self.assertEqual(p.returncode,45,(p.stdout,p.stderr))
                    self.assertEqual(p.stdout.splitlines()[1:],[])
                    self.assertFalse(p.stderr)

    def test_retry_group_inputs(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        cmd=src+'\nset -eu\n_sahara126_group(){ echo unexpected >&2; return 54; }\n'
        for args in ('A AB bad','B BA ""','none AB recover','both BA limit','A ZZ limit','A AB recover limit'):
            cmd+='if _sahara126_groups %s; then exit 1; else [ "$?" = 53 ] || exit 2; fi\n'%args
        p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=12)
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        self.assertEqual(p.stdout.splitlines()[1:],[])
        self.assertFalse(p.stderr)

    def test_dual_runs(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src=src.replace('_sahara126_group() {','_sahara126_group() {\n    echo "$1-$2" >&3')
        src=src.replace('_sahara126_worker 0 0 < /dev/null &','echo shared >&3; _sahara126_worker 0 0 < /dev/null &')
        for order in ('AB','BA'):
            for blocked,expected in [('none','0/0/run'),('A','80/0/skip'),('B','0/80/skip'),('both','80/80/skip')]:
                cmd=src+'\nexec 3>&2\nset -eu -o pipefail\n_sahara126_dual %s %s'%(order,blocked)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=30)
                self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
                self.assertEqual(p.stdout.splitlines()[1:],[order+'=80/80/skip -> '+order[::-1]+'='+expected])
                rows=p.stderr.splitlines()
                self.assertCountEqual(rows[:2],['A-blocked','B-blocked'])
                self.assertCountEqual(rows[2:4],[g+('-blocked' if blocked in (g,'both') else '-ready') for g in 'AB'])
                self.assertEqual(rows[4:],['shared'] if blocked=='none' else [])

    def test_dual_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        stub=r'''
_sahara126_groups() {
    echo "$1-$2" >&3
    if [ "$1" = both ]; then printf '%s' "$first"; return "$frc"; fi
    printf '%s' "$second"; return "$src2"
}
'''
        good1='AB=80/80/skip'
        good2='BA=0/0/run'
        for first,frc,second,src2,rc in [
            (good1,1,good2,0,43),('AB=0/80/skip',0,good2,0,43),
            (good1+' extra',0,good2,0,43),('',0,good2,0,43),
            (good1,0,good2,7,42),(good1,0,'AB=0/0/run',0,42),
            (good1,0,'BA=0/0/skip',0,42),(good1,0,good2+' extra',0,42)]:
            cmd=src+stub+'\nexec 3>&2\nset -eu\nfirst="%s"; frc=%d; second="%s"; src2=%d\n_sahara126_dual AB none'%(first,frc,second,src2)
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=15)
            self.assertEqual(p.returncode,rc,(p.stdout,p.stderr))
            self.assertEqual(p.stderr.splitlines(),['both-AB'] if rc==43 else ['both-AB','none-BA'])
            self.assertEqual(p.stdout.splitlines()[1:],[])

    def test_dual_inputs(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        cmd=src+'\nexec 3>&2\nset -eu\n_sahara126_groups(){ echo unexpected >&3; return 1; }\n'
        for args in ('','BA','AA both','AB other','AB none extra','BA ""'):
            cmd+='if _sahara126_dual %s; then exit 1; else [ "$?" = 44 ] || exit 2; fi\n'%args
        p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=15)
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        self.assertEqual(p.stdout.splitlines()[1:],[])
        self.assertFalse(p.stderr)

    def test_shared_status(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src=src.replace('_sahara126_group() {','_sahara126_group() {\n    echo "$1-$2" >&3')
        src=src.replace('_sahara126_worker "$producer_rc" "$relay_rc" < /dev/null &','echo shared-$producer_rc-$relay_rc >&3; _sahara126_worker "$producer_rc" "$relay_rc" < /dev/null &')
        for order in ('AB','BA'):
            for mode,x,y,expected in [('clean',0,0,0),('producer',7,0,7),('relay',0,3,3),('both',7,3,3)]:
                cmd=src+'\nexec 3>&2\nset -eu -o pipefail\n_sahara126_groups none %s shared-%s'%(order,mode)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=25)
                self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
                self.assertEqual(p.stdout.splitlines()[1:],[order+'=0/0/exit-'+str(expected)])
                events=p.stderr.splitlines()
                self.assertCountEqual(events[:2],['A-ready','B-ready'])
                self.assertEqual(events[2:],['shared-%d-%d'%(x,y)])

    def test_shared_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for order in ('AB','BA'):
            for mode,bad in [('clean',7),('producer',0),('producer',3),('relay',7),('both',7),('both',127)]:
                cmd=src.replace('_sahara126_worker "$producer_rc" "$relay_rc" < /dev/null &','( exit %d ) &'%bad)
                cmd+='\nset -eu\n_sahara126_groups none %s shared-%s'%(order,mode)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
                self.assertEqual(p.returncode,48,(mode,bad,p.stdout,p.stderr))
                self.assertEqual(p.stdout.splitlines()[1:],[])
                self.assertFalse(p.stderr)

    def test_shared_inputs(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        cmd=src+'\nexec 3>&2\nset -eu\n_sahara126_group(){ echo unexpected >&3; return 54; }\n'
        for args in ('none AB shared','none BA shared-other','both AB shared-clean','A AB shared-relay','B BA shared-producer','none AA shared-both','none AB shared-clean extra'):
            cmd+='if _sahara126_groups %s; then exit 1; else [ "$?" = 53 ] || exit 2; fi\n'%args
        p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=15)
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        self.assertEqual(p.stdout.splitlines()[1:],[])
        self.assertFalse(p.stderr)

    def test_shared_retry_runs(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src=src.replace('_sahara126_group() {','_sahara126_group() {\n    echo "$1-$2" >&3')
        src=src.replace('_sahara126_worker "$producer_rc" "$relay_rc" < /dev/null &','echo shared-$producer_rc-$relay_rc >&3; _sahara126_worker "$producer_rc" "$relay_rc" < /dev/null &')
        src=src.replace('_sahara126_worker "$repeat_code" 0 < /dev/null &','echo retry-$repeat_code >&3; _sahara126_worker "$repeat_code" 0 < /dev/null &')
        for order in ('AB','BA'):
            for mode,x,y,policy,answer in [('clean',0,0,'stop','0/skip'),('producer',7,0,'recover','7/0'),('producer',7,0,'limit','7/7'),('relay',0,3,'stop','3/skip'),('both',7,3,'stop','3/skip')]:
                cmd=src+'\nexec 3>&2\nset -eu -o pipefail\n_sahara126_groups none %s shared-%s %s'%(order,mode,policy)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=25)
                self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
                self.assertEqual(p.stdout.splitlines()[1:],[order+'=0/0/exit-'+answer])
                events=p.stderr.splitlines()
                self.assertCountEqual(events[:2],['A-ready','B-ready'])
                self.assertEqual(events[2:],['shared-%d-%d'%(x,y)]+([] if policy=='stop' else ['retry-'+answer[-1]]))

    def test_shared_retry_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for order in ('AB','BA'):
            for policy,bad in [('recover',7),('recover',3),('recover',127),('limit',0),('limit',3),('limit',127)]:
                cmd=src.replace('_sahara126_worker "$repeat_code" 0 < /dev/null &','(exit %d) &'%bad)
                cmd+='\nset -eu\n_sahara126_groups none %s shared-producer %s'%(order,policy)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
                self.assertEqual(p.returncode,39,(policy,bad,p.stdout,p.stderr))
                self.assertEqual(p.stdout.splitlines()[1:],[])
                self.assertFalse(p.stderr)
            for bad in (0,3,127):
                cmd=src.replace('_sahara126_worker "$producer_rc" "$relay_rc" < /dev/null &','(exit %d) &'%bad)
                cmd=cmd.replace('_sahara126_worker "$repeat_code" 0 < /dev/null &','echo early >&2; (exit 0) &')
                cmd+='\nset -eu\n_sahara126_groups none %s shared-producer recover'%order
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
                self.assertEqual(p.returncode,48,(bad,p.stdout,p.stderr))
                self.assertFalse(p.stderr)

    def test_shared_retry_inputs(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        cmd=src+'\nexec 3>&2\nset -eu\n_sahara126_group(){ echo unexpected >&3; return 54; }\n'
        for args in ('none AB shared-clean recover','none BA shared-producer stop','both AB shared-producer limit','A AB recover stop','B BA limit limit','none AB shared-relay limit','none BA shared-both recover','none AB shared-producer recover extra'):
            cmd+='if _sahara126_groups %s; then exit 1; else [ "$?" = 53 ] || exit 2; fi\n'%args
        p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=15)
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        self.assertEqual(p.stdout.splitlines()[1:],[])
        self.assertFalse(p.stderr)

    def test_after_runs(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src=src.replace('_sahara126_group() {','_sahara126_group() {\n    echo "$1-$2" >&3')
        src=src.replace('_sahara126_worker 0 0 </dev/null >/dev/null &','echo follow >&3; _sahara126_worker 0 0 </dev/null >/dev/null &')
        for order in ('AB','BA'):
            for mode,policy,expected in [('clean','stop','0/skip/run'),('producer','recover','7/0/run'),('producer','limit','7/7/skip'),('relay','stop','3/skip/skip'),('both','stop','3/skip/skip')]:
                cmd=src+'\nexec 3>&2\nset -eu -o pipefail\n_sahara126_after %s shared-%s %s'%(order,mode,policy)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=25)
                self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
                suffix={'0/skip/run':'/0/7','7/0/run':'/0/3'}.get(expected,'')
                self.assertEqual(p.stdout.splitlines()[1:],[order+'=0/0/exit-'+expected+suffix])
                events=p.stderr.splitlines()
                self.assertCountEqual(events[:2],['A-ready','B-ready'])
                self.assertEqual(events[2:],['follow'] if expected.endswith('/run') else [])

    def test_after_rejections(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src+='\nexec 3>&2\nset -eu\n_sahara126_worker(){ echo early >&3; return 0; }\n'
        src+='_sahara126_groups(){ printf "%s" "$data"; return "$rc"; }\n'
        good='AB=0/0/exit-7/0'
        for data,rc in [(good,1),(good+' noise',0),('',0),('AB=0/0/exit-0/skip',0),('BA=0/0/exit-7/0',0),('AB=0/0/exit-7/7',0)]:
            cmd=src+'data="%s"\nrc=%d\n_sahara126_after AB shared-producer recover'%(data,rc)
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,36,(p.stdout,p.stderr))
            self.assertFalse(p.stderr or p.stdout.splitlines()[1:])
        for args in ('','AB','AB shared-clean recover','BA shared-both limit','XX shared-clean stop','AB shared-relay stop extra'):
            p=subprocess.run(['bash','--noprofile','--norc','-c',src+'_sahara126_after '+args],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,37,(p.stdout,p.stderr))
            self.assertFalse(p.stderr or p.stdout.splitlines()[1:])

    def test_after_faults(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        for args in ('AB shared-clean stop','BA shared-producer recover'):
            for code in (3,7,80,127):
                cmd=src.replace('_sahara126_worker 0 0 </dev/null >/dev/null &','( exit %d ) &'%code)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd+'\nset -eu\n_sahara126_after '+args],capture_output=True,text=True,timeout=15)
                self.assertEqual(p.returncode,34,(p.stdout,p.stderr))
                self.assertFalse(p.stderr or p.stdout.splitlines()[1:])

    def test_follow_pair_cleanup(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        harness=r'''
_sahara126_groups() { printf '%s=0/0/exit-%s' "$2" "$result"; }
_sahara126_worker() { if [ "$2" = 0 ]; then return "$left"; else return "$right"; fi; }
wait() {
    if [ "$1" = "$follow_pid" ]; then echo A >&3
    elif [ "$1" = "$peer_pid" ]; then echo B >&3
    else exit 99; fi
    builtin wait "$1"
}
'''
        for order in ('AB','BA'):
            for args,result,code in [('shared-clean stop','0/skip',7),('shared-producer recover','7/0',3)]:
                for a,b in [(7,code),(0,0),(0,10-code),(3,127),(127,127),(0,code)]:
                    cmd=src+harness+'\nexec 3>&2\nset -eu -o pipefail\nleft=%d\nright=%d\nresult=%s\n_sahara126_after %s %s'%(a,b,result,order,args)
                    p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=10)
                    ok=(a,b)==(0,code)
                    self.assertEqual(p.returncode,0 if ok else 34,(p.stdout,p.stderr))
                    self.assertEqual(p.stderr.splitlines(),list(order))
                    self.assertEqual(p.stdout.splitlines()[1:],[order+'=0/0/exit-'+result+'/run/0/'+str(code)] if ok else [])

    def test_follow_pair_skips(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src=src.replace('_sahara126_worker 0 "$peer_code" </dev/null >/dev/null &','echo peer >&3; _sahara126_worker 0 "$peer_code" </dev/null >/dev/null &')
        for order in ('AB','BA'):
            for mode,policy in [('producer','limit'),('relay','stop'),('both','stop')]:
                cmd=src+'\nexec 3>&2\nset -eu\n_sahara126_after %s shared-%s %s'%(order,mode,policy)
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
                self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
                self.assertTrue(p.stdout.endswith('/skip'))
                self.assertFalse(p.stderr)

    def test_follow_retry_runs(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        trace=r'''
wait() {
    case "${FUNCNAME[1]}" in
        _sahara126_after)
            if [ "$1" = "$follow_pid" ]; then echo A >&3
            elif [ "$1" = "$peer_pid" ]; then echo B >&3
            else exit 99; fi ;;
        _sahara126_follow_retry)
            [ "$1" = "$retry_pid" ] && echo retry >&3 || exit 98 ;;
    esac
    builtin wait "$1"
}
'''
        for order in ('AB','BA'):
            for policy,record in [('recover','0/skip/run/0/7/0'),('limit','0/skip/run/0/7/7'),('stop','7/0/run/0/3/skip')]:
                cmd=src+trace+'\nexec 3>&2\nset -eu -o pipefail\n_sahara126_follow_retry '+order+' '+policy
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
                self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
                self.assertEqual(p.stdout.splitlines()[1:],[order+'=0/0/exit-'+record])
                self.assertEqual(p.stderr.splitlines(),list(order)+([] if policy=='stop' else ['retry']))

    def test_follow_retry_guards(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src+="""
exec 3>&2
set -eu -o pipefail
_sahara126_after() { printf '%s' "$data"; return "$rc"; }
_sahara126_worker() { echo "$1/$2" >&3; return "$actual"; }
"""
        def check(args,status,data='',rc=0,actual=0,trace=''):
            cmd=src+'data="%s"\nrc=%d\nactual=%d\n_sahara126_follow_retry %s'%(data,rc,actual,args)
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,status,(args,p.stdout,p.stderr))
            self.assertEqual(p.stderr.strip(),trace)
            self.assertEqual(p.stdout.splitlines()[1:],[])
        for args in ('','AB','XY stop','AB unknown','BA limit extra'):
            check(args,33)
        for order in ('AB','BA'):
            pair=order+'=0/0/exit-0/skip/run/0/7'
            stop=order+'=0/0/exit-7/0/run/0/3'
            for policy,code in [('recover',0),('limit',7)]:
                args=order+' '+policy
                for invalid in ('',pair+' extra',pair[:-1],order[::-1]+pair[2:],stop,pair[:-3]+'7/0'):
                    check(args,32,invalid)
                check(args,32,pair,1)
                for actual in (7-code,3,127):
                    check(args,31,pair,0,actual,'0/'+str(code))
            check(order+' stop',32,pair)
            check(order+' stop',32,stop,1)

    def test_follow_gate_runs(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        trace=r'''
wait() {
    local label rc
    case "${FUNCNAME[1]}" in
        _sahara126_after)
            if [ "$1" = "$follow_pid" ]; then label=A
            elif [ "$1" = "$peer_pid" ]; then label=B
            else exit 99; fi ;;
        _sahara126_follow_retry) [ "$1" = "$retry_pid" ] || exit 98; label=retry ;;
        _sahara126_follow_gate) [ "$1" = "$child_pid" ] || exit 97; label=C ;;
        *) builtin wait "$1"; return ;;
    esac
    if builtin wait "$1"; then rc=0; else rc=$?; fi
    printf '%s-%s\n' "$label" "$rc" >&3
    return "$rc"
}
'''
        for order in ('AB','BA'):
            for policy,record,extra in [('recover','0/skip/run/0/7/0/C-0',['retry-0','C-0']),
                                        ('limit','0/skip/run/0/7/7/C-skip',['retry-7']),
                                        ('stop','7/0/run/0/3/skip/C-skip',[])]:
                cmd=src+trace+'\nexec 3>&2\nset -eu -o pipefail\n_sahara126_follow_gate '+order+' '+policy
                p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=20)
                self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
                self.assertEqual(p.stdout.splitlines()[1:],[order+'=0/0/exit-'+record])
                first=['A-0','B-3' if policy=='stop' else 'B-7']
                self.assertEqual(p.stderr.splitlines(),(first if order=='AB' else first[::-1])+extra)

    def test_follow_gate_guards(self):
        import pathlib,subprocess
        src=(pathlib.Path(__file__).parent/'c_126.sh').read_text()
        src+="""
exec 3>&2
set -eu -o pipefail
_sahara126_follow_retry() { printf '%s' "$data"; return "$rc"; }
_sahara126_worker() { echo "child $1/$2" >&3; return "$actual"; }
"""
        def check(args,status,data='',rc=0,actual=0,trace='',suffix=''):
            cmd=src+'data="%s"\nrc=%d\nactual=%d\n_sahara126_follow_gate %s'%(data,rc,actual,args)
            p=subprocess.run(['bash','--noprofile','--norc','-c',cmd],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,status,(args,p.stdout,p.stderr))
            self.assertEqual(p.stderr.splitlines(),[trace] if trace else [])
            self.assertEqual(p.stdout.splitlines()[1:],[data+suffix] if suffix else [])
        for args in ('','AB','XX stop','AB unknown','BA limit extra'):
            check(args,30)
        for order in ('AB','BA'):
            records={'recover':order+'=0/0/exit-0/skip/run/0/7/0',
                     'limit':order+'=0/0/exit-0/skip/run/0/7/7',
                     'stop':order+'=0/0/exit-7/0/run/0/3/skip'}
            for mode,value in records.items():
                args=order+' '+mode
                check(args,29,value,rc=1)
                for invalid in ('',value+' extra',value[:-1],order[::-1]+value[2:],value.replace('run/0','run/7')):
                    check(args,29,invalid)
                for other in records.values():
                    if other!=value:check(args,29,other)
                if mode=='recover':
                    for code in (3,7,127):
                        check(args,28,value,actual=code,trace='child 0/0')
                    check(args,0,value,trace='child 0/0',suffix='/C-0')
                else:
                    check(args,0,value,suffix='/C-skip')

    def test_good(self):
        for pid in (3,5,54321):
            for fault in ('','eintr','probe_scratch','zero_pointer_noise','iso_scratch','join_reuse','delivery_scratch','pair_scratch','refill_scratch','depth_noise','one_noise','zero_noise','final_reuse','qd_noise','qd_scratch','before_noise','after_noise','isolated_noise','received_noise','empty_noise','dc_noise','again_reuse','again_first','repeat_scratch','repeat_unused','rsent_noise','rread_noise','rdone_noise','rc_reuse','rc_prior','post_noise','qm_reuse','qm_first','pd_noise','ad_noise','ic_noise','ic_scratch','pr_noise'):
                for reverse in (True,False):
                    for recycle in (True,False):
                        with self.subTest(pid=pid,fault=fault,reverse=reverse,recycle=recycle):
                            self.assertEqual(machine(fault,pid,reverse,recycle)[0],p.SUCCESS)
    def test_faults(self):
        for fault,want in errors.items():
            for reverse in (False,True):
                for recycle in (False,True):
                    with self.subTest(fault=fault,reverse=reverse,recycle=recycle):
                        got,polls=machine(fault,5,reverse,recycle)
                        self.assertEqual(hex(got),hex(want))
                        if fault=='stuck':self.assertEqual(polls,160)
if __name__=='__main__':
    if not __debug__:sys.exit("Run without optimization so all checks are active.")
    if len(sys.argv)==3 and sys.argv[1] in ('--baseline','--capture'):
        if sys.argv[1]=='--capture':
            # Load only the known diagnostic in memory, never extract or execute the ZIP.
            key='volume/s36/launchd-checkpoint'
            with zipfile.ZipFile(sys.argv[2]) as archive:
                if archive.namelist().count(key)!=1 or archive.getinfo(key).file_size!=304208:
                    sys.exit('Expected one 0.36 checkpoint in the G4 capture')
                data=archive.read(key)
        else:
            data=prep.mh.read_blob(sys.argv[2])
        if hashlib.sha256(data).hexdigest()!=prep.FILES[0][1]:sys.exit('Need verified s36')
        REAL=prep.mh.inspect(prep.build(data))[1]
        if any(REAL.word(a)!=v for a,v in CODE.items()):sys.exit("Image differs from plan")
        del sys.argv[1:]
    print("456 positive and %d negative scenarios (%d fault combinations)"%(len(errors),4*len(errors)))
    unittest.main()
