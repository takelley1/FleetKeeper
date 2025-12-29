// Path: simplectl_agent/internal/metrics/collector_test.go
// Description: Validate metrics collection logic for the Simplectl agent.
package metrics

import (
	"errors"
	"testing"
)

type fakeReader struct {
	responses map[string][]string
	errPath   string
}

func (reader *fakeReader) ReadFile(path string) ([]byte, error) {
	if path == reader.errPath {
		return nil, errors.New("read error")
	}
	entries := reader.responses[path]
	if len(entries) == 0 {
		return nil, errors.New("missing response")
	}
	reader.responses[path] = entries[1:]
	return []byte(entries[0]), nil
}

type fakeStatfs struct {
	total uint64
	free  uint64
	err   error
}

func (stat *fakeStatfs) Statfs(path string) (FSStats, error) {
	if stat.err != nil {
		return FSStats{}, stat.err
	}
	return FSStats{TotalBytes: stat.total, FreeBytes: stat.free}, nil
}

type fakeChecker struct {
	results map[string]bool
	err     error
}

func (checker *fakeChecker) Check(names []string) (map[string]bool, error) {
	if checker.err != nil {
		return nil, checker.err
	}
	return checker.results, nil
}

type fakeUpdateCounter struct {
	count int
	err   error
}

func (counter *fakeUpdateCounter) CountPendingUpdates() (int, error) {
	if counter.err != nil {
		return 0, counter.err
	}
	return counter.count, nil
}

type fakeVersionFetcher struct {
	versions map[string]string
	err      error
}

func (fetcher *fakeVersionFetcher) FetchVersions(names []string) (map[string]string, error) {
	if fetcher.err != nil {
		return nil, fetcher.err
	}
	return fetcher.versions, nil
}

func TestCollectReturnsMetrics(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat": {
				"cpu 10 0 0 90 0 0 0 0 0 0\n",
				"cpu 20 0 0 180 0 0 0 0 0 0\n",
			},
			"/proc/meminfo": {
				"MemTotal: 1000 kB\nMemAvailable: 200 kB\n",
				"MemTotal: 1000 kB\nMemAvailable: 200 kB\n",
			},
			"/proc/loadavg": {
				"0.50 0.20 0.10 1/123 456\n",
				"0.50 0.20 0.10 1/123 456\n",
			},
			"/proc/cpuinfo": {
				"processor : 0\nprocessor : 1\n",
				"processor : 0\nprocessor : 1\n",
			},
			"/etc/os-release": {
				"PRETTY_NAME=\"Ubuntu 24.04\"\n",
				"PRETTY_NAME=\"Ubuntu 24.04\"\n",
			},
			"/proc/diskstats": {
				"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n",
				"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n",
			},
		},
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	processChecker := &fakeChecker{results: map[string]bool{"nginx": true}}
	serviceChecker := &fakeChecker{results: map[string]bool{"sshd": false}}
	updateCounter := &fakeUpdateCounter{count: 3}
	versionFetcher := &fakeVersionFetcher{versions: map[string]string{"curl": "7.88.1"}}
	collector := &SystemCollector{
		reader:         reader,
		statfs:         statfs,
		processChecker: processChecker,
		serviceChecker: serviceChecker,
		processNames:   []string{"nginx"},
		serviceNames:   []string{"sshd"},
		updateCounter:  updateCounter,
		packageFetcher: versionFetcher,
		packageNames:   []string{"curl"},
	}

	first, err := collector.Collect()
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if first.CPUPercent != 0 {
		t.Fatalf("expected first CPU sample 0, got %f", first.CPUPercent)
	}

	second, err := collector.Collect()
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if second.CPUPercent != 10 {
		t.Fatalf("expected CPU percent 10, got %f", second.CPUPercent)
	}
	if second.MemoryPercent != 80 {
		t.Fatalf("expected memory percent 80, got %f", second.MemoryPercent)
	}
	if second.DiskPercent != 80 {
		t.Fatalf("expected disk percent 80, got %f", second.DiskPercent)
	}
	if second.Load1 != 0.5 {
		t.Fatalf("expected load 0.5, got %f", second.Load1)
	}
	if second.ProcessHealth["nginx"] != true {
		t.Fatalf("expected nginx process to be healthy")
	}
	if second.ServiceStatus["sshd"] != false {
		t.Fatalf("expected sshd service to be unhealthy")
	}
	if second.PackagesPendingUpdates != 3 {
		t.Fatalf("expected pending updates 3, got %d", second.PackagesPendingUpdates)
	}
	if second.CPUCores != 2 {
		t.Fatalf("expected cpu cores 2, got %d", second.CPUCores)
	}
	if second.TotalMemoryBytes != 1024000 {
		t.Fatalf("expected total memory bytes, got %d", second.TotalMemoryBytes)
	}
	if second.DiskTotalBytes != 1000 {
		t.Fatalf("expected disk total bytes, got %d", second.DiskTotalBytes)
	}
	if second.DiskUsedBytes != 800 {
		t.Fatalf("expected disk used bytes, got %d", second.DiskUsedBytes)
	}
	if second.DiskReadBytes != 5120 {
		t.Fatalf("expected disk read bytes, got %d", second.DiskReadBytes)
	}
	if second.DiskWriteBytes != 10240 {
		t.Fatalf("expected disk write bytes, got %d", second.DiskWriteBytes)
	}
	if second.OSVersion != "Ubuntu 24.04" {
		t.Fatalf("expected os version, got %s", second.OSVersion)
	}
	if second.PackageVersions["curl"] != "7.88.1" {
		t.Fatalf("expected package version")
	}
}

