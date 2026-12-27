"""Access to the running game's memory (Windows only, no extra packages)."""
import ctypes
import sys
from typing import Protocol


class MemoryError32(Exception):
    """The process is gone or an address is not readable."""


class Backend(Protocol):
    base: int

    def read(self, address: int, size: int) -> bytes: ...
    def write(self, address: int, data: bytes) -> None: ...
    def write_code(self, address: int, data: bytes) -> None: ...
    def alloc(self, size: int) -> int: ...
    def close(self) -> None: ...


class WindowsProcess:
    """Opens a 32-bit process by its file name."""

    def __init__(self, exe_part: str):
        if sys.platform != "win32":
            raise MemoryError32("The client only works on Windows.")
        from ctypes import wintypes as w

        class ProcessEntry(ctypes.Structure):
            _fields_ = [("dwSize", w.DWORD), ("cntUsage", w.DWORD), ("th32ProcessID", w.DWORD),
                        ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", w.DWORD), ("cntThreads", w.DWORD),
                        ("th32ParentProcessID", w.DWORD), ("pcPriClassBase", w.LONG), ("dwFlags", w.DWORD),
                        ("szExeFile", w.WCHAR * 260)]

        class ModuleEntry(ctypes.Structure):
            _fields_ = [("dwSize", w.DWORD), ("th32ModuleID", w.DWORD), ("th32ProcessID", w.DWORD),
                        ("GlblcntUsage", w.DWORD), ("ProccntUsage", w.DWORD), ("modBaseAddr", ctypes.c_void_p),
                        ("modBaseSize", w.DWORD), ("hModule", w.HMODULE), ("szModule", w.WCHAR * 256),
                        ("szExePath", w.WCHAR * 260)]

        k = self._k = ctypes.WinDLL("kernel32", use_last_error=True)
        self._nt = ctypes.WinDLL("ntdll")
        k.CreateToolhelp32Snapshot.restype = w.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]
        for func, entry in ((k.Process32FirstW, ProcessEntry), (k.Process32NextW, ProcessEntry),
                            (k.Module32FirstW, ModuleEntry), (k.Module32NextW, ModuleEntry)):
            func.argtypes = [w.HANDLE, ctypes.POINTER(entry)]
            func.restype = w.BOOL
        k.OpenProcess.restype = w.HANDLE
        k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        k.CloseHandle.argtypes = [w.HANDLE]
        k.ReadProcessMemory.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                        ctypes.POINTER(ctypes.c_size_t)]
        k.WriteProcessMemory.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                         ctypes.POINTER(ctypes.c_size_t)]
        k.VirtualAllocEx.restype = ctypes.c_void_p
        k.VirtualAllocEx.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_size_t, w.DWORD, w.DWORD]
        k.VirtualProtectEx.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_size_t, w.DWORD, ctypes.POINTER(w.DWORD)]
        k.FlushInstructionCache.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_size_t]
        self._nt.NtSuspendProcess.argtypes = [w.HANDLE]
        self._nt.NtResumeProcess.argtypes = [w.HANDLE]
        self._dword = w.DWORD
        invalid = ctypes.c_void_p(-1).value

        def entries(flags, pid, first, following, kind):
            snapshot = k.CreateToolhelp32Snapshot(flags, pid)
            if snapshot in (None, invalid):
                return
            try:
                entry = kind()
                entry.dwSize = ctypes.sizeof(kind)
                ok = first(snapshot, ctypes.byref(entry))
                while ok:
                    yield entry
                    ok = following(snapshot, ctypes.byref(entry))
            finally:
                k.CloseHandle(snapshot)

        pid = name = None
        for process in entries(0x2, 0, k.Process32FirstW, k.Process32NextW, ProcessEntry):
            if exe_part in process.szExeFile.lower() and process.szExeFile.lower().endswith(".exe"):
                pid, name = process.th32ProcessID, process.szExeFile.lower()
                break
        if pid is None:
            raise MemoryError32("The game is not running.")
        self.base = 0
        for module in entries(0x8 | 0x10, pid, k.Module32FirstW, k.Module32NextW, ModuleEntry):
            if module.szModule.lower() == name:
                self.base = module.modBaseAddr
                break
        # query, vm operation / read / write, suspend
        self._h = k.OpenProcess(0x0400 | 0x0008 | 0x0010 | 0x0020 | 0x0800, False, pid)
        if not self._h or not self.base:
            self.close()
            raise MemoryError32("No access to the game. If it runs as administrator, run Archipelago the same way.")

    def read(self, address: int, size: int) -> bytes:
        buffer = ctypes.create_string_buffer(size)
        done = ctypes.c_size_t()
        if not self._k.ReadProcessMemory(self._h, address, buffer, size, ctypes.byref(done)) or done.value != size:
            raise MemoryError32(f"Cannot read {address:#x}")
        return buffer.raw

    def write(self, address: int, data: bytes) -> None:
        done = ctypes.c_size_t()
        if not self._k.WriteProcessMemory(self._h, address, data, len(data), ctypes.byref(done)) \
                or done.value != len(data):
            raise MemoryError32(f"Cannot write {address:#x}")

    def write_code(self, address: int, data: bytes) -> None:
        old = self._dword()
        self._nt.NtSuspendProcess(self._h)
        try:
            if not self._k.VirtualProtectEx(self._h, address, len(data), 0x40, ctypes.byref(old)):
                raise MemoryError32(f"Cannot unprotect {address:#x}")
            self.write(address, data)
            self._k.VirtualProtectEx(self._h, address, len(data), old.value, ctypes.byref(old))
            self._k.FlushInstructionCache(self._h, address, len(data))
        finally:
            self._nt.NtResumeProcess(self._h)

    def alloc(self, size: int) -> int:
        address = self._k.VirtualAllocEx(self._h, None, size, 0x3000, 0x40)
        if not address:
            raise MemoryError32("Cannot allocate memory in the game.")
        return address

    def close(self) -> None:
        if getattr(self, "_h", None):
            self._k.CloseHandle(self._h)
            self._h = None
