// Path: simplectl_agent/internal/backoff/backoff_test.go
// Description: Verify exponential backoff behavior for the agent loops.
package backoff

import (
	"testing"
	"time"
)

func TestBackoffNextIncreasesAndCaps(t *testing.T) {
	backoff := New(1*time.Second, 5*time.Second)

	if delay := backoff.Next(); delay != 1*time.Second {
		t.Fatalf("expected 1s, got %s", delay)
	}
	if delay := backoff.Next(); delay != 2*time.Second {
		t.Fatalf("expected 2s, got %s", delay)
	}
	if delay := backoff.Next(); delay != 4*time.Second {
		t.Fatalf("expected 4s, got %s", delay)
	}
	if delay := backoff.Next(); delay != 5*time.Second {
		t.Fatalf("expected cap 5s, got %s", delay)
	}
}

func TestBackoffResetRestoresBase(t *testing.T) {
	backoff := New(1*time.Second, 5*time.Second)

	_ = backoff.Next()
	backoff.Reset()

	if delay := backoff.Next(); delay != 1*time.Second {
		t.Fatalf("expected reset to return base, got %s", delay)
	}
}

func TestBackoffHandlesNegativeAttempts(t *testing.T) {
	backoff := New(1*time.Second, 5*time.Second)
	backoff.attempts = -1

	if delay := backoff.Next(); delay != 1*time.Second {
		t.Fatalf("expected base delay after reset, got %s", delay)
	}
}
