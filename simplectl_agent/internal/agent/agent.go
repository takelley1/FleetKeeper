// Path: simplectl_agent/internal/agent/agent.go
// Description: Coordinate registration, metrics, and job execution loops.
package agent

import (
	"context"
	"errors"
	"fmt"
	"os"
	"time"

	"simplectl-agent/internal/api"
	"simplectl-agent/internal/backoff"
	"simplectl-agent/internal/config"
	"simplectl-agent/internal/jobs"
	"simplectl-agent/internal/metrics"
	"simplectl-agent/internal/state"
)

// APIClient describes required API client methods.
type APIClient interface {
	Register(context.Context, api.RegisterPayload) error
	Heartbeat(context.Context, api.HeartbeatPayload) error
	SendMetrics(context.Context, api.MetricsPayload) error
	PollJob(context.Context, string) (*api.Job, error)
	AckJob(context.Context, string, string) error
	AppendJobLog(context.Context, string, string, string) error
	CompleteJob(context.Context, string, api.CompletePayload) error
}

// MetricsCollector gathers host metrics.
type MetricsCollector interface {
	Collect() (metrics.Snapshot, error)
}

// JobExecutor executes jobs locally.
type JobExecutor interface {
	Execute(context.Context, jobs.Job) (jobs.Result, error)
}

// StateStore persists agent state.
type StateStore interface {
	Load() (state.State, error)
	Save(state.State) error
}

// Ticker exposes a tick channel for scheduling.
type Ticker interface {
	C() <-chan time.Time
	Stop()
}

// Options overrides agent dependencies.
type Options struct {
	Client    APIClient
	Collector MetricsCollector
	Executor  JobExecutor
	Store     StateStore
	Sleep     func(context.Context, time.Duration) bool
	NewTicker func(time.Duration) Ticker
	Hostname  func() (string, error)
	Now       func() time.Time
}

// Agent coordinates agent loops and state.
type Agent struct {
	config        config.Config
	client        APIClient
	collector     MetricsCollector
	executor      JobExecutor
	store         StateStore
	state         state.State
	sleep         func(context.Context, time.Duration) bool
	newTicker     func(time.Duration) Ticker
	hostname      func() (string, error)
	now           func() time.Time
	metricsLoop   func(context.Context) error
	controlLoop   func(context.Context) error
	hostnameValue string
}

// NewAgent constructs an Agent with optional overrides.
func NewAgent(cfg config.Config, opts Options) (*Agent, error) {
	applied := applyDefaults(cfg, opts)
	loadedState, err := applied.Store.Load()
	if err != nil {
		return nil, err
	}
	agent := &Agent{
		config:    cfg,
		client:    applied.Client,
		collector: applied.Collector,
		executor:  applied.Executor,
		store:     applied.Store,
		state:     loadedState,
		sleep:     applied.Sleep,
		newTicker: applied.NewTicker,
		hostname:  applied.Hostname,
		now:       applied.Now,
	}
	agent.metricsLoop = func(ctx context.Context) error {
		interval := time.Duration(cfg.MetricsIntervalSeconds) * time.Second
		return agent.runLoop(ctx, interval, agent.runMetricsOnce)
	}
	agent.controlLoop = func(ctx context.Context) error {
		interval := time.Duration(cfg.PollIntervalSeconds) * time.Second
		return agent.runLoop(ctx, interval, agent.runControlOnce)
	}
	return agent, nil
}

// Run executes the agent loops until termination.
func (agent *Agent) Run(ctx context.Context) error {
	if err := agent.register(ctx); err != nil {
		return err
	}
	metricsErr := make(chan error, 1)
	controlErr := make(chan error, 1)
	go func() {
		metricsErr <- agent.metricsLoop(ctx)
	}()
	go func() {
		controlErr <- agent.controlLoop(ctx)
	}()
	return agent.waitForExit(ctx, metricsErr, controlErr)
}

