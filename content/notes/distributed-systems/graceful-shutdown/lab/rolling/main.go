// rolling は、ロードバランサーの後ろの 2 台のうち 1 台に SIGTERM を送り、
// サーバーの止め方ごとにクライアントが受け取るエラーを数える実験。
//
// 使い方:
//
//	go build -o rolling-bin ./rolling
//	./rolling-bin run -mode none,exit-early,shutdown,drain -out results
//
// run はロードバランサーと負荷を同じプロセスで動かし、サーバー 2 台は
// 自分自身を backend サブコマンドで起動した別のプロセスにする（SIGTERM を受けるため）。
package main

import (
	"context"
	"encoding/csv"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
)

const (
	handlerTime   = 300 * time.Millisecond  // 1 件の処理にかかる時間
	sendInterval  = 10 * time.Millisecond   // 100 件/秒で送る
	loadDuration  = 9 * time.Second         // 負荷をかける長さ
	sigtermAt     = 2500 * time.Millisecond // 負荷を始めてから SIGTERM を送るまで（ヘルスチェックの時刻とずらす）
	checkInterval = 1 * time.Second         // ロードバランサーのヘルスチェックの間隔
	unhealthyAt   = 2                       // 何回続けて失敗したら外すか
	drainDelay    = 5 * time.Second         // drain の時、503 を返しながら待つ長さ
	shutdownLimit = 20 * time.Second        // Shutdown を待つ上限
)

func main() {
	if len(os.Args) < 2 {
		log.Fatal("usage: rolling backend|run ...")
	}
	switch os.Args[1] {
	case "backend":
		backend(os.Args[2:])
	case "run":
		run(os.Args[2:])
	default:
		log.Fatalf("unknown subcommand %q", os.Args[1])
	}
}

// ---- サーバー ----

func backend(args []string) {
	fs := flag.NewFlagSet("backend", flag.ExitOnError)
	addr := fs.String("addr", "127.0.0.1:9001", "listen address")
	name := fs.String("name", "A", "server name")
	mode := fs.String("mode", "shutdown", "none | exit-early | shutdown | drain")
	fs.Parse(args)

	var draining atomic.Bool
	mux := http.NewServeMux()
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		if draining.Load() {
			http.Error(w, "draining", http.StatusServiceUnavailable)
			return
		}
		io.WriteString(w, "ok")
	})
	mux.HandleFunc("/work", func(w http.ResponseWriter, r *http.Request) {
		io.Copy(io.Discard, r.Body)
		time.Sleep(handlerTime)
		w.Header().Set("X-Backend", *name)
		io.WriteString(w, "done")
	})
	srv := &http.Server{Addr: *addr, Handler: mux}

	switch *mode {
	case "none":
		// シグナルを扱わない。Go の既定では SIGTERM でそのまま終わる。
		log.Println(srv.ListenAndServe())

	case "exit-early":
		// Shutdown は呼ぶが、ListenAndServe が返った時点で main が終わる。
		go func() {
			ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM)
			defer stop()
			<-ctx.Done()
			sctx, cancel := context.WithTimeout(context.Background(), shutdownLimit)
			defer cancel()
			srv.Shutdown(sctx)
		}()
		log.Println(srv.ListenAndServe()) // Shutdown が始まるとすぐ ErrServerClosed で返る

	case "shutdown", "drain":
		ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM)
		defer stop()
		errc := make(chan error, 1)
		go func() { errc <- srv.ListenAndServe() }()
		select {
		case err := <-errc:
			log.Fatal(err)
		case <-ctx.Done():
		}
		if *mode == "drain" {
			// ヘルスチェックに 503 を返し、ロードバランサーが外すまで普通に処理を続ける。
			draining.Store(true)
			time.Sleep(drainDelay)
		}
		sctx, cancel := context.WithTimeout(context.Background(), shutdownLimit)
		defer cancel()
		if err := srv.Shutdown(sctx); err != nil {
			log.Println("shutdown:", err)
		}
		<-errc
	}
}

// ---- ロードバランサー ----

