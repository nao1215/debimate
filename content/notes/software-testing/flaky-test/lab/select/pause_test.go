package selectrace

import (
	"os"
	"runtime"
	"strconv"
	"testing"
)

// 止める合図を閉じてから CALLS 回呼び、true（まだ動いている）を返した回数を数える。
// 正しい関数なら 0 回。BUSY 個のゴルーチンで CPU を回し続けると、呼ぶ側が待たされやすくなる。
func count(t *testing.T, pause func(<-chan struct{}) bool) int {
	calls, _ := strconv.Atoi(os.Getenv("CALLS"))
	if calls == 0 {
		calls = 200000
	}
	busy, _ := strconv.Atoi(os.Getenv("BUSY"))
	done := make(chan struct{})
	defer close(done)
	for range busy {
		go func() {
			for {
				select {
				case <-done:
					return
				default:
					runtime.Gosched()
				}
			}
		}()
	}
	stop := make(chan struct{})
	close(stop)
	wrong := 0
	for range calls {
		if pause(stop) {
			wrong++
		}
	}
	return wrong
}

func TestPauseBefore(t *testing.T) {
	if n := count(t, pauseBefore); n > 0 {
		t.Fatalf("止めた後に true を返した: %d 回", n)
	}
}

func TestPauseAfter(t *testing.T) {
	if n := count(t, pauseAfter); n > 0 {
		t.Fatalf("止めた後に true を返した: %d 回", n)
	}
}

// MEASURE=1 の時だけ動く。true を返した回数を出力する（失敗にはしない）。
// FN=after で直した後の版、それ以外は直す前の版を測る。
func TestMeasure(t *testing.T) {
	if os.Getenv("MEASURE") == "" {
		t.Skip("MEASURE=1 で実行する")
	}
	pause := pauseBefore
	if os.Getenv("FN") == "after" {
		pause = pauseAfter
	}
	t.Logf("wrong=%d", count(t, pause))
}
