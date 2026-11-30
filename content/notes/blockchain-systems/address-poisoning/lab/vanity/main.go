// vanity は、本物のアドレスと先頭・末尾の 16 進の桁が一致するアドレスを、
// 秘密鍵を順に試して探す。アドレスポイズニングの似せアドレスを CPU で作る手間を測るための実験。
//
//	go run . -target 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266 -prefix 3 -suffix 3 -runs 5
//
// 鍵は乱数で決めた点から G を足していく（P, P+G, P+2G, ...）。逆元はまとめて計算する。
// 見つけた鍵は表示しない（実験用で、資産を入れない）。
package main

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"runtime"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/decred/dcrd/dcrec/secp256k1/v4"
	"golang.org/x/crypto/sha3"
)

const batch = 512

type result struct {
	Prefix   int     `json:"prefix"`
	Suffix   int     `json:"suffix"`
	Run      int     `json:"run"`
	Tries    uint64  `json:"tries"`
	Seconds  float64 `json:"seconds"`
	Address  string  `json:"address"`
	Checksum string  `json:"checksum"`
	Workers  int     `json:"workers"`
	Targets  int     `json:"targets,omitempty"`
}

// key は先頭 p 桁と末尾 s 桁の 16 進を 1 つの整数に詰める（p+s は 16 以下）。
func key(hx []byte, p, s int) uint64 {
	var k uint64
	for i := 0; i < p; i++ {
		k = k<<4 | uint64(nib(hx[i]))
	}
	for i := 40 - s; i < 40; i++ {
		k = k<<4 | uint64(nib(hx[i]))
	}
	return k
}

func nib(c byte) byte {
	if c >= 'a' {
		return c - 'a' + 10
	}
	return c - '0'
}

// makeTargets は狙う相手に見立てたアドレスを n 個作る（keccak256(番号) の末尾 20 バイト）。
func makeTargets(n, p, s int) map[uint64]struct{} {
	set := make(map[uint64]struct{}, n)
	var hx [40]byte
	for i := 0; i < n; i++ {
		h := sha3.NewLegacyKeccak256()
		fmt.Fprintf(h, "target-%d", i)
		hex.Encode(hx[:], h.Sum(nil)[12:])
		set[key(hx[:], p, s)] = struct{}{}
	}
	return set
}

func searchSet(set map[uint64]struct{}, p, s, workers int) result {
	var tries atomic.Uint64
	var found atomic.Bool
	var once sync.Once
	var out result
	start := time.Now()
	var wg sync.WaitGroup
	for w := 0; w < workers; w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			run(func(hx []byte) bool { _, ok := set[key(hx, p, s)]; return ok }, &tries, &found, func(addr []byte) {
				once.Do(func() {
					out = result{Prefix: p, Suffix: s, Tries: tries.Load(), Seconds: time.Since(start).Seconds(),
						Address: "0x" + hex.EncodeToString(addr), Checksum: checksum(addr), Workers: workers}
					found.Store(true)
				})
			})
		}()
	}
	wg.Wait()
	return out
}

func main() {
	target := flag.String("target", "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266", "似せる先のアドレス")
	prefix := flag.Int("prefix", 2, "先頭で一致させる桁数（0x を除く）")
	suffix := flag.Int("suffix", 2, "末尾で一致させる桁数")
	runs := flag.Int("runs", 3, "探す回数")
	workers := flag.Int("workers", runtime.NumCPU(), "並列数")
	bench := flag.Duration("bench", 0, "指定した時間だけ回して 1 秒あたりの試行数を出す")
	many := flag.Int("targets", 0, "0 より大きければ、乱数で作ったこの数のアドレスのどれか 1 つに一致するまで探す")
	selftest := flag.Bool("selftest", false, "秘密鍵 1 のアドレスが既知の値と一致するか確かめる")
	flag.Parse()
	if *selftest {
		var k secp256k1.ModNScalar
		k.SetInt(1)
		var P secp256k1.JacobianPoint
		secp256k1.ScalarBaseMultNonConst(&k, &P)
		P.ToAffine()
		var buf [64]byte
		P.X.PutBytesUnchecked(buf[:32])
		P.Y.PutBytesUnchecked(buf[32:])
		h := sha3.NewLegacyKeccak256()
		h.Write(buf[:])
		got := checksum(h.Sum(nil)[12:])
		fmt.Println(got, got == "0x7E5F4552091A69125d5DfCb7b8C2659029395Bdf")
		return
	}
	if *bench > 0 {
		var tries atomic.Uint64
		var stop atomic.Bool
		var wg sync.WaitGroup
		for w := 0; w < *workers; w++ {
			wg.Add(1)
			go func() { defer wg.Done(); worker([]byte(strings.Repeat("g", 40)), 1, 0, &tries, &stop, func([]byte) {}) }()
		}
		time.Sleep(*bench)
		stop.Store(true)
		wg.Wait()
		json.NewEncoder(os.Stdout).Encode(map[string]any{"workers": *workers, "seconds": bench.Seconds(),
			"tries": tries.Load(), "per_second": float64(tries.Load()) / bench.Seconds()})
		return
	}

	if *many > 0 {
		set := makeTargets(*many, *prefix, *suffix)
		enc := json.NewEncoder(os.Stdout)
		for r := 1; r <= *runs; r++ {
			res := searchSet(set, *prefix, *suffix, *workers)
			res.Run = r
			res.Targets = *many
			enc.Encode(res)
		}
		return
	}
	t := strings.ToLower(strings.TrimPrefix(*target, "0x"))
	want := []byte(t)
	enc := json.NewEncoder(os.Stdout)
	for r := 1; r <= *runs; r++ {
		res := search(want, *prefix, *suffix, *workers)
		res.Run = r
		enc.Encode(res)
	}
}

