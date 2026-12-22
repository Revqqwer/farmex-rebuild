// wtest: hedef surece harici bellek yazma denemesi (32-bit).
// Kullanim: wtest.exe <pid> [marker]
package main

import (
	"fmt"
	"os"
	"strconv"
	"syscall"
	"unsafe"
)

var (
	kernel32         = syscall.NewLazyDLL("kernel32.dll")
	procOpenProcess  = kernel32.NewProc("OpenProcess")
	procVirtualAlloc = kernel32.NewProc("VirtualAllocEx")
	procWriteProcess = kernel32.NewProc("WriteProcessMemory")
	procReadProcess  = kernel32.NewProc("ReadProcessMemory")
	procVirtualFree  = kernel32.NewProc("VirtualFreeEx")
	procCloseHandle  = kernel32.NewProc("CloseHandle")
)

func lastErr(err error) uintptr {
	if err == nil {
		return 0
	}
	if en, ok := err.(syscall.Errno); ok {
		return uintptr(en)
	}
	return 0
}

func main() {
	if len(os.Args) < 2 {
		fmt.Println("kullanim: wtest <pid>")
		os.Exit(2)
	}
	pid, err := strconv.Atoi(os.Args[1])
	if err != nil {
		fmt.Println("pid hatasi:", err)
		os.Exit(2)
	}
	marker := []byte("FARMEX-GO-INJECT-OK\x00")
	if len(os.Args) > 2 {
		marker = append([]byte(os.Args[2]), 0)
	}

	h, _, e := procOpenProcess.Call(0x1FFFFF, 0, uintptr(pid))
	if h == 0 {
		fmt.Printf("OpenProcess(pid=%d) BASARISIZ err=%d\n", pid, lastErr(e))
		os.Exit(1)
	}
	fmt.Printf("OpenProcess(pid=%d) TAMAM h=0x%x\n", pid, h)
	defer procCloseHandle.Call(h)

	addr, _, e := procVirtualAlloc.Call(h, 0, 0x1000, 0x3000, 0x40)
	if addr == 0 {
		fmt.Printf("VirtualAllocEx BASARISIZ err=%d\n", lastErr(e))
		os.Exit(1)
	}
	fmt.Printf("VirtualAllocEx TAMAM addr=0x%x\n", addr)

	var written uint32
	r, _, we := procWriteProcess.Call(h, addr, uintptr(unsafe.Pointer(&marker[0])),
		uintptr(len(marker)), uintptr(unsafe.Pointer(&written)))
	if r == 0 {
		fmt.Printf("WriteProcessMemory BASARISIZ err=%d\n", lastErr(we))
		os.Exit(1)
	}
	fmt.Printf("WriteProcessMemory TAMAM yazilan=%d\n", written)

	buf := make([]byte, len(marker))
	var read uint32
	r, _, re := procReadProcess.Call(h, addr, uintptr(unsafe.Pointer(&buf[0])),
		uintptr(len(buf)), uintptr(unsafe.Pointer(&read)))
	if r == 0 {
		fmt.Printf("ReadProcessMemory BASARISIZ err=%d\n", lastErr(re))
	} else {
		fmt.Printf("ReadProcessMemory TAMAM okunan=%q\n", string(buf[:read]))
	}
	procVirtualFree.Call(h, addr, 0, 0x8000)
	fmt.Println("SONUC: HARICI YAZMA MUMKIN")
}
