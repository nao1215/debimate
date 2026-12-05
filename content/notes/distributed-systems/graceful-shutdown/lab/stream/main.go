// stream は、終わらないリクエスト（1 本のストリーム）と普通のリクエストを処理している最中に Shutdown を呼び、
// Shutdown が返るまでの時間と、2 つのリクエストの終わり方を測る実験。
//
// 使い方:
//
//	go run ./stream
//
// plain は何もしない。cancel は BaseContext で全てのリクエストに渡す context を作り、
// RegisterOnShutdown でそれを取り消す。stream-only は RegisterOnShutdown で
// チャネルを閉じ、ストリームのハンドラだけがそれを見る。
//
// 時刻は全てストリームを開いた時からの秒数。普通のリクエスト（/work）は 0.5 秒に送り、
// context を見ながら 1 秒かかる処理（DB への問い合わせの代わり）をする。
package main

import (
	"bufio"
	"context"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"time"
)

const (
	shutdownAfter = 1 * time.Second        // ストリームを開いてから Shutdown を呼ぶまで
	shutdownLimit = 5 * time.Second        // Shutdown を待つ上限
	workAt        = 500 * time.Millisecond // 普通のリクエストを送る時刻
	workTime      = 1 * time.Second        // 普通のリクエストの処理にかかる時間
)

func main() {
	fmt.Printf("%-12s %-16s %-26s %-40s %s\n", "mode", "shutdown_took", "shutdown_err", "stream_saw", "work_saw")
	for _, mode := range []string{"plain", "cancel", "stream-only"} {
		runOne(mode)
	}
}

func since(t0 time.Time) string { return fmt.Sprintf("%.3fs", time.Since(t0).Seconds()) }

func runOne(mode string) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		log.Fatal(err)
	}
	stopping := make(chan struct{}) // stream-only で使う
	if mode != "stream-only" {
		stopping = nil // nil のチャネルは select で選ばれない
	}
	mux := http.NewServeMux()
	mux.HandleFunc("/events", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		t := time.NewTicker(200 * time.Millisecond)
		defer t.Stop()
		bye := func() {
			// 止まる前に、もう送らないことを伝えて正常に終える
			fmt.Fprintf(w, "event: bye\ndata: server is shutting down\n\n")
			w.(http.Flusher).Flush()
		}
		for i := 0; ; i++ {
			select {
			case <-r.Context().Done():
				bye()
				return
			case <-stopping:
				bye()
				return
			case <-t.C:
				fmt.Fprintf(w, "data: %d\n\n", i)
				w.(http.Flusher).Flush()
			}
		}
	})
	mux.HandleFunc("/work", func(w http.ResponseWriter, r *http.Request) {
		select {
		case <-time.After(workTime):
			io.WriteString(w, "done")
		case <-r.Context().Done():
			http.Error(w, "canceled", http.StatusInternalServerError)
		}
	})
	srv := &http.Server{Handler: mux}
	switch mode {
	case "cancel":
		base, cancel := context.WithCancel(context.Background())
		srv.BaseContext = func(net.Listener) context.Context { return base }
		srv.RegisterOnShutdown(cancel)
	case "stream-only":
		srv.RegisterOnShutdown(func() { close(stopping) })
	}
	go srv.Serve(ln)
	t0 := time.Now()

	// クライアント 1: ストリームを読み続け、最後に読んだ行と終わり方を記録する
	streamSaw := make(chan string, 1)
	go func() {
		resp, err := http.Get("http://" + ln.Addr().String() + "/events")
		if err != nil {
			streamSaw <- "error: " + err.Error()
			return
		}
		defer resp.Body.Close()
		sc := bufio.NewScanner(resp.Body)
		last := ""
		for sc.Scan() {
			if sc.Text() != "" {
				last = sc.Text()
			}
		}
		if err := sc.Err(); err != nil {
			streamSaw <- fmt.Sprintf("cut at %s (%v), last=%q", since(t0), err, last)
			return
		}
		streamSaw <- fmt.Sprintf("closed at %s, last=%q", since(t0), last)
	}()

	// クライアント 2: 0.5 秒に普通のリクエストを送る
	workSaw := make(chan string, 1)
	go func() {
		time.Sleep(workAt)
		resp, err := http.Get("http://" + ln.Addr().String() + "/work")
		if err != nil {
			workSaw <- "error: " + err.Error()
			return
		}
		body, _ := io.ReadAll(resp.Body)
		resp.Body.Close()
		workSaw <- fmt.Sprintf("%d %q at %s", resp.StatusCode, string(body[:min(len(body), 8)]), since(t0))
	}()

	time.Sleep(shutdownAfter)
	ctx, cancel := context.WithTimeout(context.Background(), shutdownLimit)
	defer cancel()
	ts := time.Now()
	err = srv.Shutdown(ctx)
	took := time.Since(ts)
	errs := "nil"
	if err != nil {
		errs = err.Error()
	}
	// Shutdown が諦めた後は、プロセスが終わるのと同じく接続を閉じる
	srv.Close()
	wait := func(c chan string) string {
		select {
		case s := <-c:
			return s
		case <-time.After(2 * time.Second):
			return "still open"
		}
	}
	fmt.Printf("%-12s %-16s %-26s %-40s %s\n", mode, took.Round(time.Millisecond), errs, wait(streamSaw), wait(workSaw))
}
