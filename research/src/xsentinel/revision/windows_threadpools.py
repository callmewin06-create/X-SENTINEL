"""Process-local Unicode path fix for threadpoolctl3.7 Windows snapshots.

The snapshot may contain an ANSI-mangled DLL path; resolve its existing module
handle with GetModuleFileNameW instead. Never changes installed dependencies.
"""
import ctypes
import os
import sys


def configure():
    if sys.platform!='win32':return
    from threadpoolctl import ThreadpoolController
    original=ThreadpoolController._snapshot_loaded_modules
    if getattr(original,'_xsentinel_unicode',False):return
    def snapshot(self,kernel):
        modules=original(self,kernel)
        psapi=self._get_windll('Psapi');buffer=ctypes.create_unicode_buffer(32768)
        fixed=[]
        for handle,path in modules:
            if path and not os.path.exists(path):
                path=self._resolve_module_filepath(psapi,kernel,kernel.GetCurrentProcess(),handle,32768,buffer)
            if path and not os.path.exists(path):raise OSError('Cannot resolve loaded DLL Unicode path')
            fixed.append((handle,path))
        return fixed
    snapshot._xsentinel_unicode=True
    ThreadpoolController._snapshot_loaded_modules=snapshot
