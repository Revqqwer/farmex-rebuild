// resolve: 32-bit kernel32 API adreslerini yazar.
// LazyProc.Addr() GetProcAddress kullanir; boylece forwarder'lar da dogru
// cozulur (Windows 10+ kernel32 -> KernelBase yonlendirmeleri).
package main

import (
	"fmt"
	"os"
	"syscall"
)

var kernel32 = syscall.NewLazyDLL("kernel32.dll")

func main() {
	if err := kernel32.Load(); err != nil {
		fmt.Println("kernel32 yuklenemedi:", err)
		os.Exit(1)
	}
	names := []string{
		"OpenProcess", "VirtualAllocEx", "WriteProcessMemory",
		"CreateRemoteThread", "LoadLibraryA", "GetProcAddress",
		"CreateToolhelp32Snapshot", "Process32First", "Process32Next",
		"CloseHandle", "Sleep", "GetModuleHandleA", "CreateFileA", "WriteFile",
		"VirtualAlloc",
	}
	for _, nm := range names {
		p := kernel32.NewProc(nm)
		if err := p.Find(); err != nil {
			fmt.Printf("%s=HATA %v\n", nm, err)
			continue
		}
		fmt.Printf("%s=0x%x\n", nm, p.Addr())
	}
}
