// 受け取った 1 行を "got:<行>" と出して次のプロンプトを出すだけの REPL。
package main

import (
	"errors"
	"fmt"
	"os"

	"github.com/nao1215/prompt"
)

func main() {
	p, err := prompt.New("$ ")
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	defer p.Close()
	for {
		line, err := p.Run()
		if errors.Is(err, prompt.ErrEOF) || line == "exit" {
			return
		}
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			return
		}
		fmt.Printf("got:%s\n", line)
	}
}
