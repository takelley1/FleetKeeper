// Path: simplectl_agent/internal/state/store.go
// Description: Persist agent state for job and rollback tracking.
package state

import (
	"encoding/json"
	"os"
	"path/filepath"
	"time"
)

// State represents persisted agent metadata.
type State struct {
	LastJobID           string            `json:"last_job_id"`
	LastJobStatus       string            `json:"last_job_status"`
	LastExitCode        int               `json:"last_exit_code"`
	LastConfigHash      string            `json:"last_config_hash"`
	LastArtifactVersion string            `json:"last_artifact_version"`
	RollbackInfo        map[string]string `json:"rollback_info"`
	LastUpdateAt        time.Time         `json:"last_update_at"`
}

// Store manages loading and saving agent state on disk.
type Store struct {
	Path string
}

// DefaultState returns a base state with initialized maps.
func DefaultState() State {
	return State{RollbackInfo: map[string]string{}}
}

// Load reads state from disk or returns defaults when missing.
func (store Store) Load() (State, error) {
	raw, err := os.ReadFile(store.Path)
	if err != nil {
		if os.IsNotExist(err) {
			return DefaultState(), nil
		}
		return State{}, err
	}
	state := DefaultState()
	if err := json.Unmarshal(raw, &state); err != nil {
		return State{}, err
	}
	return state, nil
}

// Save writes the provided state to disk, creating parent directories when needed.
func (store Store) Save(state State) error {
	if state.RollbackInfo == nil {
		state.RollbackInfo = map[string]string{}
	}
	if err := os.MkdirAll(filepath.Dir(store.Path), 0o700); err != nil {
		return err
	}
	raw, _ := json.MarshalIndent(state, "", "  ")
	return os.WriteFile(store.Path, raw, 0o600)
}
