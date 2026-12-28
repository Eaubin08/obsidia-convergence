"""Win32 diagnostic on disposable files only. No account/service/active ACL changes.
Restricted token and DACL comparison do not prove process or service confinement.
"""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path


def run_probe(root, observe):
    if os.name!='nt':raise RuntimeError('WINDOWS_REQUIRED')
    root=Path(root);root.mkdir(exist_ok=False)
    allowed=root/'allowed.txt';denied=root/'denied.txt'
    allowed.write_bytes(b'old');denied.write_bytes(b'old')
    a=C.WinDLL('advapi32',use_last_error=True);k=C.WinDLL('kernel32',use_last_error=True)
    def bind(dll,name,restype,*args):
        fn=getattr(dll,name);fn.restype=restype;fn.argtypes=list(args);return fn
    H=W.HANDLE;D=W.DWORD;P=W.LPVOID;B=W.BOOL
    getproc=bind(k,'GetCurrentProcess',H)
    close=bind(k,'CloseHandle',B,H)
    free=bind(k,'LocalFree',P,P)
    open_token=bind(a,'OpenProcessToken',B,H,D,C.POINTER(H))
    token_info=bind(a,'GetTokenInformation',B,H,C.c_int,P,D,C.POINTER(D))
    sidstr=bind(a,'ConvertSidToStringSidW',B,P,C.POINTER(P))
    to_sid=bind(a,'ConvertStringSidToSidW',B,W.LPCWSTR,C.POINTER(P))
    to_sd=bind(a,'ConvertStringSecurityDescriptorToSecurityDescriptorW',B,W.LPCWSTR,D,C.POINTER(P),C.POINTER(D))
    get_dacl=bind(a,'GetSecurityDescriptorDacl',B,P,C.POINTER(B),C.POINTER(P),C.POINTER(B))
    set_dacl=bind(a,'SetNamedSecurityInfoW',D,W.LPWSTR,C.c_int,D,P,P,P,P)
    is_restricted=bind(a,'IsTokenRestricted',B,H)
    class SIDATTR(C.Structure):_fields_=[('Sid',P),('Attributes',D)]
    create_restricted=bind(a,'CreateRestrictedToken',B,H,D,D,C.POINTER(SIDATTR),D,P,D,C.POINTER(SIDATTR),C.POINTER(H))
    impersonate=bind(a,'ImpersonateLoggedOnUser',B,H)
    revert=bind(a,'RevertToSelf',B)
    open_file=bind(k,'CreateFileW',H,W.LPCWSTR,D,D,P,D,D,H)
    write_file=bind(k,'WriteFile',B,H,P,D,C.POINTER(D),P)
    INVALID=C.c_void_p(-1).value
    def ok(value):
        if not value:raise C.WinError(C.get_last_error())
    def handle(path,mask):
        h=open_file(str(path),mask,7,None,3,0x80,None)
        if h==INVALID or h is None:return None,C.get_last_error()
        return h,0
    def set_disposable_dacl(path,include_restricted):
        # Protected DACL: full access to current user and SYSTEM; write/read
        # access to the restricting SID only on the allowed file.
        sddl=f'D:P(A;;FA;;;{user_sid})(A;;FA;;;SY)'+('(A;;0x0012019f;;;RC)' if include_restricted else '')
        sd=P();ok(to_sd(sddl,1,C.byref(sd),None))
        try:
            present=B();defaulted=B();dacl=P()
            ok(get_dacl(sd,C.byref(present),C.byref(dacl),C.byref(defaulted)))
            assert present.value and dacl.value
            rc_set=set_dacl(str(path),1,0x80000004,None,None,dacl,None)
            if rc_set:raise C.WinError(rc_set)
        finally:free(sd)
    token=H();restricted=H();rc=P();user_string=P()
    ok(open_token(getproc(),0x000A,C.byref(token))) # QUERY | DUPLICATE
    try:
        needed=D();token_info(token,1,None,0,C.byref(needed))
        if not needed.value:raise C.WinError(C.get_last_error())
        buf=C.create_string_buffer(needed.value);ok(token_info(token,1,buf,needed.value,C.byref(needed)))
        user=C.cast(buf,C.POINTER(SIDATTR)).contents
        ok(sidstr(user.Sid,C.byref(user_string)));user_sid=C.wstring_at(user_string)
        set_disposable_dacl(allowed,True);set_disposable_dacl(denied,False)
        # Compare actual handle opens with native AccessCheck, including masks
        # above 0xffff, previously truncated. Handle opens never modify data.
        rights=observe(allowed)
        assert rights['status']=='OBSERVED_EFFECTIVE_RIGHTS_CURRENT_PROCESS_TOKEN',rights
        names={'write_data_or_add_file':0x2,'delete_object':0x10000,'read_control':0x20000,'write_dac':0x40000,'write_owner':0x80000}
        comparison={}
        for name,mask in names.items():
            h,err=handle(allowed,mask)
            if h is not None:ok(close(h))
            comparison[name]=h is not None
            assert rights['effective_rights'][name]==comparison[name],(name,rights,err)
        assert comparison['write_dac'] and comparison['delete_object'],comparison
        # Create a separate restricting SID set. WRITE_RESTRICTED limits
        # the additional SID check to write access. No elevation requested.
        ok(to_sid('S-1-5-12',C.byref(rc)))
        attrs=SIDATTR(rc,0)
        ok(create_restricted(token,0x1|0x8,0,None,0,None,1,C.byref(attrs),C.byref(restricted)))
        assert is_restricted(restricted),"TOKEN_NOT_RESTRICTED"
        ok(impersonate(restricted))
        try:
            h,err=handle(allowed,0x2)
            if h is None:raise C.WinError(err)
            try:
                n=D();data=C.create_string_buffer(b'NEW');ok(write_file(h,data,3,C.byref(n),None));assert n.value==3
            finally:ok(close(h))
            h,err=handle(denied,0x2)
            if h is not None:
                close(h);raise AssertionError('RESTRICTED_TOKEN_FORBIDDEN_WRITE_HANDLE_OPENED')
            assert err==5,err
        finally:ok(revert())
        assert allowed.read_bytes()==b'NEW' and denied.read_bytes()==b'old'
        return {'ACL_DWORD_HANDLE_COMPARISON':comparison,'RESTRICTED_TOKEN_ALLOWED_FILE_WRITE':True,'RESTRICTED_TOKEN_FORBIDDEN_FILE_WRITE_DENIED':True,'scope':'TWO_DISPOSABLE_FILES_ONLY','os_writer_confinement_proven':False,'independent_attestation':False}
    finally:
        if user_string.value:free(user_string)
        if rc.value:free(rc)
        if restricted.value:close(restricted)
        if token.value:close(token)
