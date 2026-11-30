// Package selectrace は、止める合図と短いタイマーを 1 つの select で待つ関数の 2 つの版を持つ。
package selectrace

import "time"

const poll = 20 * time.Microsecond

// pauseBefore は直す前の形。止める合図とタイマーを 1 つの select で待つ。
// どちらも準備ができていると、select はランダムに 1 つを選ぶ。
func pauseBefore(stop <-chan struct{}) bool {
	timer := time.NewTimer(poll)
	defer timer.Stop()
	select {
	case <-stop:
		return false
	case <-timer.C:
		return true
	}
}

// pauseAfter は直した後の形。タイマーが先に選ばれても、止める合図をもう一度見る。
func pauseAfter(stop <-chan struct{}) bool {
	timer := time.NewTimer(poll)
	defer timer.Stop()
	select {
	case <-stop:
		return false
	case <-timer.C:
		select {
		case <-stop:
			return false
		default:
			return true
		}
	}
}
