# ============================================================================
# ROBLOXAI | OWNED WINDOWS TEST PROCESS
# File: server/app/services/owned_windows_process.py
# Purpose: Assign a newly created suspended process to a private bounded job.
# Security: No attach/kill-by-PID API, shell, breakaway or uncontained fallback.
# ============================================================================
from dataclasses import dataclass
import ctypes
from ctypes import wintypes as w
import math
import os
from pathlib import Path
import subprocess
from threading import RLock
import time


class OwnedProcessError(RuntimeError):
    """Stable errors omit command lines, private paths and environment data."""


@dataclass(frozen=True)
class ProcessLimits:
    memory_bytes: int = 4 * 1024**3
    processes: int = 16
    cpu_seconds: int = 120

    def __post_init__(self):
        for key, low, high in (("memory_bytes",32*1024**2,8*1024**3),
                               ("processes",1,32),("cpu_seconds",1,600)):
            if type(getattr(self,key)) is not int or not low <= getattr(self,key) <= high:
                raise OwnedProcessError("bounded_process_limits_required")


class _StartupInfo(ctypes.Structure):
    _fields_ = [("cb",w.DWORD),("lpReserved",w.LPWSTR),("lpDesktop",w.LPWSTR),
        ("lpTitle",w.LPWSTR),("dwX",w.DWORD),("dwY",w.DWORD),("dwXSize",w.DWORD),
        ("dwYSize",w.DWORD),("dwXCountChars",w.DWORD),("dwYCountChars",w.DWORD),
        ("dwFillAttribute",w.DWORD),("dwFlags",w.DWORD),("wShowWindow",w.WORD),
        ("cbReserved2",w.WORD),("lpReserved2",ctypes.POINTER(ctypes.c_ubyte)),
        ("hStdInput",w.HANDLE),("hStdOutput",w.HANDLE),("hStdError",w.HANDLE)]


class _ProcessInfo(ctypes.Structure):
    _fields_ = [("hProcess",w.HANDLE),("hThread",w.HANDLE),("dwProcessId",w.DWORD),("dwThreadId",w.DWORD)]


class _BasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit",ctypes.c_int64),("PerJobUserTimeLimit",ctypes.c_int64),
        ("LimitFlags",w.DWORD),("MinimumWorkingSetSize",ctypes.c_size_t),
        ("MaximumWorkingSetSize",ctypes.c_size_t),("ActiveProcessLimit",w.DWORD),
        ("Affinity",ctypes.c_size_t),("PriorityClass",w.DWORD),("SchedulingClass",w.DWORD)]


class _IoCounters(ctypes.Structure):
    _fields_ = [(key,ctypes.c_uint64) for key in ("ReadOperationCount","WriteOperationCount",
        "OtherOperationCount","ReadTransferCount","WriteTransferCount","OtherTransferCount")]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("BasicLimitInformation",_BasicLimits),("IoInfo",_IoCounters),
        ("ProcessMemoryLimit",ctypes.c_size_t),("JobMemoryLimit",ctypes.c_size_t),
        ("PeakProcessMemoryUsed",ctypes.c_size_t),("PeakJobMemoryUsed",ctypes.c_size_t)]


class _ProcessIds(ctypes.Structure):
    _fields_ = [("NumberOfAssignedProcesses",w.DWORD),("NumberOfProcessIdsInList",w.DWORD),
                ("ProcessIdList",ctypes.c_size_t*64)]