func TestCollectUsesMemFreeFallback(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat":    {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
			"/proc/meminfo": {"MemTotal: 1000 kB\nMemFree: 100 kB\n"},
			"/proc/loadavg": {"0.20 0.10 0.05 1/123 456\n"},
			"/proc/cpuinfo": {"processor : 0\n"},
			"/etc/os-release": {
				"PRETTY_NAME=\"Ubuntu 24.04\"\n",
			},
			"/proc/diskstats": {"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n"},
		},
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{reader: reader, statfs: statfs}

	snapshot, err := collector.Collect()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if snapshot.MemoryPercent != 90 {
		t.Fatalf("expected memory percent 90, got %f", snapshot.MemoryPercent)
	}
}

func TestCollectSkipsChecksWhenNoNames(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat":    {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
			"/proc/meminfo": {"MemTotal: 1000 kB\nMemAvailable: 200 kB\n"},
			"/proc/loadavg": {"0.10 0.05 0.01 1/123 456\n"},
			"/proc/cpuinfo": {"processor : 0\nprocessor : 1\n"},
			"/etc/os-release": {
				"PRETTY_NAME=\"Ubuntu 24.04\"\n",
			},
			"/proc/diskstats": {"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n"},
		},
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{reader: reader, statfs: statfs}

	snapshot, err := collector.Collect()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if len(snapshot.ProcessHealth) != 0 {
		t.Fatalf("expected empty process health map")
	}
	if len(snapshot.ServiceStatus) != 0 {
		t.Fatalf("expected empty service status map")
	}
}

func TestCollectReturnsErrorOnReadFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat": {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
		},
		errPath: "/proc/meminfo",
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{reader: reader, statfs: statfs}

	_, err := collector.Collect()

	if err == nil {
		t.Fatal("expected error on read failure")
	}
}

func TestCollectReturnsErrorOnCheckerFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat":    {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
			"/proc/meminfo": {"MemTotal: 1000 kB\nMemAvailable: 200 kB\n"},
			"/proc/loadavg": {"0.10 0.05 0.01 1/123 456\n"},
			"/proc/cpuinfo": {"processor : 0\nprocessor : 1\n"},
			"/etc/os-release": {
				"PRETTY_NAME=\"Ubuntu 24.04\"\n",
			},
			"/proc/diskstats": {"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n"},
		},
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{
		reader:         reader,
		statfs:         statfs,
		processChecker: &fakeChecker{err: errors.New("process")},
		processNames:   []string{"nginx"},
	}

	_, err := collector.Collect()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestCollectReturnsErrorOnUpdateCounterFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat":    {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
			"/proc/meminfo": {"MemTotal: 1000 kB\nMemAvailable: 200 kB\n"},
			"/proc/loadavg": {"0.10 0.05 0.01 1/123 456\n"},
			"/proc/cpuinfo": {"processor : 0\n"},
			"/etc/os-release": {
				"PRETTY_NAME=\"Ubuntu 24.04\"\n",
			},
			"/proc/diskstats": {"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n"},
		},
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{
		reader:        reader,
		statfs:        statfs,
		updateCounter: &fakeUpdateCounter{err: errors.New("updates")},
	}

	_, err := collector.Collect()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestCollectReturnsErrorOnCPUFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/meminfo": {"MemTotal: 1000 kB\nMemAvailable: 200 kB\n"},
			"/proc/loadavg": {"0.10 0.05 0.01 1/123 456\n"},
		},
		errPath: "/proc/stat",
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{reader: reader, statfs: statfs}

	_, err := collector.Collect()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestCollectReturnsErrorOnDiskFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat":    {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
			"/proc/meminfo": {"MemTotal: 1000 kB\nMemAvailable: 200 kB\n"},
			"/proc/loadavg": {"0.10 0.05 0.01 1/123 456\n"},
			"/proc/cpuinfo": {"processor : 0\n"},
			"/etc/os-release": {
				"PRETTY_NAME=\"Ubuntu 24.04\"\n",
			},
			"/proc/diskstats": {"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n"},
		},
	}
	statfs := &fakeStatfs{err: errors.New("disk")}
	collector := &SystemCollector{reader: reader, statfs: statfs}

	_, err := collector.Collect()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestCollectReturnsErrorOnLoadFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat":    {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
			"/proc/meminfo": {"MemTotal: 1000 kB\nMemAvailable: 200 kB\n"},
			"/proc/cpuinfo": {"processor : 0\n"},
			"/etc/os-release": {
				"PRETTY_NAME=\"Ubuntu 24.04\"\n",
			},
			"/proc/diskstats": {"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n"},
		},
		errPath: "/proc/loadavg",
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{reader: reader, statfs: statfs}

	_, err := collector.Collect()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestCollectReturnsErrorOnServiceCheckerFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat":    {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
			"/proc/meminfo": {"MemTotal: 1000 kB\nMemAvailable: 200 kB\n"},
			"/proc/loadavg": {"0.10 0.05 0.01 1/123 456\n"},
			"/proc/cpuinfo": {"processor : 0\n"},
			"/etc/os-release": {
				"PRETTY_NAME=\"Ubuntu 24.04\"\n",
			},
			"/proc/diskstats": {"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n"},
		},
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{
		reader:         reader,
		statfs:         statfs,
		serviceChecker: &fakeChecker{err: errors.New("service")},
		serviceNames:   []string{"sshd"},
	}

	_, err := collector.Collect()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestReadCPUPercentHandlesNegativeDelta(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat": {"cpu 1 0 0 1 0 0 0 0 0 0\n"},
		},
	}
	collector := &SystemCollector{reader: reader}
	collector.lastCPU = cpuStats{total: 2, idle: 1}

	value, err := collector.readCPUPercent()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if value != 0 {
		t.Fatalf("expected CPU percent 0, got %f", value)
	}
}

