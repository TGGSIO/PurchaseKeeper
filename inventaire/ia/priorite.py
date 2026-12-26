"""Basse priorité pendant une tâche d'IA.

Le gros du travail est fait par Ollama (un autre programme). Pendant une tâche lancée par l'appli,
ses processus passent en priorité « inférieure à la normale » : le PC reste fluide. Ils reviennent
en priorité normale à la fin. Le fil de l'appli qui attend la réponse est lui aussi en priorité basse.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt

NOMS_OLLAMA = ("ollama.exe", "ollama_llama_server.exe", "llama-server.exe")
SOUS_LA_NORMALE = 0x00004000          # BELOW_NORMAL_PRIORITY_CLASS
NORMALE = 0x00000020


class _Entree(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


def _noyau():
    noyau = ctypes.WinDLL("kernel32", use_last_error=True)
    noyau.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    noyau.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    noyau.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Entree)]
    noyau.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Entree)]
    noyau.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    noyau.OpenProcess.restype = ctypes.c_void_p
    noyau.SetPriorityClass.argtypes = [ctypes.c_void_p, wt.DWORD]
    noyau.CloseHandle.argtypes = [ctypes.c_void_p]
    return noyau


def processus_ollama() -> list[int]:
    """Numéros des processus d'Ollama qui tournent sur ce PC."""
    try:
        noyau = _noyau()
        cliche = noyau.CreateToolhelp32Snapshot(0x2, 0)          # TH32CS_SNAPPROCESS
        if not cliche or cliche == ctypes.c_void_p(-1).value:
            return []
        try:
            entree = _Entree()
            entree.dwSize = ctypes.sizeof(_Entree)
            trouves = []
            existe = noyau.Process32FirstW(cliche, ctypes.byref(entree))
            while existe:
                if entree.szExeFile.lower() in NOMS_OLLAMA:
                    trouves.append(int(entree.th32ProcessID))
                existe = noyau.Process32NextW(cliche, ctypes.byref(entree))
            return trouves
        finally:
            noyau.CloseHandle(cliche)
    except (AttributeError, OSError):
        return []


def regler_ollama(classe: int) -> int:
    """Change la priorité des processus d'Ollama. Renvoie le nombre de processus modifiés."""
    modifies = 0
    try:
        noyau = _noyau()
    except (AttributeError, OSError):
        return 0
    for pid in processus_ollama():
        poignee = noyau.OpenProcess(0x0200 | 0x1000, False, pid)   # SET_INFORMATION | QUERY_LIMITED_INFORMATION
        if not poignee:
            continue
        try:
            if noyau.SetPriorityClass(poignee, classe):
                modifies += 1
        finally:
            noyau.CloseHandle(poignee)
    return modifies


class BassePriorite:
    """`with BassePriorite(actif):` le temps d'une tâche d'IA."""

    def __init__(self, actif: bool = True):
        self.actif = actif

    def __enter__(self):
        if self.actif:
            regler_ollama(SOUS_LA_NORMALE)
            try:
                from PySide6.QtCore import QThread
                QThread.currentThread().setPriority(QThread.Priority.LowPriority)
            except Exception:  # noqa: BLE001 - hors de Qt (tests, processus séparé)
                pass
        return self

    def __exit__(self, *_):
        if self.actif:
            regler_ollama(NORMALE)
        return False