class _Kernel:
    """Only process/job kernel APIs; no window, input or desktop automation."""
    def __init__(self):
        self.api = ctypes.WinDLL("kernel32",use_last_error=True)
        signatures = {
            "CreateJobObjectW": ([ctypes.c_void_p,w.LPCWSTR],w.HANDLE),
            "SetInformationJobObject": ([w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD],w.BOOL),
            "QueryInformationJobObject": ([w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD,ctypes.c_void_p],w.BOOL),
            "CreateProcessW": ([w.LPCWSTR,w.LPWSTR,ctypes.c_void_p,ctypes.c_void_p,w.BOOL,w.DWORD,
                ctypes.c_void_p,w.LPCWSTR,ctypes.POINTER(_StartupInfo),ctypes.POINTER(_ProcessInfo)],w.BOOL),
            "AssignProcessToJobObject": ([w.HANDLE,w.HANDLE],w.BOOL),
            "ResumeThread": ([w.HANDLE],w.DWORD),
            "TerminateProcess": ([w.HANDLE,w.UINT],w.BOOL),
            "TerminateJobObject": ([w.HANDLE,w.UINT],w.BOOL),
            "WaitForSingleObject": ([w.HANDLE,w.DWORD],w.DWORD),
            "GetExitCodeProcess": ([w.HANDLE,ctypes.POINTER(w.DWORD)],w.BOOL),
            "CloseHandle": ([w.HANDLE],w.BOOL),
        }
        for name,(args,result) in signatures.items():
            function=getattr(self.api,name)
            function.argtypes,function.restype=args,result


def _checked_path(value, *, directory=False):
    path=Path(value).absolute()
    if not (path.is_dir() if directory else path.is_file()):
        raise OwnedProcessError("existing_process_path_required")
    for part in (path,*path.parents):
        if part.is_symlink() or getattr(part.lstat(),"st_file_attributes",0)&0x400:
            raise OwnedProcessError("linked_process_path_refused")
    return path


