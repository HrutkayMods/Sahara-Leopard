"""Sahara 0.71. Retain the 0.70 checkpoint. Emit PPC32 instructions for the private diagnostic only.
No general service dispatch. No calls into user libraries from the child.
Python 2.5 or later. All addresses are virtual addresses in the PPC slice.
"""
START, END = 0x9f30, 0xa43c
HANDLER, SIGNAL = 0x93a0, 0x1b754
MARKERS, SUCCESS = 0x7a98, 0x158cc
REQUEST, QUERY = 0x21729, 0x1b3e4
ALLOCATE, MOVE, ATTR, RELEASE = 0x1b3b4, 0x1b414, 0x1b3d4, 0x1b9b4
TOKEN, FRAME = 0x5339, 288
FAILURES = ((-36,"kernel"),(-37,"members"),(-38,"member"),(-39,"attributes"),
            (-40,"width"),(-41,"pending"),(-42,"release"),(-43,"token_send"),
            (-44,"queued"),(-45,"token_receive"),(-46,"token_header"),(-47,"drain"))
def d(op,t,a,n):
    return (op<<26)|(t<<21)|(a<<16)|(n&65535)
def addi(t,a,n):return d(14,t,a,n)
def li(t,n):return addi(t,0,n)
def lis(t,n):return d(15,t,0,n)
def cmpi(a,n):return d(11,0,a,n)
def cmp(a,b):return d(31,0,a,b<<11)
def lw(t,a,n):return d(32,t,a,n)
def sw(t,a,n):return d(36,t,a,n)
def move(t,a):return addi(t,a,0)
def branch(pc,target,op=0x48000000):
    delta=target-pc
    lim=1<<(25 if op>>26==18 else 15)
    if delta%4 or not -lim<=delta<lim:raise ValueError("branch range")
    return op|(delta&(2*lim-4))