func applyDefaults(cfg config.Config, opts Options) Options {
	if opts.Client == nil {
		opts.Client = api.NewClient(cfg.ServerURL, cfg.IdentityToken, nil)
	}
	if opts.Collector == nil {
		opts.Collector = metrics.NewSystemCollector(
			cfg.ProcessNames,
			cfg.ServiceNames,
			cfg.PackageNames,
		)
	}
	if opts.Executor == nil {
		opts.Executor = jobs.NewExecutor(nil, nil)
	}
	if opts.Store == nil {
		opts.Store = state.Store{Path: cfg.StatePath}
	}
	if opts.Sleep == nil {
		opts.Sleep = defaultSleep
	}
	if opts.NewTicker == nil {
		opts.NewTicker = newTimeTicker
	}
	if opts.Hostname == nil {
		opts.Hostname = os.Hostname
	}
	if opts.Now == nil {
		opts.Now = time.Now
	}
	return opts
}

func (agent *Agent) register(ctx context.Context) error {
	hostname, err := agent.resolveHostname()
	if err != nil {
		return err
	}
	agent.hostnameValue = hostname
	payload := api.RegisterPayload{
		Hostname:     hostname,
		Environment:  agent.config.Environment,
		AgentVersion: agent.config.AgentVersion,
	}
	return agent.client.Register(ctx, payload)
}

func (agent *Agent) resolveHostname() (string, error) {
	if agent.config.Hostname != "" {
		return agent.config.Hostname, nil
	}
	hostname, err := agent.hostname()
	if err != nil {
		return "unknown", err
	}
	return hostname, nil
}

func (agent *Agent) runMetricsOnce(ctx context.Context) error {
	snapshot, err := agent.collector.Collect()
	if err != nil {
		return err
	}
	hostname, err := agent.currentHostname()
	if err != nil {
		return err
	}
	payload := api.MetricsPayload{
		Hostname:               hostname,
		CPUPercent:             snapshot.CPUPercent,
		MemoryPercent:          snapshot.MemoryPercent,
		DiskPercent:            snapshot.DiskPercent,
		Load1:                  snapshot.Load1,
		PackagesPendingUpdates: snapshot.PackagesPendingUpdates,
		CPUCores:               snapshot.CPUCores,
		TotalMemoryBytes:       snapshot.TotalMemoryBytes,
		DiskTotalBytes:         snapshot.DiskTotalBytes,
		DiskUsedBytes:          snapshot.DiskUsedBytes,
		DiskReadBytes:          snapshot.DiskReadBytes,
		DiskWriteBytes:         snapshot.DiskWriteBytes,
		OSVersion:              snapshot.OSVersion,
		PackageVersions:        snapshot.PackageVersions,
		ProcessHealth:          snapshot.ProcessHealth,
		ServiceStatus:          snapshot.ServiceStatus,
		AgentVersion:           agent.config.AgentVersion,
		LastUpdateAt:           agent.lastUpdateAt(),
	}
	return agent.client.SendMetrics(ctx, payload)
}

func (agent *Agent) runControlOnce(ctx context.Context) error {
	hostname, err := agent.currentHostname()
	if err != nil {
		return err
	}
	if err := agent.client.Heartbeat(
		ctx,
		api.HeartbeatPayload{Hostname: hostname, Status: "online"},
	); err != nil {
		return err
	}
	jobPayload, err := agent.client.PollJob(ctx, hostname)
	if err != nil {
		return err
	}
	if jobPayload == nil {
		return nil
	}
	verifiedJob, err := agent.verifyJob(jobPayload)
	if err != nil {
		return err
	}
	if err := agent.client.AckJob(ctx, jobPayload.ID, hostname); err != nil {
		return err
	}
	result, err := agent.executor.Execute(ctx, verifiedJob)
	if err != nil {
		return agent.failJob(ctx, jobPayload.ID, hostname, err)
	}
	if err := agent.streamLogs(ctx, jobPayload.ID, hostname, result.Logs); err != nil {
		return err
	}
	completePayload := api.CompletePayload{
		Hostname:     hostname,
		Status:       result.Status,
		ExitCode:     result.ExitCode,
		Evidence:     result.Evidence,
		ErrorMessage: result.ErrorMessage,
	}
	if err := agent.client.CompleteJob(ctx, jobPayload.ID, completePayload); err != nil {
		return err
	}
	agent.updateState(jobPayload.ID, result)
	return agent.store.Save(agent.state)
}