type upstream struct {
	name    string
	url     *url.URL
	healthy atomic.Bool
	fails   int
}

type balancer struct {
	ups     []*upstream
	next    atomic.Uint64
	proxies map[string]*httputil.ReverseProxy
	events  chan event
	start   time.Time
}

type event struct {
	at   time.Duration
	what string
}

func newBalancer(start time.Time, addrs map[string]string, events chan event) *balancer {
	b := &balancer{proxies: map[string]*httputil.ReverseProxy{}, events: events, start: start}
	for _, n := range []string{"A", "B"} {
		u, _ := url.Parse("http://" + addrs[n])
		up := &upstream{name: n, url: u}
		up.healthy.Store(true)
		b.ups = append(b.ups, up)
		p := httputil.NewSingleHostReverseProxy(u)
		// 接続を使い回すのは、実際のロードバランサーと同じ。
		p.Transport = &http.Transport{MaxIdleConnsPerHost: 100, IdleConnTimeout: 90 * time.Second}
		p.ErrorHandler = func(w http.ResponseWriter, r *http.Request, err error) {
			w.Header().Set("X-Error", classify(err))
			w.Header().Set("X-Backend", n)
			w.WriteHeader(http.StatusBadGateway)
		}
		b.proxies[n] = p
	}
	return b
}

func (b *balancer) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	for i := 0; i < len(b.ups); i++ {
		up := b.ups[int(b.next.Add(1))%len(b.ups)]
		if up.healthy.Load() {
			b.proxies[up.name].ServeHTTP(w, r)
			return
		}
	}
	w.Header().Set("X-Error", "no upstream")
	w.WriteHeader(http.StatusServiceUnavailable)
}

func (b *balancer) healthLoop(ctx context.Context) {
	c := &http.Client{Timeout: 500 * time.Millisecond}
	t := time.NewTicker(checkInterval)
	defer t.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-t.C:
		}
		for _, up := range b.ups {
			resp, err := c.Get(up.url.String() + "/healthz")
			ok := err == nil && resp.StatusCode == http.StatusOK
			if resp != nil {
				resp.Body.Close()
			}
			if ok {
				up.fails = 0
				continue
			}
			up.fails++
			if up.fails == unhealthyAt && up.healthy.Load() {
				up.healthy.Store(false)
				b.events <- event{time.Since(b.start), "lb removed " + up.name}
			}
		}
	}
}

func classify(err error) string {
	s := err.Error()
	switch {
	case strings.Contains(s, "connection refused"):
		return "refused"
	case strings.Contains(s, "connection reset"), strings.Contains(s, "broken pipe"), errors.Is(err, io.EOF), strings.Contains(s, "EOF"):
		return "reset"
	default:
		return s
	}
}

// ---- 実験の進行 ----

type result struct {
	sentMs  int64
	latency time.Duration
	status  int
	backend string
	errKind string
}

func run(args []string) {
	fs := flag.NewFlagSet("run", flag.ExitOnError)
	modes := fs.String("mode", "none,exit-early,shutdown,drain", "comma separated modes")
	out := fs.String("out", "results", "output directory")
	fs.Parse(args)
	os.MkdirAll(*out, 0o755)
	fmt.Printf("%-11s %5s %5s %8s %6s %7s  %s\n", "mode", "sent", "ok", "refused", "reset", "other", "events")
	for _, m := range strings.Split(*modes, ",") {
		runOne(m, *out)
	}
}

func freePort() string {
	l, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		log.Fatal(err)
	}
	defer l.Close()
	return l.Addr().String()
}

func waitReady(addr string) {
	for i := 0; i < 100; i++ {
		resp, err := http.Get("http://" + addr + "/healthz")
		if err == nil {
			resp.Body.Close()
			return
		}
		time.Sleep(50 * time.Millisecond)
	}
	log.Fatalf("%s did not start", addr)
}

