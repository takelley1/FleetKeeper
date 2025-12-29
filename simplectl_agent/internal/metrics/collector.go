// Path: simplectl_agent/internal/metrics/collector.go
// Description: Collect CPU, memory, disk, and health metrics for the agent.
package metrics

import (
	"fmt"
	"os"
	"strconv"
	"strings"
	"syscall"
)

// Snapshot holds the collected metrics data.
type Snapshot struct {
	CPUPercent             float64
	MemoryPercent          float64
	DiskPercent            float64
	Load1                  float64
	PackagesPendingUpdates int
	CPUCores               int
	TotalMemoryBytes       uint64
	DiskTotalBytes         uint64
	DiskUsedBytes          uint64
	DiskReadBytes          uint64
	DiskWriteBytes         uint64
	OSVersion              string
	PackageVersions        map[string]string
	ProcessHealth          map[string]bool
	ServiceStatus          map[string]bool
}

// FileReader reads file contents from disk.
type FileReader interface {
	ReadFile(path string) ([]byte, error)
}

// StatfsProvider returns filesystem statistics.
type StatfsProvider interface {
	Statfs(path string) (FSStats, error)
}

// Checker evaluates health status for named entities.
type Checker interface {
	Check(names []string) (map[string]bool, error)
}

// PackageUpdateCounter reports pending package updates.
type PackageUpdateCounter interface {
	CountPendingUpdates() (int, error)
}

// PackageVersionFetcher reports versions for named packages.
type PackageVersionFetcher interface {
	FetchVersions(names []string) (map[string]string, error)
}

// FSStats captures filesystem totals.
type FSStats struct {
	TotalBytes uint64
	FreeBytes  uint64
}

// SystemCollector gathers metrics from the local system.
type SystemCollector struct {
	reader         FileReader
	statfs         StatfsProvider
	processChecker Checker
	serviceChecker Checker
	updateCounter  PackageUpdateCounter
	packageFetcher PackageVersionFetcher
	processNames   []string
	serviceNames   []string
	packageNames   []string
	lastCPU        cpuStats
}

type cpuStats struct {
	total uint64
	idle  uint64
}

// NewSystemCollector constructs a collector with OS-backed dependencies.
func NewSystemCollector(
	processNames []string,
	serviceNames []string,
	packageNames []string,
) *SystemCollector {
	return &SystemCollector{
		reader:         osFileReader{},
		statfs:         osStatfsProvider{},
		processChecker: ProcChecker{reader: osFileReader{}, lister: osDirLister{}},
		serviceChecker: ServiceChecker{runner: SystemCommandRunner{}},
		updateCounter:  AptUpdateCounter{runner: SystemCommandRunner{}, lookup: execPathLookup{}},
		packageFetcher: DpkgPackageVersionFetcher{
			runner: SystemCommandRunner{},
			lookup: execPathLookup{},
		},
		processNames: processNames,
		serviceNames: serviceNames,
		packageNames: packageNames,
	}
}

// Collect gathers a metrics snapshot from the system.
func (collector *SystemCollector) Collect() (Snapshot, error) {
	cpuPercent, err := collector.readCPUPercent()
	if err != nil {
		return Snapshot{}, err
	}
	memoryPercent, totalMemoryBytes, err := collector.readMemoryStats()
	if err != nil {
		return Snapshot{}, err
	}
	diskPercent, diskTotalBytes, diskUsedBytes, err := collector.readDiskUsage()
	if err != nil {
		return Snapshot{}, err
	}
	load1, err := collector.readLoadAvg()
	if err != nil {
		return Snapshot{}, err
	}
	cpuCores, err := collector.readCPUCores()
	if err != nil {
		return Snapshot{}, err
	}
	osVersion, err := collector.readOSVersion()
	if err != nil {
		return Snapshot{}, err
	}
	diskReadBytes, diskWriteBytes, err := collector.readDiskIOBytes()
	if err != nil {
		return Snapshot{}, err
	}
	processes, err := collector.checkEntities(collector.processChecker, collector.processNames)
	if err != nil {
		return Snapshot{}, err
	}
	services, err := collector.checkEntities(collector.serviceChecker, collector.serviceNames)
	if err != nil {
		return Snapshot{}, err
	}
	pendingUpdates, err := collector.readPendingUpdates()
	if err != nil {
		return Snapshot{}, err
	}
	packageVersions, err := collector.fetchPackageVersions()
	if err != nil {
		return Snapshot{}, err
	}
	return Snapshot{
		CPUPercent:             cpuPercent,
		MemoryPercent:          memoryPercent,
		DiskPercent:            diskPercent,
		Load1:                  load1,
		PackagesPendingUpdates: pendingUpdates,
		CPUCores:               cpuCores,
		TotalMemoryBytes:       totalMemoryBytes,
		DiskTotalBytes:         diskTotalBytes,
		DiskUsedBytes:          diskUsedBytes,
		DiskReadBytes:          diskReadBytes,
		DiskWriteBytes:         diskWriteBytes,
		OSVersion:              osVersion,
		PackageVersions:        packageVersions,
		ProcessHealth:          processes,
		ServiceStatus:          services,
	}, nil
}

