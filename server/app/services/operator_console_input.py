# ============================================================================
# ROBLOXAI | BOUNDED NONBLOCKING OPERATOR CONSOLE INPUT
# File: server/app/services/operator_console_input.py
# Purpose: Poll trusted stdin without a daemon thread holding interpreter locks.
# Security: Input is data; exact current authorization services decide any grant.
# ============================================================================
import os
import select
import sys
import time


class ConsoleInputError(ValueError):
    pass


class OperatorConsoleInput:
    def __init__(self, stream=None):
        self.stream=stream or sys.stdin
        self.raw=bytearray()
        self.typed=''
        self.limit=65536
        self._windows_pipe = None
        if os.name=='nt':
            import ctypes
            from ctypes import wintypes
            import msvcrt
            try: fd=self.stream.fileno()
            except (OSError,ValueError): pass  # In-memory operator-input fixtures.
            else:
                kernel=ctypes.WinDLL('kernel32',use_last_error=True)
                kind=kernel.GetFileType
                kind.argtypes,kind.restype=[wintypes.HANDLE],wintypes.DWORD
                handle=msvcrt.get_osfhandle(fd)
                # Windows anonymous stdin pipes can report seekable() == True.
                # Kernel handle type must win, or readline() blocks indefinitely.
                if kind(handle)==3: self._windows_pipe=handle  # FILE_TYPE_PIPE

    def read_line(self, seconds=.1):
        """None means no complete line; EOF never becomes an approval.

        Windows console characters use msvcrt. Redirected Windows pipes use
        PeekNamedPipe before bounded os.read; POSIX descriptors use select.
        No background thread remains blocked in input() at interpreter exit.
        """
        if os.name=='nt' and self.stream.isatty():
            import msvcrt
            deadline=time.monotonic()+seconds
            while time.monotonic()<deadline:
                if not msvcrt.kbhit():
                    time.sleep(.01)
                    continue
                char=msvcrt.getwch()
                if char=='\x03': raise KeyboardInterrupt
                if char=='\x1a': raise EOFError
                if char in ('\x00','\xe0'):
                    # Consume an extended key suffix only when already ready.
                    if msvcrt.kbhit(): msvcrt.getwch()
                    continue
                if char in ('\r','\n'):
                    line,self.typed=self.typed,''
                    sys.stdout.write('\n');sys.stdout.flush()
                    return line
                if char=='\b':
                    if self.typed:
                        self.typed=self.typed[:-1]
                        sys.stdout.write('\b \b');sys.stdout.flush()
                    continue
                if char.isprintable():
                    self.typed+=char
                    if len(self.typed)>self.limit: raise ConsoleInputError('operator_line_limit')
                    sys.stdout.write(char);sys.stdout.flush()
            return None
        if self._windows_pipe is None and self.stream.seekable():
            line=self.stream.readline(self.limit+1)
            if line=='': raise EOFError
            if len(line)>self.limit: raise ConsoleInputError('operator_line_limit')
            return line.rstrip('\r\n')
        if b'\n' not in self.raw:
            fd=self.stream.fileno()
            if os.name=='nt':
                import ctypes
                from ctypes import wintypes
                import msvcrt
                kernel=ctypes.WinDLL('kernel32',use_last_error=True)
                peek=kernel.PeekNamedPipe
                peek.argtypes=[wintypes.HANDLE,wintypes.LPVOID,wintypes.DWORD,wintypes.LPVOID,
                               ctypes.POINTER(wintypes.DWORD),wintypes.LPVOID]
                peek.restype=wintypes.BOOL
                available=wintypes.DWORD()
                if not peek(msvcrt.get_osfhandle(fd),None,0,None,ctypes.byref(available),None):
                    if ctypes.get_last_error() in (109,232): raise EOFError
                    raise ConsoleInputError('operator_pipe_unavailable')
                if not available.value:
                    time.sleep(min(seconds,.1))
                    return None
                count=min(4096,available.value)
            else:
                if not select.select([fd],[],[],seconds)[0]: return None
                count=4096
            block=os.read(fd,count)
            if not block:
                if self.raw:
                    raise ConsoleInputError('unterminated_operator_line')
                raise EOFError
            self.raw.extend(block)
            if len(self.raw)>self.limit: raise ConsoleInputError('operator_line_limit')
        if b'\n' not in self.raw: return None
        line,_,rest=self.raw.partition(b'\n')
        self.raw=bytearray(rest)
        try: return line.rstrip(b'\r').decode('utf-8',errors='strict')
        except UnicodeError: raise ConsoleInputError('operator_input_utf8_required') from None