func TestReadCPUPercentHandlesNegativeUsage(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat": {"cpu 1 0 0 200 0 0 0 0 0 0\n"},
		},
	}
	collector := &SystemCollector{reader: reader}
	collector.lastCPU = cpuStats{total: 100, idle: 0}

	value, err := collector.readCPUPercent()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if value != 0 {
		t.Fatalf("expected CPU percent 0, got %f", value)
	}
}

func TestReadCPUPercentReturnsErrorOnReadFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{},
		errPath:   "/proc/stat",
	}
	collector := &SystemCollector{reader: reader}

	_, err := collector.readCPUPercent()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestReadCPUStatsReturnsErrorWhenMissing(t *testing.T) {
	reader := &fakeReader{responses: map[string][]string{"/proc/stat": {"intr 1\n"}}}
	collector := &SystemCollector{reader: reader}

	_, err := collector.readCPUStats()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestParseCPUStatLineReturnsErrorOnShortLine(t *testing.T) {
	_, err := parseCPUStatLine("cpu 1 2")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestParseCPUStatLineReturnsErrorOnBadValue(t *testing.T) {
	_, err := parseCPUStatLine("cpu a b c d e")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestParseCPUStatLineHandlesIOWait(t *testing.T) {
	stats, err := parseCPUStatLine("cpu 1 2 3 4 5 6")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if stats.idle != 9 {
		t.Fatalf("expected idle with iowait, got %d", stats.idle)
	}
}

func TestParseCPUStatLineWithoutIOWait(t *testing.T) {
	stats, err := parseCPUStatLine("cpu 1 2 3 4")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if stats.idle != 4 {
		t.Fatalf("expected idle to match, got %d", stats.idle)
	}
}

func TestParseCPUStatLineReturnsErrorOnBadIOWait(t *testing.T) {
	_, err := parseCPUStatLine("cpu 1 2 3 4 5 bad")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestParseCPUStatLineReturnsErrorOnIdleValue(t *testing.T) {
	_, err := parseCPUStatLine("cpu 1 2 3 bad 5")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestReadMemoryPercentReturnsErrorOnMissingTotal(t *testing.T) {
	reader := &fakeReader{responses: map[string][]string{"/proc/meminfo": {"MemAvailable: 10 kB\n"}}}
	collector := &SystemCollector{reader: reader}

	_, err := collector.readMemoryPercent()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestParseMeminfoReturnsErrorOnBadValue(t *testing.T) {
	_, _, err := parseMeminfo("MemTotal: not-a-number kB\n")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestReadDiskPercentHandlesZeroTotal(t *testing.T) {
	collector := &SystemCollector{statfs: &fakeStatfs{total: 0, free: 0}}

	value, err := collector.readDiskPercent()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if value != 0 {
		t.Fatalf("expected disk percent 0, got %f", value)
	}
}

func TestReadDiskPercentReturnsErrorOnFailure(t *testing.T) {
	collector := &SystemCollector{statfs: &fakeStatfs{err: errors.New("statfs")}}

	_, err := collector.readDiskPercent()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestReadLoadAvgReturnsErrorOnEmpty(t *testing.T) {
	reader := &fakeReader{responses: map[string][]string{"/proc/loadavg": {""}}}
	collector := &SystemCollector{reader: reader}

	_, err := collector.readLoadAvg()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestReadLoadAvgReturnsErrorOnBadValue(t *testing.T) {
	reader := &fakeReader{responses: map[string][]string{"/proc/loadavg": {"not-a-number"}}}
	collector := &SystemCollector{reader: reader}

	_, err := collector.readLoadAvg()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestOSStatfsProviderReturnsErrorOnInvalidPath(t *testing.T) {
	_, err := osStatfsProvider{}.Statfs("/no/such/path")

	if err == nil {
		t.Fatal("expected error")
	}
}
