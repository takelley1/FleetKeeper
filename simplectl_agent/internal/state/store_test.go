// Path: simplectl_agent/internal/state/store_test.go
// Description: Verify state persistence for the Simplectl agent.
package state

import (
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestStoreLoadReturnsDefaultWhenMissing(t *testing.T) {
	tempDir := t.TempDir()
	store := Store{Path: filepath.Join(tempDir, "missing.json")}

	state, err := store.Load()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if state.RollbackInfo == nil {
		t.Fatal("expected rollback info map to be initialized")
	}
}

func TestStoreSaveAndLoadRoundTrip(t *testing.T) {
	tempDir := t.TempDir()
	store := Store{Path: filepath.Join(tempDir, "state.json")}
	expectedTime := time.Date(2025, 1, 1, 0, 0, 0, 0, time.UTC)
	original := State{
		LastJobID:           "job-1",
		LastJobStatus:       "completed",
		LastExitCode:        0,
		LastConfigHash:      "abc",
		LastArtifactVersion: "1.2.3",
		RollbackInfo:        map[string]string{"version": "1.2.2"},
		LastUpdateAt:        expectedTime,
	}

	if err := store.Save(original); err != nil {
		t.Fatalf("save failed: %v", err)
	}
	loaded, err := store.Load()
	if err != nil {
		t.Fatalf("load failed: %v", err)
	}
	if loaded.LastJobID != original.LastJobID {
		t.Fatalf("expected job id %s, got %s", original.LastJobID, loaded.LastJobID)
	}
	if loaded.LastArtifactVersion != original.LastArtifactVersion {
		t.Fatalf("expected artifact version %s", original.LastArtifactVersion)
	}
	if loaded.RollbackInfo["version"] != "1.2.2" {
		t.Fatalf("expected rollback version to match")
	}
	if !loaded.LastUpdateAt.Equal(expectedTime) {
		t.Fatalf("expected update time to match")
	}
}

func TestStoreSaveCreatesDirectory(t *testing.T) {
	tempDir := t.TempDir()
	nestedPath := filepath.Join(tempDir, "nested", "state.json")
	store := Store{Path: nestedPath}

	if err := store.Save(State{RollbackInfo: map[string]string{}}); err != nil {
		t.Fatalf("save failed: %v", err)
	}
	if _, err := os.Stat(nestedPath); err != nil {
		t.Fatalf("expected state file to exist: %v", err)
	}
}

func TestStoreSaveInitializesRollbackInfo(t *testing.T) {
	tempDir := t.TempDir()
	store := Store{Path: filepath.Join(tempDir, "state.json")}

	err := store.Save(State{})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
}

func TestStoreLoadReturnsErrorOnReadFailure(t *testing.T) {
	tempDir := t.TempDir()
	store := Store{Path: tempDir}

	_, err := store.Load()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestStoreLoadReturnsErrorOnInvalidJSON(t *testing.T) {
	tempDir := t.TempDir()
	path := filepath.Join(tempDir, "state.json")
	if err := os.WriteFile(path, []byte("{invalid"), 0o600); err != nil {
		t.Fatalf("write failed: %v", err)
	}
	store := Store{Path: path}

	_, err := store.Load()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestStoreLoadInitializesRollbackInfoWhenMissing(t *testing.T) {
	tempDir := t.TempDir()
	path := filepath.Join(tempDir, "state.json")
	if err := os.WriteFile(path, []byte("{\"last_job_id\":\"job-1\"}"), 0o600); err != nil {
		t.Fatalf("write failed: %v", err)
	}
	store := Store{Path: path}

	loaded, err := store.Load()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if loaded.RollbackInfo == nil {
		t.Fatal("expected rollback info to be initialized")
	}
}

func TestStoreSaveReturnsErrorOnMkdirFailure(t *testing.T) {
	tempDir := t.TempDir()
	filePath := filepath.Join(tempDir, "file")
	if err := os.WriteFile(filePath, []byte("x"), 0o600); err != nil {
		t.Fatalf("write failed: %v", err)
	}
	store := Store{Path: filepath.Join(filePath, "state.json")}

	err := store.Save(State{RollbackInfo: map[string]string{}})

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestStoreSaveReturnsErrorOnWriteFailure(t *testing.T) {
	tempDir := t.TempDir()
	store := Store{Path: tempDir}

	err := store.Save(State{RollbackInfo: map[string]string{}})

	if err == nil {
		t.Fatal("expected error")
	}
}
