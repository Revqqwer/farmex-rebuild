// host: shellcode'u belirtilen adrese yerlestirip calistirir.
// Kullanim: host.exe <worker.bin> <base_addr_hex>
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
	procVirtualAlloc = kernel32.NewProc("VirtualAlloc")
)

func main() {
	if len(os.Args) < 3 {
		fmt.Println("kullanim: host <worker.bin> <base_addr_hex>")
		os.Exit(2)
	}
	code, err := os.ReadFile(os.Args[1])
	if err != nil {
		fmt.Println("okunamadi:", err)
		os.Exit(1)
	}
	base, err := strconv.ParseUint(os.Args[2], 0, 64)
	if err != nil {
		fmt.Println("adres hatasi:", err)
		os.Exit(1)
	}
	if err := kernel32.Load(); err != nil {
		fmt.Println("kernel32:", err)
		os.Exit(1)
	}
	addr, _, _ := procVirtualAlloc.Call(uintptr(base),
		uintptr(len(code)+0x2000), 0x3000, 0x40)
	if addr == 0 {
		fmt.Printf("VirtualAlloc(0x%x) basarisiz\n", base)
		os.Exit(1)
	}
	fmt.Printf("shellcode 0x%x adresine yerlestirildi (%d bayt)\n", addr, len(code))
	dst := unsafe.Pointer(addr)
	src := unsafe.Pointer(&code[0])
	for i := 0; i < len(code); i++ {
		*(*byte)(unsafe.Add(dst, i)) = *(*byte)(unsafe.Add(src, i))
	}
	fmt.Println("calistiriliyor...")
	fn := *(*func())(unsafe.Pointer(&addr))
	fn()
	fmt.Println("shellcode bitti (hata yok)")
}
