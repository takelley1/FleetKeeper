// Path: simplectl_agent/internal/agent/agent_test.go
// Description: Validate Simplectl agent orchestration logic.
package agent

import (
	"context"
	"errors"
	"math"
	"path/filepath"
	"testing"
	"time"

	"simplectl-agent/internal/api"
	"simplectl-agent/internal/config"
	"simplectl-agent/internal/jobs"
	"simplectl-agent/internal/metrics"
	"simplectl-agent/internal/state"
)

type fakeClient struct {
	registerErr      error
	heartbeatErr     error
	metricsErr       error
	pollErr          error
	ackErr           error
	logErr           error
	completeErr      error
	job              *api.Job
	registerPayload  api.RegisterPayload
	heartbeatPayload api.HeartbeatPayload
	metricsPayload   api.MetricsPayload
	pollHostname     string
	ackedJobID       string
	ackHostname      string
	logs             []string
	logHostname      string
	completedJobID   string
	completePayload  api.CompletePayload
}

func (client *fakeClient) Register(ctx context.Context, payload api.RegisterPayload) error {
	client.registerPayload = payload
	return client.registerErr
}

func (client *fakeClient) Heartbeat(ctx context.Context, payload api.HeartbeatPayload) error {
	client.heartbeatPayload = payload
	return client.heartbeatErr
}

func (client *fakeClient) SendMetrics(ctx context.Context, payload api.MetricsPayload) error {
	client.metricsPayload = payload
	return client.metricsErr
}

func (client *fakeClient) PollJob(ctx context.Context, hostname string) (*api.Job, error) {
	client.pollHostname = hostname
	return client.job, client.pollErr
}

func (client *fakeClient) AckJob(ctx context.Context, jobID string, hostname string) error {
	client.ackedJobID = jobID
	client.ackHostname = hostname
	return client.ackErr
}

func (client *fakeClient) AppendJobLog(
	ctx context.Context,
	jobID string,
	hostname string,
	logLine string,
) error {
	client.logs = append(client.logs, logLine)
	client.logHostname = hostname
	return client.logErr
}

func (client *fakeClient) CompleteJob(
	ctx context.Context,
	jobID string,
	payload api.CompletePayload,
) error {
	client.completedJobID = jobID
	client.completePayload = payload
	return client.completeErr
}

type fakeCollector struct {
	snapshot metrics.Snapshot
	err      error
}

func (collector *fakeCollector) Collect() (metrics.Snapshot, error) {
	return collector.snapshot, collector.err
}

type fakeExecutor struct {
	result jobs.Result
	err    error
	job    jobs.Job
}

func (executor *fakeExecutor) Execute(ctx context.Context, job jobs.Job) (jobs.Result, error) {
	executor.job = job
	if executor.err != nil {
		return jobs.Result{}, executor.err
	}
	return executor.result, nil
}

type fakeStore struct {
	state state.State
	err   error
	saved state.State
}

func (store *fakeStore) Load() (state.State, error) {
	if store.err != nil {
		return state.State{}, store.err
	}
	return store.state, nil
}

func (store *fakeStore) Save(updated state.State) error {
	store.saved = updated
	return nil
}

type fakeTicker struct {
	channel chan time.Time
	stopped bool
}

func (ticker *fakeTicker) C() <-chan time.Time {
	return ticker.channel
}

func (ticker *fakeTicker) Stop() {
	ticker.stopped = true
	close(ticker.channel)
}

func TestNewAgentLoadsState(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	store := &fakeStore{state: state.State{LastJobID: "job-1", RollbackInfo: map[string]string{}}}

	agent, err := NewAgent(cfg, Options{Store: store})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if agent.state.LastJobID != "job-1" {
		t.Fatalf("expected state to be loaded")
	}
	if agent.metricsLoop == nil || agent.controlLoop == nil {
		t.Fatal("expected loops to be initialized")
	}
}