func (collector *SystemCollector) fetchPackageVersions() (map[string]string, error) {
	if collector.packageFetcher == nil || len(collector.packageNames) == 0 {
		return map[string]string{}, nil
	}
	return collector.packageFetcher.FetchVersions(collector.packageNames)
}

func (collector *SystemCollector) readPendingUpdates() (int, error) {
	if collector.updateCounter == nil {
		return 0, nil
	}
	return collector.updateCounter.CountPendingUpdates()
}

func (collector *SystemCollector) readCPUPercent() (float64, error) {
	stats, err := collector.readCPUStats()
	if err != nil {
		return 0, err
	}
	if collector.lastCPU.total == 0 {
		collector.lastCPU = stats
		return 0, nil
	}
	totalDelta := float64(stats.total - collector.lastCPU.total)
	idleDelta := float64(stats.idle - collector.lastCPU.idle)
	collector.lastCPU = stats
	if totalDelta <= 0 {
		return 0, nil
	}
	usage := (totalDelta - idleDelta) / totalDelta * 100
	if usage < 0 {
		return 0, nil
	}
	return usage, nil
}

func (collector *SystemCollector) readCPUStats() (cpuStats, error) {
	raw, err := collector.reader.ReadFile("/proc/stat")
	if err != nil {
		return cpuStats{}, err
	}
	for _, line := range strings.Split(string(raw), "\n") {
		if strings.HasPrefix(line, "cpu ") {
			return parseCPUStatLine(line)
		}
	}
	return cpuStats{}, fmt.Errorf("cpu stats not found")
}

func parseCPUStatLine(line string) (cpuStats, error) {
	fields := strings.Fields(line)
	if len(fields) < 5 {
		return cpuStats{}, fmt.Errorf("invalid cpu stat line")
	}
	var total uint64
	values := make([]uint64, 0, len(fields)-1)
	for _, field := range fields[1:] {
		value, err := strconv.ParseUint(field, 10, 64)
		if err != nil {
			return cpuStats{}, err
		}
		total += value
		values = append(values, value)
	}
	idle := values[3]
	if len(values) > 4 {
		idle += values[4]
	}
	return cpuStats{total: total, idle: idle}, nil
}

func (collector *SystemCollector) readMemoryPercent() (float64, error) {
	percent, _, err := collector.readMemoryStats()
	if err != nil {
		return 0, err
	}
	return percent, nil
}

func (collector *SystemCollector) readMemoryStats() (float64, uint64, error) {
	raw, err := collector.reader.ReadFile("/proc/meminfo")
	if err != nil {
		return 0, 0, err
	}
	totalKB, availableKB, err := parseMeminfo(string(raw))
	if err != nil {
		return 0, 0, err
	}
	used := totalKB - availableKB
	percent := float64(used) / float64(totalKB) * 100
	return percent, totalKB * 1024, nil
}

func parseMeminfo(raw string) (uint64, uint64, error) {
	var total uint64
	var available uint64
	for _, line := range strings.Split(raw, "\n") {
		fields := strings.Fields(line)
		if len(fields) < 2 {
			continue
		}
		value, err := strconv.ParseUint(fields[1], 10, 64)
		if err != nil {
			return 0, 0, err
		}
		switch fields[0] {
		case "MemTotal:":
			total = value
		case "MemAvailable:":
			available = value
		case "MemFree:":
			if available == 0 {
				available = value
			}
		}
	}
	if total == 0 {
		return 0, 0, fmt.Errorf("mem total missing")
	}
	return total, available, nil
}

func (collector *SystemCollector) readDiskPercent() (float64, error) {
	percent, _, _, err := collector.readDiskUsage()
	if err != nil {
		return 0, err
	}
	return percent, nil
}