class OwnedWindowsProcess:
    """One explicitly started process tree, owned by kernel handles.

    Configure kill-on-last-handle-close, CPU, memory and descendant limits
    before creating anything. Create suspended, assign before resuming, hide
    the initial window and inherit no handles. A failed assignment terminates
    only that still-suspended newly created process. Existing user processes
    cannot be attached, selected or terminated through this interface.

    This is containment/lifecycle enforcement, not an OS security sandbox.
    The trusted Studio adapter must select the executable/bootstrap and keep
    model code at ordinary game-script privileges in a disposable DataModel.
    """
    def __init__(self, executable, arguments=(), *, directory, limits=ProcessLimits()):
        if os.name != "nt":
            raise OwnedProcessError("windows_owned_worker_required")
        if type(limits) is not ProcessLimits or type(arguments) is not tuple or len(arguments)>40:
            raise OwnedProcessError("trusted_process_configuration_required")
        if any(type(arg) is not str or "\0" in arg or len(arg)>16000 for arg in arguments):
            raise OwnedProcessError("bounded_process_arguments_required")
        self._executable=_checked_path(executable)
        if self._executable.suffix.lower() != ".exe":
            raise OwnedProcessError("explicit_executable_required")
        self._directory=_checked_path(directory,directory=True)
        self._command=subprocess.list2cmdline([str(self._executable),*arguments])
        if len(self._command)>30000:
            raise OwnedProcessError("process_command_length_limit")
        self._limits=limits
        self._kernel,self._job,self._process=None,None,None
        self._lock,self._started,self._closed=RLock(),False,False
        self._process_id=None
        self._assigned=False
        self.cleanup_confirmed=False
        self.termination_requested=False

    def __repr__(self):
        return "OwnedWindowsProcess(<private created process; no attach API>)"

    @property
    def limits(self):
        return self._limits

    @property
    def process_id(self):
        return self._process_id

    def _error(self,code):
        raise OwnedProcessError(code+"_winerror_"+str(ctypes.get_last_error()))

    def start(self):
        with self._lock:
            if self._started or self._closed:
                raise OwnedProcessError("process_owner_already_used")
            self._started=True
            self._kernel=_Kernel()
            api=self._kernel.api
            self._job=api.CreateJobObjectW(None,None)
            if not self._job:
                self._error("job_creation_failed")
            info=_ExtendedLimits()
            # No BREAKAWAY_OK/SILENT_BREAKAWAY_OK or inheritable job handle.
            info.BasicLimitInformation.LimitFlags=0x2000|0x400|0x200|0x8|0x4
            info.BasicLimitInformation.ActiveProcessLimit=self.limits.processes
            info.BasicLimitInformation.PerJobUserTimeLimit=self.limits.cpu_seconds*10_000_000
            info.JobMemoryLimit=self.limits.memory_bytes
            child=_ProcessInfo()
            try:
                if not api.SetInformationJobObject(self._job,9,ctypes.byref(info),ctypes.sizeof(info)):
                    self._error("job_limits_failed")
                startup=_StartupInfo()
                startup.cb=ctypes.sizeof(startup)
                startup.dwFlags,startup.wShowWindow=1,0  # STARTF_USESHOWWINDOW / SW_HIDE
                command=ctypes.create_unicode_buffer(self._command)
                if not api.CreateProcessW(str(self._executable),command,None,None,False,
                        0x4|0x08000000,None,str(self._directory),ctypes.byref(startup),ctypes.byref(child)):
                    self._error("suspended_process_creation_failed")
                self._process,self._process_id=child.hProcess,int(child.dwProcessId)
                if not api.AssignProcessToJobObject(self._job,self._process):
                    self._error("suspended_process_assignment_failed")
                self._assigned=True
                if api.ResumeThread(child.hThread)==0xffffffff:
                    self._error("owned_process_resume_failed")
                return self
            except BaseException:
                # This handle came only from our own CreateProcessW call;
                # failure never falls back to starting outside the job.
                if child.hProcess:
                    api.TerminateProcess(child.hProcess,125)
                    api.WaitForSingleObject(child.hProcess,5000)
                self.close()
                raise
            finally:
                if child.hThread:
                    api.CloseHandle(child.hThread)

    def poll(self):
        with self._lock:
            if not self._process or self._closed:
                raise OwnedProcessError("live_process_owner_required")
            state=self._kernel.api.WaitForSingleObject(self._process,0)
            if state==258:
                return None
            if state!=0:
                self._error("process_wait_failed")
            code=w.DWORD()
            if not self._kernel.api.GetExitCodeProcess(self._process,ctypes.byref(code)):
                self._error("process_exit_status_failed")
            return int(code.value)

    def process_ids(self):
        with self._lock:
            if not self._job or self._closed:
                raise OwnedProcessError("live_job_owner_required")
            ids=_ProcessIds()
            if not self._kernel.api.QueryInformationJobObject(self._job,3,ctypes.byref(ids),ctypes.sizeof(ids),None):
                self._error("job_process_query_failed")
            if ids.NumberOfAssignedProcesses>64 or ids.NumberOfProcessIdsInList>64:
                raise OwnedProcessError("job_process_query_limit")
            return tuple(int(ids.ProcessIdList[i]) for i in range(ids.NumberOfProcessIdsInList))

    def close(self):
        with self._lock:
            if self._closed:
                return
            if not self._job:
                self._closed=True
                self.cleanup_confirmed=True
                return
            api=self._kernel.api
            self.termination_requested=True
            try:
                # TerminateJobObject covers descendants even when the original
                # executable has already exited. Parent death also closes this
                # noninherited handle, activating the kernel kill-on-close.
                api.TerminateJobObject(self._job,125)
                deadline=time.monotonic()+5
                while time.monotonic()<deadline:
                    if not self.process_ids() and (not self._process or self._assigned
                            or api.WaitForSingleObject(self._process,0)==0):
                        self.cleanup_confirmed=True
                        break
                    time.sleep(.01)
            finally:
                api.CloseHandle(self._job)
                self._job=None
                if self._process:
                    api.WaitForSingleObject(self._process,1000)
                    api.CloseHandle(self._process)
                    self._process=None
                self._closed=True

    def wait(self, *, seconds, cancelled=lambda:False):
        """Bounded wall wait; cancellation closes only our owned tree."""
        if type(seconds) not in (int,float) or not math.isfinite(seconds) or not 0<seconds<=600 or not callable(cancelled):
            raise OwnedProcessError("bounded_process_wait_required")
        deadline=time.monotonic()+seconds
        try:
            while True:
                if cancelled():
                    self.close()
                    return "cancelled",None
                code=self.poll()
                if code is not None:
                    return "exited",code
                if time.monotonic()>=deadline:
                    self.close()
                    return "timeout",None
                time.sleep(.025)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self.start()

    def __exit__(self,*_):
        self.close()