func (agent *Agent) verifyJob(jobPayload *api.Job) (jobs.Job, error) {
	job := jobs.Job{
		ID:          jobPayload.ID,
		Type:        jobPayload.Type,
		Spec:        jobPayload.Spec,
		ExecutionID: jobPayload.ExecutionID,
	}
	payload, err := jobs.BuildJobPayload(job)
	if err != nil {
		return jobs.Job{}, err
	}
	signingSecret := jobs.DeriveSigningSecret(agent.config.IdentityToken)
	valid, err := jobs.VerifySignature(payload, jobPayload.Signature, signingSecret)
	if err != nil {
		return jobs.Job{}, err
	}
	if !valid {
		return jobs.Job{}, errors.New("invalid job signature")
	}
	return job, nil
}

func (agent *Agent) streamLogs(
	ctx context.Context,
	jobID string,
	hostname string,
	logs []string,
) error {
	for _, line := range logs {
		if err := agent.client.AppendJobLog(ctx, jobID, hostname, line); err != nil {
			return err
		}
	}
	return nil
}

func (agent *Agent) failJob(
	ctx context.Context,
	jobID string,
	hostname string,
	err error,
) error {
	payload := api.CompletePayload{
		Hostname:     hostname,
		Status:       jobs.StatusFailed,
		ExitCode:     1,
		ErrorMessage: err.Error(),
	}
	return agent.client.CompleteJob(ctx, jobID, payload)
}

func (agent *Agent) updateState(jobID string, result jobs.Result) {
	agent.state.LastJobID = jobID
	agent.state.LastJobStatus = result.Status
	agent.state.LastExitCode = result.ExitCode
	if result.Status == jobs.StatusCompleted {
		agent.state.LastUpdateAt = agent.now()
	}
}

func (agent *Agent) lastUpdateAt() string {
	if agent.state.LastUpdateAt.IsZero() {
		return ""
	}
	return agent.state.LastUpdateAt.Format(time.RFC3339)
}

func (agent *Agent) currentHostname() (string, error) {
	if agent.hostnameValue != "" {
		return agent.hostnameValue, nil
	}
	return agent.resolveHostname()
}

func (agent *Agent) runLoop(
	ctx context.Context,
	interval time.Duration,
	run func(context.Context) error,
) error {
	ticker := agent.newTicker(interval)
	defer ticker.Stop()
	retry := backoff.New(time.Second, interval)
	for {
		if err := agent.waitForTick(ctx, ticker); err != nil {
			return err
		}
		if err := run(ctx); err != nil {
			delay := retry.Next()
			if !agent.sleep(ctx, delay) {
				return ctx.Err()
			}
			continue
		}
		retry.Reset()
	}
}

func (agent *Agent) waitForTick(ctx context.Context, ticker Ticker) error {
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-ticker.C():
		return nil
	}
}

func (agent *Agent) waitForExit(
	ctx context.Context,
	metricsErr <-chan error,
	controlErr <-chan error,
) error {
	select {
	case err := <-metricsErr:
		return err
	case err := <-controlErr:
		return err
	case <-ctx.Done():
		return ctx.Err()
	}
}

type timeTicker struct {
	ticker *time.Ticker
}

func (ticker timeTicker) C() <-chan time.Time {
	return ticker.ticker.C
}

func (ticker timeTicker) Stop() {
	ticker.ticker.Stop()
}

func newTimeTicker(interval time.Duration) Ticker {
	if interval <= 0 {
		interval = time.Second
	}
	return timeTicker{ticker: time.NewTicker(interval)}
}

func defaultSleep(ctx context.Context, delay time.Duration) bool {
	timer := time.NewTimer(delay)
	defer timer.Stop()
	select {
	case <-ctx.Done():
		return false
	case <-timer.C:
		return true
	}
}

func (agent *Agent) String() string {
	return fmt.Sprintf("agent %s", agent.config.Hostname)
}