func (collector *SystemCollector) readDiskUsage() (float64, uint64, uint64, error) {
	stats, err := collector.statfs.Statfs("/")
	if err != nil {
		return 0, 0, 0, err
	}
	if stats.TotalBytes == 0 {
		return 0, 0, 0, nil
	}
	used := stats.TotalBytes - stats.FreeBytes
	percent := float64(used) / float64(stats.TotalBytes) * 100
	return percent, stats.TotalBytes, used, nil
}

func (collector *SystemCollector) readLoadAvg() (float64, error) {
	raw, err := collector.reader.ReadFile("/proc/loadavg")
	if err != nil {
		return 0, err
	}
	fields := strings.Fields(string(raw))
	if len(fields) == 0 {
		return 0, fmt.Errorf("load average missing")
	}
	return strconv.ParseFloat(fields[0], 64)
}

func (collector *SystemCollector) readCPUCores() (int, error) {
	raw, err := collector.reader.ReadFile("/proc/cpuinfo")
	if err != nil {
		return 0, err
	}
	cores := parseCPUInfo(string(raw))
	if cores == 0 {
		return 0, fmt.Errorf("cpu cores missing")
	}
	return cores, nil
}

func parseCPUInfo(raw string) int {
	cores := 0
	for _, line := range strings.Split(raw, "\n") {
		if strings.HasPrefix(strings.TrimSpace(line), "processor") {
			cores++
		}
	}
	return cores
}

func (collector *SystemCollector) readOSVersion() (string, error) {
	raw, err := collector.reader.ReadFile("/etc/os-release")
	if err != nil {
		return "", err
	}
	return parseOSRelease(string(raw))
}

func parseOSRelease(raw string) (string, error) {
	var prettyName string
	var name string
	var versionID string
	for _, line := range strings.Split(raw, "\n") {
		switch {
		case strings.HasPrefix(line, "PRETTY_NAME="):
			prettyName = parseOSReleaseValue(line, "PRETTY_NAME=")
		case strings.HasPrefix(line, "NAME="):
			name = parseOSReleaseValue(line, "NAME=")
		case strings.HasPrefix(line, "VERSION_ID="):
			versionID = parseOSReleaseValue(line, "VERSION_ID=")
		}
	}
	if prettyName != "" {
		return prettyName, nil
	}
	if name != "" && versionID != "" {
		return fmt.Sprintf("%s %s", name, versionID), nil
	}
	if name != "" {
		return name, nil
	}
	return "", fmt.Errorf("os release missing values")
}

func parseOSReleaseValue(line string, prefix string) string {
	value := strings.TrimPrefix(line, prefix)
	value = strings.TrimSpace(value)
	return strings.Trim(value, "\"")
}

func (collector *SystemCollector) readDiskIOBytes() (uint64, uint64, error) {
	raw, err := collector.reader.ReadFile("/proc/diskstats")
	if err != nil {
		return 0, 0, err
	}
	return parseDiskStats(string(raw))
}

func parseDiskStats(raw string) (uint64, uint64, error) {
	var readSectors uint64
	var writeSectors uint64
	parsed := false
	for _, line := range strings.Split(raw, "\n") {
		fields := strings.Fields(line)
		if len(fields) < 10 {
			continue
		}
		parsed = true
		readValue, err := strconv.ParseUint(fields[5], 10, 64)
		if err != nil {
			return 0, 0, err
		}
		writeValue, err := strconv.ParseUint(fields[9], 10, 64)
		if err != nil {
			return 0, 0, err
		}
		readSectors += readValue
		writeSectors += writeValue
	}
	if !parsed {
		return 0, 0, fmt.Errorf("disk stats missing")
	}
	return readSectors * 512, writeSectors * 512, nil
}

func (collector *SystemCollector) checkEntities(checker Checker, names []string) (map[string]bool, error) {
	if checker == nil || len(names) == 0 {
		return map[string]bool{}, nil
	}
	return checker.Check(names)
}

type osFileReader struct{}

type osStatfsProvider struct{}

func (osFileReader) ReadFile(path string) ([]byte, error) {
	return os.ReadFile(path)
}

func (osStatfsProvider) Statfs(path string) (FSStats, error) {
	var stat syscall.Statfs_t
	if err := syscall.Statfs(path, &stat); err != nil {
		return FSStats{}, err
	}
	total := stat.Blocks * uint64(stat.Bsize)
	free := stat.Bavail * uint64(stat.Bsize)
	return FSStats{TotalBytes: total, FreeBytes: free}, nil
}