def generate():
    code={};labels={};fix=[];syscalls={};cursor=[START]
    def pc():return cursor[0]
    def emit(*ops):
        for op in ops:
            if pc() in code:raise ValueError("overlap")
            code[pc()]=op
            cursor[0]+=4
    def label(name):
        if name in labels:raise ValueError(name)
        labels[name]=pc()
    def b(name,op=0x48000000):
        fix.append((pc(),name,op));emit(0)
    def eq(name):b(name,0x41820000)
    def ne(name):b(name,0x40820000)
    def lt(name):b(name,0x41800000)
    def gt(name):b(name,0x41810000)
    def call(dest):b(dest,0x48000001)
    def sc(n,error=None):
        emit(li(0,n));syscalls[pc()]=n;emit(0x44000002)
        if error:b(error)
        else:emit(0x60000000)
    def valid(reg,bad):
        emit(addi(10,reg,1),d(10,0,10,1));b(bad,0x40810000)
    def port(reg,n,bad):
        emit(li(0,n));call("port");b(bad,0x40810000);emit(move(reg,3))
    def fields(items):
        for j,v in enumerate(items):
            if isinstance(v,str):reg=int(v[1:])
            elif j==1:
                # r5 is also the send length for the following Mach trap.
                reg=5
                emit(li(5,v))
            elif v==0:reg=31
            else:
                reg=10
                if v>32767:emit(lis(10,v>>16),d(24,10,10,v))
                else:emit(li(10,v))
            emit(sw(reg,30,4*j))
    def check(base,items,bad):
        for j,v in enumerate(items):
            if v is None:continue
            emit(lw(3,base,4*j))
            if isinstance(v,str):emit(cmp(3,int(v[1:])))
            else:emit(cmpi(3,v))
            ne(bad)
    def msg(size,recv,ms,bad,base=30,empty=False):
        if recv:
            emit(move(7,recv),li(8,ms))
            if size:call("rpc")
            else:call("receive")
        else:
            emit(move(3,base))
            if base==29:emit(li(5,size))  # response built by the handler
            call("send")
        if empty:emit(cmp(3,22))
        ne(bad)
    # r30 request/RPC, r29 response, r31 zero, r22 MACH_RCV_TIMED_OUT.
    # Keep the outgoing argument area free. No return to the service loop.
    emit(d(37,1,1,-2304),addi(30,1,128),addi(29,1,1152),li(31,0),
         lis(22,0x1000),d(24,22,22,0x4003))
    sc(20);emit(cmpi(3,2));ne("identity")
    sc(39);emit(cmpi(3,1));ne("identity")
    # Earlier launchd initialization ignores signals. Ensure wait4 can
    # collect this child. Change only the disposable PID 2 process.
    emit(li(3,20),li(4,0));call(SIGNAL);emit(cmpi(3,-1));eq("signal")
    emit(lis(18,2),lw(28,18,0x2ab4),lw(24,18,0x2aac))
    valid(28,"endpoint");valid(24,"endpoint")
    emit(cmp(28,24));eq("endpoint")
    # Check the actual registration for this port before creating the child.
    emit(0x5782d1ba,lw(12,18,0x2ad4),cmpi(12,0));eq("table")
    emit(lw(9,18,0x2ad8),addi(0,2,4),0x7f804840);b("table",0x419d0000)
    emit(0x7d42602e,d(10,0,10,HANDLER));ne("table")
    port(27,-26,"ports");port(23,-28,"ports")
    fields((0x80001513,52,"r23","r27",0,3410,1,"r28",0,0x1400,0,0,4))
    msg(52,27,2000,"set_port")
    check(30,(None,36,None,"r27",None,3510),"set_port")
    # Require both a null remote port and KERN_SUCCESS.
    emit(lw(3,30,8),lw(4,30,32),0x7c632379);ne("set_port")  # or. r3,r3,r4
    # Exact internal request 137001 and expected reply 137101.
    # A direct detour keeps the rest of the 0.36 client and server in place.
    b("idle_setup")
    label("resume")
    emit(d(24,14,14,REQUEST),addi(19,14,100))
    sc(2,"fork")
    emit(move(26,3));sc(20);emit(cmpi(3,2));eq("server")
    # A fork child gets fresh port names. Never use a name copied from PID 2.
    label("client")
    emit(li(18,1));lt("child_exit")
    sc(39);emit(cmpi(3,2));ne("child_exit")
    port(23,-28,"child_exit");port(27,-26,"child_exit")
    emit(li(15,0x1513))
    fields(("r15",36,"r23","r27",0,3409,0,0,4))
    msg(36,27,2000,"child_exit")
    check(30,(None,40,0,"r27",None,3509,1),"child_exit")
    emit(lw(3,30,0),cmpi(3,0));b("child_exit",0x40800000)
    emit(d(40,3,30,38),cmpi(3,0x1100));ne("child_exit")  # lhz, descriptor type and disposition
    emit(lw(28,30,28));valid(28,"child_exit")
    port(25,-26,"child_exit")
    emit(cmp(25,28));eq("child_exit");emit(cmp(25,27));eq("child_exit")
    emit(li(18,3))
    fields(("r15",24,"r28","r25",0,"r14"))
    msg(24,0,2000,"child_exit")
    emit(li(18,4))
    msg(0,25,5000,"child_exit")
    check(30,(0x1200,36,0,"r25",None,"r19",None,None,0),"child_exit")
    emit(li(18,6))
    msg(0,25,25,"child_exit",empty=True)
    emit(li(18,0))
    label("child_exit")
    emit(move(3,18));sc(1);emit(0)

    label("server")
    emit(cmpi(26,2));b("fork",0x40810000)
    # r20 holds the last attempted phase until the reply has been sent.
    emit(li(20,1))
    msg(0,24,6000,"reap")
    emit(li(20,2))
    check(30,(0x1112,24,None,"r28",None,"r14"),"reap")
    emit(lw(25,30,8));valid(25,"reap")
    emit(li(20,3),move(3,30),move(4,29))
    call(HANDLER)
    label("after_handler")
    emit(cmpi(3,1));ne("reap")  # recognized by the MIG server
    check(29,(18,36,"r25",0,None,"r19",None,None,0),"reap")
    # Preserve the checked reply in r29. Reuse the spent request buffer
    # at r30 to verify the demand set before sending any success reply.
    b("probe_empty")
    label("reply_ready")
    emit(sw(31,29,16))
    msg(36,0,2000,"reap",29)
    emit(li(20,0))
    label("reap")
    emit(li(21,160))
    label("poll")
    emit(move(3,26),addi(4,1,96),li(5,1),li(6,0));sc(7,"waiterr")
    emit(cmp(3,26));eq("reaped")
    emit(cmpi(3,0));ne("wait")
    label("pause")
    msg(0,27,50,"timer",empty=True)
    emit(d(13,21,21,-1));gt("poll");b("timeout")
    label("waiterr")
    emit(cmpi(3,4));eq("pause");b("wait")
    label("reaped")
    emit(lw(3,1,96))
    for j in (1,3):
        emit(cmpi(3,j*256));eq("client%d"%j)
    for j in (2,3,4):
        emit(cmpi(20,j));eq("query_failure" if j==3 else "server%d"%j)
    # Decode the demand probe before the expected child timeout.
    b("probe_result")
    label("child_result")
    eq("client4")
    emit(cmpi(3,6*256));eq("client6")
    emit(cmpi(20,1));eq("server1")
    emit(0x7c63a379);ne("status")  # or. r3,r3,r20 checks status and phase
    # After a clean wait, detach the member before the final request
    # queue probe. Preserve the same final call site and link register.
    b("detach")
    label("request_empty")
    emit(li(8,25));call("receive");emit(cmp(3,22));ne("queue")
    b(MARKERS)
    if pc()!=0xa418:raise ValueError("main layout")
    # Reuse three disabled diagnostic paths. Keep all entry stops.
    # Reap first. The parent status in r3 must survive both comparisons.
    cursor[0]=0x7a20
    label("probe_result")
    emit(cmpi(20,5));eq("unexpected_message")
    emit(cmpi(20,6));eq("probe_error")
    emit(cmpi(3,4*256));b("child_result")
    label("unexpected_message");emit(0)
    if pc()!=0x7a3c:raise ValueError("probe result layout")

    cursor[0]=0x7a40
    label("probe_empty")
    # The receive helper returns CR0 set by cmpwi r3,0. li preserves it.
    # Zero means an extra message. Only the exact timeout in r22 passes.
    emit(move(7,16),li(8,25));call("receive")
    emit(li(20,5));eq("reap")
    emit(li(20,6),cmp(3,22));ne("reap")
    emit(li(20,4));b("reply_ready")
    if pc()!=0x7a68:raise ValueError("probe overlap")

    cursor[0]=0x7a6c
    label("probe_error");emit(0)
    label("phase_route")
    eq("drained");b("parity")
    if pc()!=0x7a78:raise ValueError("phase overlap")

    for name in ("detach_failure","recheck_failure","nonempty_set"):
        label(name);emit(0)
    if pc()!=0x7a84:raise ValueError("stop overlap")

    # Use two disabled blocks behind existing stops. Never touch the
    # socket setup path at 0x7ba0, also reached from 0x7a18.
    cursor[0]=0xb628
    label("detach")
    emit(move(3,23),move(4,17),li(5,0));call(MOVE)
    emit(cmpi(3,0));ne("detach_failure")
    # Only the queued removal has phase 9. Carry CR0 across the branch.
    emit(cmpi(20,9));b("queued_moved")
    if pc()!=0xb648:raise ValueError("detach layout")
    cursor[0]=0xb67c
    label("recheck")
    emit(li(0,-1),sw(0,1,108),
         move(3,23),move(4,16),addi(5,1,104),addi(6,1,108))
    call(QUERY)
    emit(cmpi(3,0));ne("recheck_failure")
    emit(lw(9,1,108),cmpi(9,0));ne("nonempty_set")
    b("queued_rechecked")
    # The branch above skips the worker success branch at 0xb6b0.
    if pc()!=0xb6b0:raise ValueError("cleanup layout")

    # Parent only. First send after removal, second send before removal.
    # Reuse the old request area, never the child reply or handler frame.
    cursor[0]=0xb5b0
    label("direct_send")
    fields((20,24,"r17",0,0))
    # Phase zero uses 0x5342. Phase one uses 0x5343. Preserve the
    # expected ID outside the shared send and receive buffer.
    emit(addi(18,20,0x5342),sw(18,30,20))
    emit(move(3,30));call("send");b("direct_sent")
    if pc()!=0xb5e0:raise ValueError("direct send layout")

    # After both send and removal, leave the new token queued and
    # try the original demand set first. Success means unexpected data.
    # Only the exact timeout permits an attempt on the port itself.
    cursor[0]=0xb64c
    label("direct_sent")
    ne("direct_send_failure");b("queued_sent")
    label("isolation_probe")
    emit(li(8,25));call("receive")
    eq("isolation_data")
    emit(cmp(3,22));ne("isolation_error")
    b("queued_probe_checked")
    if pc()!=0xb66c:raise ValueError("isolation layout")

    cursor[0]=0x76b0
    emit(0)  # retire the old send check
    label("direct_ready")
    # Poison every checked field before receive. In particular, the old
    # size and message ID must not pass after a short or missing write.
    emit(li(0,-1),sw(31,30,0),sw(31,30,4),sw(0,30,8),
         sw(31,30,12),sw(31,30,20))
    msg(0,17,250,"direct_receive_failure")
    b("direct_header")
    label("direct_send_failure");emit(0)
    label("direct_receive_failure");emit(0)
    if pc()!=0x76e8:raise ValueError("direct receive layout")

    cursor[0]=0x7660
    label("direct_header")
    check(30,(0x1100,24,0,"r17"),"direct_header_failure")
    b("direct_id")
    label("direct_header_failure");emit(0)
    label("direct_id_failure");emit(0)
    if pc()!=0x769c:raise ValueError("direct header layout")

    cursor[0]=0x8b34
    label("direct_id")
    emit(lw(3,30,20),cmp(3,18));ne("direct_id_failure")
    b("queued_id_checked")
    label("direct_probe")
    emit(li(8,25));call("receive")
    emit(cmp(3,22));ne("direct_drain_failure")
    b("queued_done")
    if pc()!=0x8b58:raise ValueError("direct drain layout")

    cursor[0]=0x74f8
    label("restore_request")
    emit(move(7,24));b("request_empty")
    label("direct_drain_failure");emit(0)
    emit(0)  # Retired 0.42 success stop
    label("isolation_data");emit(0)
    label("isolation_error");emit(0)
    if pc()!=0x7510:raise ValueError("isolation stop layout")
    emit(0)  # Retire 0.43 success.

    # Once direct receive and drain succeed, rejoin the SAME port to
    # its original set. Only PID 2 reaches here after collecting the child.
    # Use separate pointer/count outputs at sp+112 and sp+116.
    cursor[0]=0x15554
    label("rejoin_move")
    emit(move(3,23),move(4,17),move(5,16));call(MOVE)
    emit(cmpi(3,0));ne("rejoin_move_error")
    label("rejoin_query")
    emit(sw(31,1,112),li(0,-1),sw(0,1,116),
         move(3,23),move(4,16),addi(5,1,112),addi(6,1,116))
    call(QUERY)
    emit(cmpi(3,0));ne("rejoin_query_error")
    emit(lw(9,1,116),cmpi(9,1));ne("rejoin_count_error")
    # Require a non-low aligned PPC32 array and the original name.
    emit(lw(4,1,112),d(10,0,4,4096));lt("rejoin_array_error")
    emit(d(28,4,10,3));ne("rejoin_array_error")
    emit(lw(9,4,0),cmp(9,17));ne("rejoin_member_error")
    b("rejoin_release")
    if pc()!=0x155c4:raise ValueError("rejoin query layout")
    cursor[0]=0x156c4
    label("rejoin_release")
    # r4 still holds the validated array. Release exactly one name.
    emit(move(3,23),li(5,4));call(RELEASE)
    emit(cmpi(3,0));ne("rejoin_release_error")
    b("rejoin_phase")
    for why in ("move","query","count","array","member","release"):
        label("rejoin_"+why+"_error");emit(0)
    if pc()!=0x156f4:raise ValueError("rejoin stop layout")
    # r18 holds the send ID, r19 the independent expected receive ID.
    # The client has exited. These nonvolatile registers are available
    # until the final request check. Queue A and B before receiving.
    cursor[0]=0x158e4
    label("pair_begin")
    emit(li(18,0x5345),li(19,0x5345))
    label("pair_send")
    b("delivery_send")
    label("pair_sent")
    emit(cmpi(18,0x5345));ne("depth_route")
    emit(li(18,0x5346));b("pair_send")
    if pc()!=0x15900:raise ValueError("pair send layout")

    cursor[0]=0x15960
    label("pair_checked")
    emit(cmpi(19,0x5345));ne("depth_after")
    b("pair_advance")
    label("pair_read")
    b("delivery_receive")
    label("pair_drain")
    emit(move(7,16));b("delivery_timeout")
    if pc()!=0x15978:raise ValueError("pair receive layout")

    # A was verified. Append C behind B. The child wait has ended,
    # so r21 can hold the expected depth across the status calls.
    cursor[0]=0x159a8
    label("pair_advance")
    emit(li(19,0x5346),li(21,2),li(18,0x5347));b("pair_send")
    emit(0)
    label("depth_after")
    # After checking B or C, sample again before the next receive.
    emit(addi(19,19,1),addi(21,21,-1));b("depth_reset")
    if pc()!=0x159c8:raise ValueError("drain layout")

    # After B read A. After the second rejoin read the new token.
    # After sending C the pending pair must
    # be B,C. Reuse the spent reply area at sp+1152 for PPC32 status.
    # The 1024-byte receive area ends at sp+1152 (exclusive).
    cursor[0]=0x159f0
    label("depth_route")
    emit(cmpi(18,0x5347));ne("pair_read")
    label("depth_reset")
    emit(li(0,-1),sw(0,1,1168),li(0,10),sw(0,1,120),move(3,23))
    b("depth_query")
    if pc()!=0x15a10:raise ValueError("depth route layout")

    cursor[0]=0x15a68
    label("depth_query")
    emit(move(4,17),li(5,2),addi(6,1,1152),addi(7,1,120))
    call(ATTR)
    emit(cmpi(3,0));ne("depth_error")
    b("depth_check")
    if pc()!=0x15a88:raise ValueError("depth query layout")

    cursor[0]=0x15bb0
    label("depth_check")
    # Compare the unsigned word count before reading the message count.
    # The branch leaves CR0 intact for the width error path.
    emit(lw(9,1,120),d(10,0,9,10));ne("depth_width")
    emit(lw(9,1,1168),cmp(9,21));ne("depth_mismatch")
    # Preserve CR0 for the second delivery phase check.
    emit(cmpi(20,5));b("depth_repeat")
    if pc()!=0x15bd0:raise ValueError("depth check layout")

    cursor[0]=0x1500c
    label("depth_next")
    emit(cmpi(21,0));eq("pair_drain")
    b("pair_read")
    if pc()!=0x15018:raise ValueError("depth dispatch layout")
    emit(0)  # Retire 0.63 success.

    cursor[0]=0x156f4
    # Only unequal widths reach this branch. Short replies fall through.
    label("depth_width");gt("depth_long")
    label("depth_short");emit(0)
    label("depth_count");emit(0)
    if pc()!=0x15700:raise ValueError("depth stop layout")
    # The phase 8 mismatch path still has the sampled count in r9.
    # An explicit 0xffffffff and an untouched output look identical.
    label("depth_classify")
    emit(cmpi(9,-1));eq("depth_sentinel")
    label("depth_post_count");emit(0)
    label("depth_sentinel");emit(0)
    if pc()!=0x15710:raise ValueError("count sentinel layout")
    emit(0)  # Retire 0.62 success.
    # The rejoined port must deliver all three tokens through the set.
    # Preserve the stop at 0x15760. Guard the new block with a stop.
    cursor[0]=0x15764
    label("delivery_send")
    fields((20,24,"r17",0,0))
    emit(move(10,18),sw(10,30,20))
    emit(move(3,30));call("send");ne("delivery_send_error")
    b("delivery_sent")
    label("delivery_send_error");emit(0)
    label("delivery_receive_error");emit(0)
    if pc()!=0x157a0:raise ValueError("delivery send layout")

    # Keep the initial 0x5342 check separate. After direct receipt of
    # 0x5343 require zero pending messages before the duplicate probe.
    emit(0)
    label("queued_id_checked")
    emit(cmpi(20,0));eq("queued_probe_setup")
    emit(li(21,0));b("depth_reset")
    label("queued_zero_checked")
    emit(cmpi(20,4));eq("queued_empty")
    label("queued_probe_setup")
    emit(move(7,17));b("direct_probe")
    if pc()!=0x157c4:raise ValueError("direct depth layout")

    cursor[0]=0x15720
    label("delivery_receive")
    # Invalidate every checked field. Timeout or partial writes cannot
    # inherit the valid ID and length from the outgoing token.
    emit(li(0,-1),sw(31,30,0),sw(31,30,4),sw(0,30,8),
         sw(31,30,12),sw(31,30,20))
    emit(move(7,16),li(8,250));call("receive")
    b("delivery_bits")  # unconditional b preserves the helper's CR0
    if pc()!=0x15748:raise ValueError("delivery receive layout")

    cursor[0]=0x15094
    label("delivery_bits")
    ne("delivery_receive_error")
    check(30,(0x1100,24),"delivery_format_error")
    b("delivery_ports")
    label("delivery_format_error");emit(0)
    if pc()!=0x150b8:raise ValueError("delivery bits layout")

    cursor[0]=0x151f8
    label("delivery_ports")
    check(30,(None,None,0,"r17"),"delivery_port_error")
    b("delivery_id")
    label("delivery_port_error");emit(0)
    if pc()!=0x15218:raise ValueError("delivery port layout")

    cursor[0]=0x15524
    label("delivery_id")
    emit(lw(3,30,20),cmp(3,19));ne("delivery_id_error")
    b("delivery_checked")
    label("delivery_timeout")
    emit(li(8,25));call("receive")
    emit(cmp(3,22));b("delivery_empty")
    if pc()!=0x15544:raise ValueError("delivery ID layout")

    cursor[0]=0x15648
    label("delivery_empty")
    ne("delivery_drain_error");b("delivery_drained")
    label("delivery_id_error");emit(0)
    label("delivery_drain_error");emit(0)
    if pc()!=0x15658:raise ValueError("delivery drain layout")
    # After the final timeout, repeat the membership query without
    # moving the port. The earlier child check requires r20 == 0.
    # All five passes reset both output slots and release the fresh array.
    cursor[0]=0x1514c
    label("rejoin_confirm")
    emit(li(20,1));b("rejoin_query")
    label("rejoin_phase")
    emit(cmpi(20,0));eq("pair_begin")
    b("queued_released")
    if pc()!=0x15160:raise ValueError("confirmation layout")
    # Phase zero handles B,C. In the queued test, r20 is one before
    # removal, two after removal and three just before direct receipt.
    # After direct receipt r21 becomes zero. Phase four follows the timeout.
    label("depth_dispatch")
    eq("depth_next")
    emit(cmpi(21,0));eq("queued_zero_checked")
    emit(cmpi(20,2));eq("queued_isolate");gt("queued_direct")
    b("queued_member")
    if pc()!=0x1517c:raise ValueError("sample routing layout")

    # Keep the original first direct test unchanged. For 0x5343,
    # require a fresh count of one AFTER the former set times out.
    cursor[0]=0x15428
    label("queued_probe_checked")
    emit(cmpi(20,0));eq("queued_direct")
    emit(li(20,11));b("depth_reset")
    label("queued_direct")
    b("direct_ready")
    if pc()!=0x1543c:raise ValueError("isolation depth layout")

    cursor[0]=0x15658
    label("queued_empty")
    # The last count is zero. Refresh both set outputs, without a MOVE.
    b("queued_clear")

    cursor[0]=0x15b0c
    label("queued_rechecked")
    # Phase four confirms the set after direct receipt and the timeout.
    # Check phase 11 separately from both earlier removals.
    emit(cmpi(20,4));ne("queued_check_phase")
    b("rejoin_move")
    if pc()!=0x15b18:raise ValueError("detach confirmation layout")
    label("depth_long");emit(0)

    # Phase one runs the queued detach. Phase four has just restored
    # the same member and released the fresh one-element array.
    cursor[0]=0x157c4
    label("rejoin_select")
    # The only higher phase here is 7, after the last array release.
    emit(cmpi(20,4));eq("delivery_again")
    gt("delivery_complete")
    b("direct_send")
    emit(0)  # Retire the 0.56 stop at 0x157d4.
    # A different token goes through the same set after the second
    # rejoin. Its send and expected IDs survive receive-buffer reuse.
    label("delivery_again")
    emit(li(18,0x5348),li(19,0x5348));b("delivery_send")
    label("delivery_checked")
    emit(cmpi(20,5));eq("delivery_consumed")
    b("pair_checked")
    label("delivery_drained")
    emit(cmpi(20,6));ne("rejoin_confirm")
    b("delivery_complete")
    emit(0)  # Retire 0.57 success.
    # Reuse the original status query and its sentinel and width checks.
    # A send in the first rejoin follows the original ordered sequence.
    label("delivery_sent")
    emit(cmpi(20,4));ne("pair_sent")
    # Phases 4 through 7 and 9 share the increment. Phases 5 and 10 expect one.
    emit(li(21,1));b("delivery_complete")
    label("delivery_consumed")
    emit(li(21,0))
    label("delivery_complete")
    emit(addi(20,20,1));b("depth_reset")
    # Phase 9 samples the queued port before removal. Preserve CR0
    # to keep its failure separate from the final zero in phase 8.
    label("depth_mismatch")
    emit(cmpi(20,8));lt("depth_count")
    b("queued_mismatch")
    if pc()!=0x15828:raise ValueError("post-release layout")
    # Only the second rejoin uses phases 5 through 8. Each checked
    # count gates one step. Restore CR0 for all previous phases.
    label("depth_repeat")
    lt("depth_earlier");eq("pair_read")
    emit(cmpi(20,6));eq("pair_drain")
    b("depth_finish")
    label("depth_earlier")
    emit(cmpi(20,0));b("depth_dispatch")
    if pc()!=0x15844:raise ValueError("second depth layout")
    emit(0)  # Retire the 0.58 success stop.
    # First zero after timeout gates membership. Only the next zero
    # after release allows the request and worker checks to resume.
    label("depth_finish")
    emit(cmpi(20,7));eq("rejoin_query")
    b("queued_checked")
    emit(0)  # Retire the 0.59 success stop.
    if pc()!=0x15858:raise ValueError("final depth layout")
    emit(0)  # Retire 0.60 success.
    code[0x15900]=0  # Retire 0.61 success.
    # The count of one after sending 0x5343 does not identify the set.
    # Query that set again before removing the still-queued member.
    label("queued_member")
    emit(li(20,9));b("rejoin_query")
    label("queued_released")
    # Sample the private queue again after the membership array
    # has been released. The expected count is still one.
    emit(cmpi(20,9));ne("rejoin_select")
    emit(li(21,1));b("depth_reset")
    if pc()!=0x15874:raise ValueError("queued member layout")
    emit(0)  # Retire the 0.64 success stop.
    label("queued_checked")
    # Phase 8 is done. Phase 9 removes the queued right. Phases 10 and 11
    # may query the empty set only after another verified count of one.
    emit(cmpi(20,9));lt("queued_finished")
    gt("queued_clear");b("detach")
    label("queued_finished")
    b("restore_request")
    emit(0)
    label("queued_count_error");emit(0)
    emit(0)  # Retire the 0.65 success stop.
    label("queued_moved")
    eq("delivery_complete")  # Increment phase 9 to 10. r21 is still one.
    label("queued_clear")
    # Refresh both output slots before every empty-set query.
    emit(sw(31,1,104));b("recheck")
    if pc()!=0x158a4:raise ValueError("post-detach depth layout")
    emit(0)  # Retire the 0.66 success stop.
    label("queued_check_phase")
    # A timeout and a depth of one cannot establish that the former
    # set is still empty. Require a fresh query before direct receipt.
    emit(cmpi(20,11));eq("queued_pre_receive")
    b("queued_removed")
    if pc()!=0x158b4:raise ValueError("isolation membership layout")
    emit(0)  # Retire the 0.67 success stop.
    label("queued_pre_receive")
    # Recheck the queue after the empty-set query. Keep the expected
    # count of one in r21. Only phase 3 may now enter direct receipt.
    emit(li(20,3));b("depth_reset")
    label("queued_side")
    # The comparison with 10 leaves only phases 9 and 11 here.
    lt("queued_count_error")
    label("queued_isolation_count_error");emit(0)
    if pc()!=0x158c8:raise ValueError("pre-receive layout")
    emit(0)  # Retire the shared 0.68 and 0.69 success marker.
    if pc()!=SUCCESS:raise ValueError("0.70 marker layout")
    cursor[0]=0x15b1c
    label("queued_mismatch")
    eq("depth_classify")
    emit(cmpi(20,10));ne("queued_side")
    label("queued_move_count_error");emit(0)
    if pc()!=0x15b2c:raise ValueError("mismatch layout")
    # The old stop becomes a branch used only on worker success.
    # This preserves the conditional branch range and the link register.
    code[0xb6b0]=branch(0xb6b0,SUCCESS)

    cursor[0]=0x15978
    label("queued_before")
    emit(li(21,1));b("depth_reset")
    if pc()!=0x15980:raise ValueError("before detach layout")

    cursor[0]=0x155c4
    label("queued_after")
    emit(li(20,2));b("depth_reset")
    if pc()!=0x155cc:raise ValueError("after detach layout")

    # The existing unconditional branch at 0x15ac4 skips this block.
    # Both direct tests use the same isolation, ID and timeout checks.
    cursor[0]=0x15ac8
    label("queued_sent")
    emit(cmpi(20,0));eq("queued_isolate")
    b("queued_before")
    label("queued_removed")
    emit(cmpi(20,0));ne("queued_after")
    b("direct_send")
    label("queued_isolate")
    emit(move(7,16));b("isolation_probe")
    label("queued_done")
    emit(cmpi(20,0));eq("rejoin_move")
    # Confirm zero a second time after the exact direct timeout.
    emit(li(20,4));b("depth_reset")
    if pc()!=0x15af8:raise ValueError("queued detach layout")
    label("depth_error");emit(0)
    code[0x9408]=0   # Retire 0.54 success.
    code[0x66ac]=0   # Retire 0.53 success.
    code[0x66a8]=0   # Retire 0.52 success.
    code[0x66a4]=0   # Retire 0.51 success.
    code[0x66a0]=0   # Retire 0.50 success.
    code[0x7cd0]=0   # Retire 0.49 success.
    code[0x7ccc]=0   # Retire 0.48 success.
    code[0x7cc8]=0   # Retire 0.47 success.
    code[0x7cc4]=0   # Retire 0.46 success.
    code[0x7ad0]=0   # Retire 0.45 success.
    code[0x7acc]=0   # Retired 0.44 stop
    code[0x7a84]=0   # Retired 0.41 stop

    cursor[0]=0x7ae8
    # Small bounded trap helpers. The child does not enter dyld or libc.
    label("send")
    emit(li(4,17),li(6,0),li(7,0),li(8,2000));b("mach")
    label("rpc")
    emit(li(4,275));b("input")
    label("receive")
    emit(li(4,258),li(5,0))
    label("input")
    emit(move(3,30),li(6,1024))
    label("mach")
    emit(li(9,0));sc(-31);emit(cmpi(3,0),0x4e800020)

    label("port")
    syscalls[pc()]=(-26,-28)
    emit(0x44000002,0x60000000,addi(10,3,1),d(10,0,10,1),0x4e800020)
    for name in ('identity','signal','endpoint','table','ports','set_port','fork',
                 'client1','client3','client4','client6',
                 'server1','server2','server3','server4','wait','timer','timeout','status','queue'):
        label(name);emit(0)
    if pc()>0x7b90:raise ValueError("aux overflow")
    # The internal routine table covers 137000 and 137001. Permit
    # only index 1. Keep the original table reads, stack restoration,
    # request validation and reply construction. No indirect calls.
    code[0x208c]=0x4c9e0020                 # bnelr cr7
    code[0x2090]=0x1d220018                 # mulli r9,r2,24
    code[0x93c4]=addi(1,1,80)
    code[0x2010]=branch(0x2010,0x2030,0x409e0000)  # bne cr7
    code[0x2058]=cmpi(2,0x1f44)
    code[0x205c]=branch(0x205c,0x2030,0x40820000)
    code[0x2060]=branch(0x2060,0x1f44,0x48000001)
    # The unused 137000 path has a hard stop at its original entry.
    # Reuse its interior for pre-fork setup only. r23 is the task name,
    # r16 the demand set and r17 the new receive right. The diagnostic
    # makes three sends to this right without registering a callback.
    cursor[0]=0xb6e0
    emit(0)
    label("idle_setup")
    emit(lw(16,18,0x2ab0))
    valid(16,"badset")
    for reg in (24,28,27,23):
        emit(cmp(16,reg));eq("badset")
    emit(sw(31,1,100),move(3,23),li(4,1),addi(5,1,100))
    call(ALLOCATE)
    emit(cmpi(3,0));ne("allocate")
    emit(lw(17,1,100));valid(17,"allocate")
    for reg in (16,24,28,27,23):
        emit(cmp(17,reg));eq("allocate")
    emit(move(3,23),move(4,17),move(5,16));call(MOVE)
    emit(cmpi(3,0));ne("move_error")
    emit(lis(14,REQUEST>>16));b("resume")
    if pc()!=0xb788:raise ValueError("setup overflow")
    # Within the handler only. Count a completed send or checked receive.
    label("advance")
    emit(addi(29,29,1));b("read_status")
    cursor[0]=0xb790
    for name in ("badset","allocate","move_error"):
        label(name);emit(0)
    for value,name in FAILURES:
        label(name);emit(0)
    if pc()>0xb7d4:raise ValueError("stop overflow")

    # Retain the original set query. Pass the exact set used
    # by MOVE, zero the array pointer and retain the -1 count sentinel.
    # Reserve 128 bytes starting at sp+128, clear of the attribute result,
    # the saved registers and the caller. Restore the frame on every exit.
    code[0xb828]=d(37,1,1,-FRAME)
    code[0xb978]=addi(1,1,FRAME)
    code[0xb818]=move(4,16)
    code[0xb82c]=li(0,-1)
    code[0xb830]=sw(0,1,60)
    code[0xb834]=sw(31,1,56)
    cursor[0]=0xb848
    def require_zero(reg,err):
        emit(cmpi(reg,0),li(0,err));ne(0xb978)
    require_zero(3,-36)
    emit(lw(9,1,60),cmpi(9,1),li(0,-37));ne(0xb978)
    emit(lw(9,1,56),li(0,-38),d(10,0,9,4096));lt(0xb978)
    emit(d(28,9,10,3));ne(0xb978)  # andi. r10,r9,3
    emit(lw(4,9,0),cmp(4,17));ne(0xb978)
    emit(li(29,0));b("read_status")
    # Decode private errors only after reaping the child. The handler
    # cannot send these values to the client as successful replies.
    label("query_failure")
    emit(lw(16,29,32))
    for value,name in FAILURES[:7]+FAILURES[-1:]:
        emit(cmpi(16,value));eq(name)
    b("more_failures")
    if pc()>0xb8d8:raise ValueError("member checks overflow")
    for a in range(pc(),0xb8dc,4):code[a]=0   # includes old bctrl
    cursor[0]=0xb8dc
    label("read_status")
    # Same PPC32 receive-status layout as the original b908 call.
    # Each iteration reloads the validated port, poisons mps_msgcount,
    # resets the in/out count and clears the message size before receive.
    emit(li(0,-1),sw(0,1,104),li(0,10),lw(2,30,0x23d4),
         li(5,2),addi(6,1,88),addi(7,1,64),sw(0,1,64),
         lw(3,2,0),sw(31,1,132),move(4,17))
    if pc()!=0xb908:raise ValueError("status call moved")
    call(ATTR)
    require_zero(3,-39)
    emit(lw(9,1,64),cmpi(9,10),li(0,-40));ne(0xb978)
    # r29 counts completed operations. Require depths 0, 1, 2, 1, 2, 1, 0.
    emit(lw(9,1,104),cmpi(29,0));eq("initial");b("after_first")
    label("release_array")
    # Exactly one validated PPC32 name. Release only this returned
    # array. For early errors leave all cleanup to task teardown.
    emit(lw(2,30,0x23d4),lw(4,1,56),li(5,4),lw(3,2,0))
    if pc()!=0xb948:raise ValueError("release call moved")
    call(RELEASE)
    require_zero(3,-42)
    emit(li(0,0));b(0xb978)
    label("initial")
    require_zero(9,-41)
    b("send_token")
    label("decide")
    emit(d(8,10,10,2));b("intermediate")
    if pc()!=0xb978:raise ValueError("epilogue overlap")

    cursor[0]=0xb7d8
    label("more_failures")
    for value,name in FAILURES[7:-1]:
        emit(cmpi(16,value));eq(name)
    b("server3")
    label("drained")
    require_zero(9,-47)
    b("release_array")
    if pc()!=0xb80c:raise ValueError("drain overflow")

    cursor[0]=0xa418
    label("after_first")
    emit(cmpi(29,6));b("phase_route")
    if pc()!=0xa420:raise ValueError("count overflow")

    # The two spare words after the failure table leave the prior
    # success PCs and the guard at 0xb7d4 intact.
    cursor[0]=0xb7cc
    label("parity")
    emit(d(28,29,10,1));b("decide")
    if pc()!=0xb7d4:raise ValueError("parity overflow")
    for a in range(0xb6e0,0xb80c,4):code.setdefault(a,0)

    # Phases 1 through 5 require 2 - (phase & 1) queued messages.
    cursor[0]=0x6660
    label("intermediate")
    emit(cmp(9,10),li(0,-44));ne(0xb978)
    emit(cmpi(29,1));eq("second");b("refill_check")
    if pc()!=0x6678:raise ValueError("fallback overlap")

    # Only reachable via the private handler. Preserve the 0x93f0
    # stop and skip the retired 0.54 marker at 0x9408.
    # Match IDs to their expected receive phases 2, 4 and 5.
    cursor[0]=0x93f4
    label("second")
    emit(li(10,TOKEN+2));b("send_prepared")
    label("refill_check")
    emit(cmpi(29,3));eq("send_token");b("receive_token")
    if pc()!=0x9408:raise ValueError("refill routing overflow")

    # Use the interior of the disabled 137000 stub. Keep its entry stopped.
    # These direct branches share the 0xb80c frame and saved LR.
    cursor[0]=0x1e94
    emit(0)
    label("send_token")
    # Phase 0 sends A. Phase 3 appends C behind the waiting B.
    emit(addi(10,29,TOKEN))
    label("send_prepared")
    # MAKE_SEND as the destination, no reply right, no body.
    emit(addi(3,1,128),li(4,20),sw(4,3,0),li(5,24),sw(5,3,4),
         sw(17,3,8),sw(31,3,12),sw(31,3,16),sw(10,3,20))
    call("send");emit(li(0,-43));ne("token_failure")
    b("advance")
    label("receive_token")
    # Bounded receive on the SET. Check the actual local member in the header.
    emit(sw(31,1,148))  # clear ID as well as size before each receive
    emit(addi(3,1,128),li(4,258),li(5,0),li(6,128),move(7,16),li(8,250))
    call("mach");emit(li(0,-45));ne("token_failure")
    emit(li(0,-46),addi(10,29,TOKEN-2))
    for offset,value in ((0,0x1100),(4,24),(8,0),(12,None),(20,"id")):
        emit(lw(3,1,128+offset),cmp(3,17) if value is None else (cmp(3,10) if value=="id" else cmpi(3,value)))
        ne("token_failure")
    b("advance")
    label("token_failure");b(0xb978)
    if pc()!=0x1f44:raise ValueError("token layout")
    for k,dest,op in fix:
        if isinstance(dest,str):dest=labels[dest]
        code[k]=branch(k,dest,op)
    # All edits stay inside the verified 0.36 copy.
    code[SUCCESS]=0
    code[0x7ab8]=branch(0x7ab8,0xb6b0,0x41820000)
    for a in list(range(START,END,4))+list(range(0x7ae4,0x7b90,4)):
        code.setdefault(a,0)
    return code,labels,syscalls
