// Path: simplectl_agent/internal/backoff/backoff.go
// Description: Provide exponential backoff delays for retry loops.
package backoff

import "time"

// Backoff tracks exponential delays between retries.
type Backoff struct {
	base     time.Duration
	max      time.Duration
	attempts int
}

// New constructs a Backoff with a base and maximum delay.
func New(base time.Duration, max time.Duration) *Backoff {
	return &Backoff{base: base, max: max}
}

// Next returns the next delay, increasing exponentially until capped.
func (backoff *Backoff) Next() time.Duration {
	if backoff.attempts < 0 {
		backoff.attempts = 0
	}
	delay := backoff.base << backoff.attempts
	if delay > backoff.max {
		delay = backoff.max
	} else {
		backoff.attempts++
	}
	return delay
}

// Reset clears the backoff attempt counter.
func (backoff *Backoff) Reset() {
	backoff.attempts = 0
}