func search(want []byte, p, s, workers int) result {
	var tries atomic.Uint64
	var found atomic.Bool
	var once sync.Once
	var out result
	start := time.Now()
	var wg sync.WaitGroup
	for w := 0; w < workers; w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			worker(want, p, s, &tries, &found, func(addr []byte) {
				once.Do(func() {
					out = result{Prefix: p, Suffix: s, Tries: tries.Load(),
						Seconds: time.Since(start).Seconds(),
						Address: "0x" + hex.EncodeToString(addr), Checksum: checksum(addr), Workers: workers}
					found.Store(true)
				})
			})
		}()
	}
	wg.Wait()
	return out
}

func worker(want []byte, p, s int, tries *atomic.Uint64, found *atomic.Bool, hit func([]byte)) {
	run(func(hx []byte) bool { return match(hx, want, p, s) }, tries, found, hit)
}

func run(ok func([]byte) bool, tries *atomic.Uint64, found *atomic.Bool, hit func([]byte)) {
	var seed [32]byte
	rand.Read(seed[:])
	var k secp256k1.ModNScalar
	k.SetByteSlice(seed[:])
	var P, G secp256k1.JacobianPoint
	secp256k1.ScalarBaseMultNonConst(&k, &P)
	var one secp256k1.ModNScalar
	one.SetInt(1)
	secp256k1.ScalarBaseMultNonConst(&one, &G)

	pts := make([]secp256k1.JacobianPoint, batch)
	zs := make([]secp256k1.FieldVal, batch)
	acc := make([]secp256k1.FieldVal, batch)
	h := sha3.NewLegacyKeccak256()
	var buf [64]byte
	var sum [32]byte
	var hx [40]byte
	for !found.Load() {
		for i := 0; i < batch; i++ {
			secp256k1.AddNonConst(&P, &G, &P)
			pts[i] = P
			zs[i] = P.Z
		}
		// Montgomery のまとめた逆元
		acc[0] = zs[0]
		for i := 1; i < batch; i++ {
			acc[i].Mul2(&acc[i-1], &zs[i])
		}
		var inv secp256k1.FieldVal
		inv.Set(&acc[batch-1]).Inverse()
		for i := batch - 1; i >= 0; i-- {
			var zi secp256k1.FieldVal
			if i > 0 {
				zi.Mul2(&inv, &acc[i-1])
				inv.Mul(&zs[i])
			} else {
				zi.Set(&inv)
			}
			var z2, z3, x, y secp256k1.FieldVal
			z2.SquareVal(&zi)
			z3.Mul2(&z2, &zi)
			x.Mul2(&pts[i].X, &z2).Normalize()
			y.Mul2(&pts[i].Y, &z3).Normalize()
			x.PutBytesUnchecked(buf[:32])
			y.PutBytesUnchecked(buf[32:])
			h.Reset()
			h.Write(buf[:])
			h.Sum(sum[:0])
			hex.Encode(hx[:], sum[12:])
			if ok(hx[:]) {
				hit(append([]byte(nil), sum[12:]...))
				return
			}
		}
		tries.Add(batch)
	}
}

func match(hx, want []byte, p, s int) bool {
	for i := 0; i < p; i++ {
		if hx[i] != want[i] {
			return false
		}
	}
	for i := 0; i < s; i++ {
		if hx[39-i] != want[39-i] {
			return false
		}
	}
	return true
}

// checksum は EIP-55 の大文字小文字を付けた形を返す。
func checksum(addr []byte) string {
	lower := hex.EncodeToString(addr)
	h := sha3.NewLegacyKeccak256()
	h.Write([]byte(lower))
	d := h.Sum(nil)
	var b strings.Builder
	b.WriteString("0x")
	for i, c := range lower {
		nib := d[i/2]
		if i%2 == 0 {
			nib >>= 4
		}
		if c >= 'a' && (nib&0xf) >= 8 {
			b.WriteRune(c - 32)
		} else {
			b.WriteRune(c)
		}
	}
	return b.String()
}

