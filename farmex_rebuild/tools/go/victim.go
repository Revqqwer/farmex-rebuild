// victim: kac saniye uyuyan 32-bit surec (kopru testi icin).
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func main() {
	secs := 120
	if len(os.Args) > 1 {
		if v, err := strconv.Atoi(os.Args[1]); err == nil {
			secs = v
		}
	}
	fmt.Printf("victim pid=%d sleeping %ds\n", os.Getpid(), secs)
	time.Sleep(time.Duration(secs) * time.Second)
}
