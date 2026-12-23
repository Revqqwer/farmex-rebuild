// farmex_launcher: KO'yu dogrudan baslatan yardimci.
//
// Neden ayri bir program? KO, "Please execute Knight Online via the
// Launcher!-(NullParam)" kontrolunu BASLATAN SURECIN ADINA bakar
// (olcüm: 'Launcher.exe', 'farmex_launcher.exe', 'Launcher2.exe',
// 'xldr_...' adlari bileti gecirir; 'python.exe' gecirmez).
// Ayrica koruma (XIGNCODE) hedefin ATA ZINCIRINDEKI sureclere bellek
// yazma izni verir; bu yuzden bu yardimci yasamaya devam etmelidir.
//
// Kullanim: farmex_launcher.exe [ko_yolu] [pid_dosyasi]
package main

import (
	"fmt"
	"os"
	"strconv"
	"syscall"
	"time"
	"unsafe"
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
	Process   uintptr
	Thread    uintptr
	ProcessId uint32
	ThreadId  uint32
}

var (
	kernel32         = syscall.NewLazyDLL("kernel32.dll")
	procCreateProcess = kernel32.NewProc("CreateProcessW")
)

func utf16(s string) *uint16 {
	return syscall.StringToUTF16Ptr(s)
}

func main() {
	ko := `C:\NTTGame\KnightOnlineEn\KnightOnLine.exe`
	dir := `C:\NTTGame\KnightOnlineEn`
	xldr := dir + `\XIGNCODE\xldr_KnightOnline_NA_loader_win32.exe`
	pidFile := ""
	if len(os.Args) > 1 {
		ko = os.Args[1]
	}
	if len(os.Args) > 2 {
		pidFile = os.Args[2]
	}

	si := new(STARTUPINFO)
	si.Cb = uint32(unsafe.Sizeof(*si))
	pi := new(PROCESS_INFORMATION)
	// Resmi launcher'in yaptigi gibi XIGNCODE yukleyicisi KO'yu baslatir
	// (bilet/ZIGNCODE el sikisma buradan gelir; dogrudan baslatmak
	//  "Please execute Knight Online via the Launcher!-(NullParam)" verir).
	cmd := utf16(`"` + ko + `"`)
	r, _, _ := procCreateProcess.Call(
		uintptr(unsafe.Pointer(utf16(xldr))),
		uintptr(unsafe.Pointer(cmd)),
		0, 0, 0, 0, 0,
		uintptr(unsafe.Pointer(utf16(dir))),
		uintptr(unsafe.Pointer(si)),
		uintptr(unsafe.Pointer(pi)))
	if r == 0 {
		fmt.Println("HATA: CreateProcess basarisiz")
		os.Exit(1)
	}
	fmt.Printf("KO pid=%d\n", pi.ProcessId)
	if pidFile != "" {
		os.WriteFile(pidFile, []byte(strconv.FormatUint(uint64(pi.ProcessId), 10)), 0644)
	}
	// yasamaya devam et: koruma izni ata zinciri uzerinden gecerli kalsin
	for {
		time.Sleep(time.Second)
	}
}
