// kolaunch: KO'yu kendimiz baslatip (atas = biz) koruma/bilet kontrolunu
// olcer. Go 32-bit.
package main

import (
	"fmt"
	"os"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

var (
	kernel32 = syscall.NewLazyDLL("kernel32.dll")
	user32   = syscall.NewLazyDLL("user32.dll")

	procCreateProcessW = kernel32.NewProc("CreateProcessW")
	procVirtualAllocEx = kernel32.NewProc("VirtualAllocEx")
	procWriteProcess   = kernel32.NewProc("WriteProcessMemory")
	procOpenProcess    = kernel32.NewProc("OpenProcess")
	procTerminate      = kernel32.NewProc("TerminateProcess")
	procCloseHandle    = kernel32.NewProc("CloseHandle")
	procEnumWindows    = user32.NewProc("EnumWindows")
	procGetWindowText  = user32.NewProc("GetWindowTextW")
	procGetClassName   = user32.NewProc("GetClassNameW")
	procGetWindowThread = user32.NewProc("GetWindowThreadProcessId")
)

type STARTUPINFO struct {
	Cb              uint32
	lpReserved      *uint16
	lpDesktop       *uint16
	lpTitle         *uint16
	DwX, DwY       uint32
	DwXSize, DwYSize uint32
	DwXCountChars   uint32
	DwYCountChars   uint32
	DwFillAttribute uint32
	DwFlags         uint32
	WShowWindow     uint16
	CbReserved2     uint16
	lpReserved2     *byte
	HStdInput       uintptr
	HStdOutput      uintptr
	HStdError       uintptr
}

type PROCESS_INFORMATION struct {
	Process       uintptr
	Thread        uintptr
	ProcessId     uint32
	ThreadId      uint32
}

func utf16(s string) *uint16 {
	return syscall.StringToUTF16Ptr(s)
}

func main() {
	exe := `C:\NTTGame\KnightOnlineEn\KnightOnLine.exe`
	if len(os.Args) > 1 {
		exe = os.Args[1]
	}
	dir := `C:\NTTGame\KnightOnlineEn`

	si := new(STARTUPINFO)
	si.Cb = uint32(unsafe.Sizeof(*si))
	pi := new(PROCESS_INFORMATION)
	cmd := utf16(`"` + exe + `"`)

	flags := uint32(0x4) // CREATE_SUSPENDED
	fmt.Println("KO baslatiliyor (CREATE_SUSPENDED)...")
	r, _, _ := procCreateProcessW.Call(
		uintptr(unsafe.Pointer(utf16(exe))),
		uintptr(unsafe.Pointer(cmd)),
		0, 0, 0, uintptr(flags), 0,
		uintptr(unsafe.Pointer(utf16(dir))),
		uintptr(unsafe.Pointer(si)),
		uintptr(unsafe.Pointer(pi)))
	if r == 0 {
		fmt.Println("CreateProcess basarisiz")
		os.Exit(1)
	}
	pid := pi.ProcessId
	fmt.Printf("KO pid=%d\n", pid)

	// 1) koruma testi: askidaki surece yazma
	h, _, _ := procOpenProcess.Call(0x1FFFFF, 0, uintptr(pid))
	if h != 0 {
		addr, _, _ := procVirtualAllocEx.Call(h, 0, 0x1000, 0x3000, 0x40)
		if addr != 0 {
			marker := []byte("FARMEX-KOLAUNCH-OK\x00")
			var written uint32
			procWriteProcess.Call(h, addr,
				uintptr(unsafe.Pointer(&marker[0])), uintptr(len(marker)),
				uintptr(unsafe.Pointer(&written)))
			fmt.Printf("KORUMA TESTI: yazma BASARILI (addr=0x%x)\n", addr)
		} else {
			fmt.Println("KORUMA TESTI: VirtualAllocEx REDDEDILDI")
		}
		procCloseHandle.Call(h)
	} else {
		fmt.Println("OpenProcess basarisiz")
	}

	// 2) bilet testi: sureci devam ettir, NullParam diyalogu var mi bak
	procTerminate.Call(pi.Process, 0)
	fmt.Println("---")

	// yeniden baslat: normal (suspend'siz) ve 25 sn pencereleri izle
	si2 := new(STARTUPINFO)
	si2.Cb = uint32(unsafe.Sizeof(*si2))
	pi2 := new(PROCESS_INFORMATION)
	r, _, _ = procCreateProcessW.Call(
		uintptr(unsafe.Pointer(utf16(exe))),
		uintptr(unsafe.Pointer(cmd)),
		0, 0, 0, 0, 0,
		uintptr(unsafe.Pointer(utf16(dir))),
		uintptr(unsafe.Pointer(si2)),
		uintptr(unsafe.Pointer(pi2)))
	if r == 0 {
		fmt.Println("CreateProcess(2) basarisiz")
		return
	}
	pid2 := pi2.ProcessId
	fmt.Printf("KO pid=%d (normal baslatildi), 25 sn pencereler izleniyor...\n", pid2)
	for i := 0; i < 25; i++ {
		time.Sleep(time.Second)
		texts := enumerate(pid2)
		for _, t := range texts {
			if strings.Contains(strings.ToLower(t), "nullparam") ||
				strings.Contains(strings.ToLower(t), "please execute") {
				fmt.Printf("  t+%2ds BILET HATASI: %q\n", i+1, t)
			}
		}
		if len(texts) > 0 && i > 5 {
			fmt.Printf("  t+%2ds pencereler: %v\n", i+1, texts)
			break
		}
	}
	procTerminate.Call(pi2.Process, 0)
}

type enumCtx struct {
	pid   uint32
	texts []string
}

func enumerate(pid uint32) []string {
	ctx := &enumCtx{pid: pid}
	cb := syscall.NewCallback(func(hwnd uintptr, lparam uintptr) uintptr {
		var wpid uint32
		procGetWindowThread.Call(hwnd, uintptr(unsafe.Pointer(&wpid)))
		if wpid == pid {
			buf := make([]uint16, 512)
			procGetWindowText.Call(hwnd, uintptr(unsafe.Pointer(&buf[0])), 512)
			t := syscall.UTF16ToString(buf)
			if t != "" {
				ctx.texts = append(ctx.texts, t)
			}
			// child kontroller
			var childTexts []string
			enumChild := syscall.NewCallback(func(ch uintptr, l uintptr) uintptr {
				cbuf := make([]uint16, 512)
				procGetWindowText.Call(ch, uintptr(unsafe.Pointer(&cbuf[0])), 512)
				if ct := syscall.UTF16ToString(cbuf); ct != "" {
					childTexts = append(childTexts, ct)
				}
				return 1
			})
			user32.NewProc("EnumChildWindows").Call(hwnd,
				uintptr(unsafe.Pointer(enumChild)), 0)
			ctx.texts = append(ctx.texts, childTexts...)
		}
		return 1
	})
	procEnumWindows.Call(uintptr(unsafe.Pointer(cb)), 0)
	return ctx.texts
}