func TestRunReturnsErrorWhenRegisterFails(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{registerErr: errors.New("fail")}
	store := &fakeStore{state: state.DefaultState()}

	agent, err := NewAgent(cfg, Options{Client: client, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agent.Run(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunReturnsFirstLoopError(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{}
	store := &fakeStore{state: state.DefaultState()}

	agent, err := NewAgent(cfg, Options{Client: client, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	agent.metricsLoop = func(ctx context.Context) error {
		return errors.New("metrics failed")
	}
	agent.controlLoop = func(ctx context.Context) error {
		return errors.New("control failed")
	}

	err = agent.Run(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunReturnsContextErrorWhenCanceled(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{}
	store := &fakeStore{state: state.DefaultState()}

	agent, err := NewAgent(cfg, Options{Client: client, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	agent.metricsLoop = func(ctx context.Context) error {
		<-ctx.Done()
		return ctx.Err()
	}
	agent.controlLoop = func(ctx context.Context) error {
		<-ctx.Done()
		return ctx.Err()
	}

	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	err = agent.Run(ctx)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunMetricsOnceSendsPayload(t *testing.T) {
	now := time.Date(2025, 1, 1, 0, 0, 0, 0, time.UTC)
	cfg := config.Config{
		ServerURL:     "http://example.com",
		IdentityToken: "token",
		AgentVersion:  "1.0.0",
		Hostname:      "agent-1",
	}
	client := &fakeClient{}
	collector := &fakeCollector{
		snapshot: metrics.Snapshot{
			CPUPercent:             10,
			PackagesPendingUpdates: 5,
			CPUCores:               4,
			TotalMemoryBytes:       17179869184,
			DiskTotalBytes:         107374182400,
			DiskUsedBytes:          53687091200,
			DiskReadBytes:          1024,
			DiskWriteBytes:         2048,
			OSVersion:              "Ubuntu 24.04",
			PackageVersions:        map[string]string{"curl": "7.88.1"},
		},
	}
	store := &fakeStore{state: state.State{LastUpdateAt: now, RollbackInfo: map[string]string{}}}

	agent, err := NewAgent(cfg, Options{Client: client, Collector: collector, Store: store, Now: func() time.Time { return now }})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agent.runMetricsOnce(context.Background())

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if client.metricsPayload.CPUPercent != 10 {
		t.Fatalf("expected CPU percent to be set")
	}
	if client.metricsPayload.Hostname != "agent-1" {
		t.Fatalf("expected hostname to be set")
	}
	if client.metricsPayload.AgentVersion != "1.0.0" {
		t.Fatalf("expected agent version")
	}
	if client.metricsPayload.LastUpdateAt != now.Format(time.RFC3339) {
		t.Fatalf("expected last update at")
	}
	if client.metricsPayload.PackagesPendingUpdates != 5 {
		t.Fatalf("expected pending updates")
	}
	if client.metricsPayload.CPUCores != 4 {
		t.Fatalf("expected cpu cores")
	}
	if client.metricsPayload.TotalMemoryBytes != 17179869184 {
		t.Fatalf("expected total memory bytes")
	}
	if client.metricsPayload.DiskTotalBytes != 107374182400 {
		t.Fatalf("expected disk total bytes")
	}
	if client.metricsPayload.DiskUsedBytes != 53687091200 {
		t.Fatalf("expected disk used bytes")
	}
	if client.metricsPayload.DiskReadBytes != 1024 {
		t.Fatalf("expected disk read bytes")
	}
	if client.metricsPayload.DiskWriteBytes != 2048 {
		t.Fatalf("expected disk write bytes")
	}
	if client.metricsPayload.OSVersion != "Ubuntu 24.04" {
		t.Fatalf("expected os version")
	}
	if client.metricsPayload.PackageVersions["curl"] != "7.88.1" {
		t.Fatalf("expected package versions")
	}
}

func TestRunMetricsOnceReturnsErrorOnCollectorFailure(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{}
	collector := &fakeCollector{err: errors.New("fail")}
	store := &fakeStore{state: state.DefaultState()}

	agent, err := NewAgent(cfg, Options{Client: client, Collector: collector, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agent.runMetricsOnce(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunControlOnceReturnsNilWhenNoJob(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{job: nil}
	executor := &fakeExecutor{result: jobs.Result{Status: jobs.StatusCompleted}}
	store := &fakeStore{state: state.DefaultState()}

	agent, err := NewAgent(cfg, Options{Client: client, Executor: executor, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agent.runControlOnce(context.Background())

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if client.pollHostname != "agent-1" {
		t.Fatalf("expected poll hostname to be set")
	}
	if client.heartbeatPayload.Hostname != "agent-1" {
		t.Fatalf("expected heartbeat hostname to be set")
	}
}

func TestRunControlOnceReturnsErrorOnHostnameFailure(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token"}
	client := &fakeClient{}
	store := &fakeStore{state: state.DefaultState()}

	agent, err := NewAgent(cfg, Options{
		Client:   client,
		Store:    store,
		Hostname: func() (string, error) { return "", errors.New("fail") },
	})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agent.runControlOnce(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunControlOnceRejectsInvalidSignature(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{job: &api.Job{ID: "job-1", Type: jobs.JobTypeRunCommand, Spec: map[string]interface{}{}, ExecutionID: "exec", Signature: "bad"}}
	executor := &fakeExecutor{result: jobs.Result{Status: jobs.StatusCompleted}}
	store := &fakeStore{state: state.DefaultState()}

	agent, err := NewAgent(cfg, Options{Client: client, Executor: executor, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agent.runControlOnce(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunControlOnceExecutesJob(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	job := jobs.Job{
		ID:          "job-1",
		Type:        jobs.JobTypeRunCommand,
		Spec:        map[string]interface{}{"command": "echo ok"},
		ExecutionID: "exec",
	}
	payload, err := jobs.BuildJobPayload(job)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	signature, err := jobs.SignPayload(payload, jobs.DeriveSigningSecret("token"))
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	client := &fakeClient{job: &api.Job{ID: "job-1", Type: jobs.JobTypeRunCommand, Spec: map[string]interface{}{"command": "echo ok"}, ExecutionID: "exec", Signature: signature}}
	executor := &fakeExecutor{result: jobs.Result{Status: jobs.StatusCompleted, ExitCode: 0, Logs: []string{"ok"}, Evidence: map[string]interface{}{"key": "value"}}}
	store := &fakeStore{state: state.DefaultState()}
	now := time.Date(2025, 1, 1, 0, 0, 0, 0, time.UTC)

	agent, err := NewAgent(cfg, Options{Client: client, Executor: executor, Store: store, Now: func() time.Time { return now }})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agent.runControlOnce(context.Background())

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if client.ackedJobID != "job-1" {
		t.Fatalf("expected job to be acked")
	}
	if client.ackHostname != "agent-1" {
		t.Fatalf("expected ack hostname to be set")
	}
	if client.pollHostname != "agent-1" {
		t.Fatalf("expected poll hostname to be set")
	}
	if client.heartbeatPayload.Hostname != "agent-1" {
		t.Fatalf("expected heartbeat hostname to be set")
	}
	if len(client.logs) != 1 || client.logs[0] != "ok" {
		t.Fatalf("expected logs to be appended")
	}
	if client.completedJobID != "job-1" {
		t.Fatalf("expected completion")
	}
	if client.completePayload.Hostname != "agent-1" {
		t.Fatalf("expected completion hostname to be set")
	}
	if store.saved.LastJobID != "job-1" {
		t.Fatalf("expected state to be saved")
	}
	if store.saved.LastUpdateAt != now {
		t.Fatalf("expected last update time to be saved")
	}
}

func TestRunControlOnceReturnsErrorOnAckFailure(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	job := jobs.Job{
		ID:          "job-1",
		Type:        jobs.JobTypeRunCommand,
		Spec:        map[string]interface{}{"command": "echo ok"},
		ExecutionID: "exec",
	}
	payload, err := jobs.BuildJobPayload(job)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	signature, err := jobs.SignPayload(payload, jobs.DeriveSigningSecret("token"))
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	client := &fakeClient{job: &api.Job{ID: "job-1", Type: jobs.JobTypeRunCommand, Spec: map[string]interface{}{"command": "echo ok"}, ExecutionID: "exec", Signature: signature}, ackErr: errors.New("ack")}
	executor := &fakeExecutor{result: jobs.Result{Status: jobs.StatusCompleted}}
	store := &fakeStore{state: state.DefaultState()}

	agent, err := NewAgent(cfg, Options{Client: client, Executor: executor, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agent.runControlOnce(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunControlOnceReturnsErrorOnLogFailure(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	job := jobs.Job{
		ID:          "job-1",
		Type:        jobs.JobTypeRunCommand,
		Spec:        map[string]interface{}{"command": "echo ok"},
		ExecutionID: "exec",
	}
	payload, err := jobs.BuildJobPayload(job)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	signature, err := jobs.SignPayload(payload, jobs.DeriveSigningSecret("token"))
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	client := &fakeClient{job: &api.Job{ID: "job-1", Type: jobs.JobTypeRunCommand, Spec: map[string]interface{}{"command": "echo ok"}, ExecutionID: "exec", Signature: signature}, logErr: errors.New("log")}
	executor := &fakeExecutor{result: jobs.Result{Status: jobs.StatusCompleted, Logs: []string{"ok"}}}
	store := &fakeStore{state: state.DefaultState()}

	agent, err := NewAgent(cfg, Options{Client: client, Executor: executor, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agent.runControlOnce(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunLoopHandlesErrorAndSleep(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{}
	store := &fakeStore{state: state.DefaultState()}
	ticker := &fakeTicker{channel: make(chan time.Time, 1)}
	sleepCalls := 0

	agent, err := NewAgent(cfg, Options{Client: client, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	agent.newTicker = func(duration time.Duration) Ticker {
		return ticker
	}
	agent.sleep = func(ctx context.Context, delay time.Duration) bool {
		sleepCalls++
		return true
	}

	ctx, cancel := context.WithCancel(context.Background())
	done := make(chan error, 1)
	go func() {
		done <- agent.runLoop(ctx, time.Second, func(ctx context.Context) error {
			cancel()
			return errors.New("fail")
		})
	}()
	ticker.channel <- time.Now()

	err = <-done

	if err == nil {
		t.Fatal("expected error")
	}
	if sleepCalls != 1 {
		t.Fatalf("expected sleep to be called")
	}
}

func TestRunLoopHandlesContextCancel(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{}
	store := &fakeStore{state: state.DefaultState()}
	ticker := &fakeTicker{channel: make(chan time.Time)}

	agent, err := NewAgent(cfg, Options{Client: client, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	agent.newTicker = func(duration time.Duration) Ticker {
		return ticker
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()

	err = agent.runLoop(ctx, time.Second, func(ctx context.Context) error { return nil })

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestNewAgentUsesDefaultStore(t *testing.T) {
	tempDir := t.TempDir()
	cfg := config.Config{
		ServerURL:     "http://example.com",
		IdentityToken: "token",

		StatePath: filepath.Join(tempDir, "state.json"),
	}

	agentInstance, err := NewAgent(cfg, Options{})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if _, ok := agentInstance.store.(state.Store); !ok {
		t.Fatal("expected default store type")
	}
}

func TestNewAgentReturnsErrorOnStoreFailure(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	store := &fakeStore{err: errors.New("load")}

	_, err := NewAgent(cfg, Options{Store: store})

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestNewAgentLoopsExecute(t *testing.T) {
	tempDir := t.TempDir()
	cfg := config.Config{
		ServerURL:              "http://example.com",
		IdentityToken:          "token",
		StatePath:              filepath.Join(tempDir, "state.json"),
		PollIntervalSeconds:    1,
		MetricsIntervalSeconds: 1,
	}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()

	_ = agentInstance.metricsLoop(ctx)
	_ = agentInstance.controlLoop(ctx)
}

func TestRegisterUsesConfiguredHostname(t *testing.T) {
	cfg := config.Config{
		ServerURL:     "http://example.com",
		IdentityToken: "token",
		Hostname:      "config-host",
	}
	client := &fakeClient{}
	store := &fakeStore{state: state.DefaultState()}
	hostnameCalled := false

	agentInstance, err := NewAgent(cfg, Options{
		Client:   client,
		Store:    store,
		Hostname: func() (string, error) { hostnameCalled = true; return "ignored", nil },
	})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agentInstance.register(context.Background())

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if hostnameCalled {
		t.Fatal("expected hostname helper not to be called")
	}
	if client.registerPayload.Hostname != "config-host" {
		t.Fatalf("expected hostname to be config-host")
	}
}

func TestRegisterReturnsErrorOnHostnameFailure(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token"}
	client := &fakeClient{}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{
		Client:   client,
		Store:    store,
		Hostname: func() (string, error) { return "", errors.New("fail") },
	})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agentInstance.register(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestResolveHostnameHandlesError(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token"}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{
		Store:    store,
		Hostname: func() (string, error) { return "", errors.New("fail") },
	})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	_, err = agentInstance.resolveHostname()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestResolveHostnameUsesHostnameHelper(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token"}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{
		Store:    store,
		Hostname: func() (string, error) { return "derived-host", nil },
	})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	hostname, err := agentInstance.resolveHostname()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if hostname != "derived-host" {
		t.Fatalf("expected derived host, got %s", hostname)
	}
}

func TestCurrentHostnameUsesCachedValue(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token"}
	store := &fakeStore{state: state.DefaultState()}
	hostnameCalled := false

	agentInstance, err := NewAgent(cfg, Options{
		Store: store,
		Hostname: func() (string, error) {
			hostnameCalled = true
			return "", errors.New("fail")
		},
	})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	agentInstance.hostnameValue = "cached-host"

	hostname, err := agentInstance.currentHostname()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if hostname != "cached-host" {
		t.Fatalf("expected cached hostname, got %s", hostname)
	}
	if hostnameCalled {
		t.Fatal("expected hostname helper not to be called")
	}
}

func TestRunMetricsOnceWithoutLastUpdateAt(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{}
	collector := &fakeCollector{snapshot: metrics.Snapshot{CPUPercent: 5}}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{Client: client, Collector: collector, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agentInstance.runMetricsOnce(context.Background())

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if client.metricsPayload.LastUpdateAt != "" {
		t.Fatalf("expected empty last update at")
	}
}

func TestRunMetricsOnceReturnsErrorOnHostnameFailure(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token"}
	client := &fakeClient{}
	collector := &fakeCollector{snapshot: metrics.Snapshot{CPUPercent: 5}}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{
		Client:    client,
		Collector: collector,
		Store:     store,
		Hostname:  func() (string, error) { return "", errors.New("fail") },
	})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agentInstance.runMetricsOnce(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunControlOnceHandlesExecutorError(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	job := jobs.Job{
		ID:          "job-1",
		Type:        jobs.JobTypeRunCommand,
		Spec:        map[string]interface{}{"command": "echo ok"},
		ExecutionID: "exec",
	}
	payload, err := jobs.BuildJobPayload(job)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	signature, err := jobs.SignPayload(payload, jobs.DeriveSigningSecret("token"))
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	client := &fakeClient{job: &api.Job{ID: "job-1", Type: job.Type, Spec: job.Spec, ExecutionID: job.ExecutionID, Signature: signature}}
	executor := &fakeExecutor{err: errors.New("exec")}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{Client: client, Executor: executor, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agentInstance.runControlOnce(context.Background())

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if client.completePayload.Status != jobs.StatusFailed {
		t.Fatalf("expected failed status to be sent")
	}
	if client.completePayload.Hostname != "agent-1" {
		t.Fatalf("expected hostname to be set on failed completion")
	}
}

func TestRunControlOnceReturnsErrorOnFailJobCompletion(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	job := jobs.Job{
		ID:          "job-1",
		Type:        jobs.JobTypeRunCommand,
		Spec:        map[string]interface{}{"command": "echo ok"},
		ExecutionID: "exec",
	}
	payload, err := jobs.BuildJobPayload(job)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	signature, err := jobs.SignPayload(payload, jobs.DeriveSigningSecret("token"))
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	client := &fakeClient{
		job:         &api.Job{ID: "job-1", Type: job.Type, Spec: job.Spec, ExecutionID: job.ExecutionID, Signature: signature},
		completeErr: errors.New("complete"),
	}
	executor := &fakeExecutor{err: errors.New("exec")}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{Client: client, Executor: executor, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agentInstance.runControlOnce(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunControlOnceReturnsErrorOnCompleteFailure(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	job := jobs.Job{
		ID:          "job-1",
		Type:        jobs.JobTypeRunCommand,
		Spec:        map[string]interface{}{"command": "echo ok"},
		ExecutionID: "exec",
	}
	payload, err := jobs.BuildJobPayload(job)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	signature, err := jobs.SignPayload(payload, jobs.DeriveSigningSecret("token"))
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	client := &fakeClient{
		job:         &api.Job{ID: "job-1", Type: job.Type, Spec: job.Spec, ExecutionID: job.ExecutionID, Signature: signature},
		completeErr: errors.New("complete"),
	}
	executor := &fakeExecutor{result: jobs.Result{Status: jobs.StatusCompleted}}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{Client: client, Executor: executor, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agentInstance.runControlOnce(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunControlOnceReturnsErrorOnHeartbeatFailure(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{heartbeatErr: errors.New("heartbeat")}
	executor := &fakeExecutor{result: jobs.Result{Status: jobs.StatusCompleted}}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{Client: client, Executor: executor, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agentInstance.runControlOnce(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunControlOnceReturnsErrorOnPollFailure(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{pollErr: errors.New("poll")}
	executor := &fakeExecutor{result: jobs.Result{Status: jobs.StatusCompleted}}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{Client: client, Executor: executor, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}

	err = agentInstance.runControlOnce(context.Background())

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestVerifyJobHandlesSignatureMismatch(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{Client: client, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	jobPayload := &api.Job{
		ID:          "job-1",
		Type:        jobs.JobTypeRunCommand,
		Spec:        map[string]interface{}{"command": "echo ok"},
		ExecutionID: "exec",
		Signature:   "deadbeef",
	}

	_, err = agentInstance.verifyJob(jobPayload)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestVerifyJobReturnsErrorWhenExecutionIDMissing(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{Client: client, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	jobPayload := &api.Job{
		ID:        "job-1",
		Type:      jobs.JobTypeRunCommand,
		Spec:      map[string]interface{}{"command": "echo ok"},
		Signature: "deadbeef",
	}

	_, err = agentInstance.verifyJob(jobPayload)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestVerifyJobReturnsErrorOnInvalidPayload(t *testing.T) {
	cfg := config.Config{ServerURL: "http://example.com", IdentityToken: "token", Hostname: "agent-1"}
	client := &fakeClient{}
	store := &fakeStore{state: state.DefaultState()}

	agentInstance, err := NewAgent(cfg, Options{Client: client, Store: store})
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	jobPayload := &api.Job{
		ID:          "job-1",
		Type:        jobs.JobTypeRunCommand,
		Spec:        map[string]interface{}{"bad": math.Inf(1)},
		ExecutionID: "exec",
		Signature:   "deadbeef",
	}

	_, err = agentInstance.verifyJob(jobPayload)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestWaitForExitReturnsMetricsError(t *testing.T) {
	agentInstance := &Agent{}
	metricsErr := make(chan error, 1)
	controlErr := make(chan error, 1)
	metricsErr <- errors.New("metrics")

	err := agentInstance.waitForExit(context.Background(), metricsErr, controlErr)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestWaitForExitReturnsControlError(t *testing.T) {
	agentInstance := &Agent{}
	metricsErr := make(chan error, 1)
	controlErr := make(chan error, 1)
	controlErr <- errors.New("control")

	err := agentInstance.waitForExit(context.Background(), metricsErr, controlErr)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunLoopHandlesSuccess(t *testing.T) {
	agentInstance := &Agent{}
	ticker := &fakeTicker{channel: make(chan time.Time, 1)}
	agentInstance.newTicker = func(duration time.Duration) Ticker { return ticker }
	agentInstance.sleep = func(ctx context.Context, delay time.Duration) bool { return false }
	ctx, cancel := context.WithCancel(context.Background())
	done := make(chan error, 1)

	go func() {
		done <- agentInstance.runLoop(ctx, time.Second, func(ctx context.Context) error {
			cancel()
			return nil
		})
	}()
	ticker.channel <- time.Now()

	err := <-done

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunLoopReturnsContextErrorOnSleepFailure(t *testing.T) {
	agentInstance := &Agent{}
	ticker := &fakeTicker{channel: make(chan time.Time, 1)}
	agentInstance.newTicker = func(duration time.Duration) Ticker { return ticker }
	agentInstance.sleep = func(ctx context.Context, delay time.Duration) bool { return false }
	ctx, cancel := context.WithCancel(context.Background())
	done := make(chan error, 1)

	go func() {
		done <- agentInstance.runLoop(ctx, time.Second, func(ctx context.Context) error {
			cancel()
			return errors.New("fail")
		})
	}()
	ticker.channel <- time.Now()

	err := <-done

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestNewTimeTickerProvidesChannel(t *testing.T) {
	ticker := newTimeTicker(0)

	if ticker.C() == nil {
		t.Fatal("expected channel")
	}
	ticker.Stop()
}

func TestDefaultSleepBehavesWithContext(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()

	if defaultSleep(ctx, time.Second) {
		t.Fatal("expected sleep to return false")
	}

	if !defaultSleep(context.Background(), time.Millisecond) {
		t.Fatal("expected sleep to return true")
	}
}

func TestAgentString(t *testing.T) {
	agentInstance := &Agent{config: config.Config{Hostname: "host"}}

	if agentInstance.String() == "" {
		t.Fatal("expected non-empty string")
	}
}