func runOne(mode, outDir string) {
	self, _ := os.Executable()
	addrs := map[string]string{"A": freePort(), "B": freePort()}
	cmds := map[string]*exec.Cmd{}
	for _, n := range []string{"A", "B"} {
		m := mode
		if n == "B" {
			m = "shutdown" // B は止めないので、どの止め方でも同じ
		}
		c := exec.Command(self, "backend", "-addr", addrs[n], "-name", n, "-mode", m)
		c.Stderr = io.Discard
		if err := c.Start(); err != nil {
			log.Fatal(err)
		}
		cmds[n] = c
		waitReady(addrs[n])
	}

	events := make(chan event, 16)
	start := time.Now()
	b := newBalancer(start, addrs, events)
	lbAddr := freePort()
	lbSrv := &http.Server{Addr: lbAddr, Handler: b}
	go lbSrv.ListenAndServe()
	waitTCP(lbAddr)
	ctx, cancel := context.WithCancel(context.Background())
	go b.healthLoop(ctx)

	client := &http.Client{Timeout: 5 * time.Second, Transport: &http.Transport{MaxIdleConnsPerHost: 200}}
	var mu sync.Mutex
	var results []result
	var wg sync.WaitGroup

	exited := make(chan time.Duration, 1)
	go func() {
		time.Sleep(sigtermAt)
		events <- event{time.Since(start), "SIGTERM to A"}
		cmds["A"].Process.Signal(syscall.SIGTERM)
		cmds["A"].Wait()
		exited <- time.Since(start)
	}()

	tick := time.NewTicker(sendInterval)
	for time.Since(start) < loadDuration {
		<-tick.C
		wg.Add(1)
		go func(sent time.Duration) {
			defer wg.Done()
			r := result{sentMs: sent.Milliseconds()}
			t0 := time.Now()
			resp, err := client.Post("http://"+lbAddr+"/work", "text/plain", strings.NewReader("payload"))
			r.latency = time.Since(t0)
			if err != nil {
				r.errKind = "client: " + err.Error()
			} else {
				io.Copy(io.Discard, resp.Body)
				resp.Body.Close()
				r.status = resp.StatusCode
				r.backend = resp.Header.Get("X-Backend")
				r.errKind = resp.Header.Get("X-Error")
			}
			mu.Lock()
			results = append(results, r)
			mu.Unlock()
		}(time.Since(start))
	}
	tick.Stop()
	wg.Wait()
	exitAt := <-exited
	cancel()
	lbSrv.Close()
	cmds["B"].Process.Signal(syscall.SIGTERM)
	cmds["B"].Wait()
	close(events)

	var evs []string
	for e := range events {
		evs = append(evs, fmt.Sprintf("%s=%.2fs", e.what, e.at.Seconds()))
	}
	evs = append(evs, fmt.Sprintf("A exited=%.2fs", exitAt.Seconds()))

	ok, refused, reset, other := 0, 0, 0, 0
	for _, r := range results {
		switch {
		case r.status == 200:
			ok++
		case r.errKind == "refused":
			refused++
		case r.errKind == "reset":
			reset++
		default:
			other++
		}
	}
	fmt.Printf("%-11s %5d %5d %8d %6d %7d  %s\n", mode, len(results), ok, refused, reset, other, strings.Join(evs, " "))

	f, err := os.Create(filepath.Join(outDir, mode+".csv"))
	if err != nil {
		log.Fatal(err)
	}
	w := csv.NewWriter(f)
	w.Write([]string{"sent_ms", "latency_ms", "status", "backend", "error"})
	for _, r := range results {
		w.Write([]string{strconv.FormatInt(r.sentMs, 10), strconv.FormatInt(r.latency.Milliseconds(), 10),
			strconv.Itoa(r.status), r.backend, r.errKind})
	}
	w.Flush()
	f.Close()
	ef, _ := os.Create(filepath.Join(outDir, mode+"_events.txt"))
	fmt.Fprintln(ef, strings.Join(evs, "\n"))
	ef.Close()
}

func waitTCP(addr string) {
	for i := 0; i < 100; i++ {
		c, err := net.Dial("tcp", addr)
		if err == nil {
			c.Close()
			return
		}
		time.Sleep(20 * time.Millisecond)
	}
}
