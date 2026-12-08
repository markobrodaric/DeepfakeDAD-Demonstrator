//go:build windows

package main

import (
	"bufio"
	"context"
	_ "embed"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

//go:embed payload.zip
var payload []byte

var kernel = syscall.NewLazyDLL("kernel32.dll")
var shell = syscall.NewLazyDLL("shell32.dll")
var createMutex = kernel.NewProc("CreateMutexW")
var getDisk = kernel.NewProc("GetDiskFreeSpaceExW")
var shellExecute = shell.NewProc("ShellExecuteW")

func wide(s string) *uint16   { return syscall.StringToUTF16Ptr(s) }
func exists(path string) bool { f, e := os.Stat(path); return e == nil && !f.IsDir() }
func programDir() (string, error) {
	p := os.Getenv("LOCALAPPDATA")
	if p == "" {
		return "", fmt.Errorf("Windows local application data folder is unavailable")
	}
	return filepath.Join(p, "DeepfakeDAD", "program"), nil
}
func systemExe(name string) string { return filepath.Join(os.Getenv("SystemRoot"), "System32", name) }
func shellOpen(path string) error {
	v, _, _ := shellExecute.Call(0, uintptr(unsafe.Pointer(wide("open"))), uintptr(unsafe.Pointer(wide(path))), 0, 0, 1)
	if v <= 32 {
		return fmt.Errorf("Windows could not open %s (code %d)", path, v)
	}
	return nil
}
func hidden(ctx context.Context, exe string, args ...string) *exec.Cmd {
	c := exec.CommandContext(ctx, exe, args...)
	c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000}
	c.Env = isolatedEnv(os.Environ())
	c.WaitDelay = 10 * time.Second
	return c
}
func capture(ctx context.Context, exe string, args ...string) (string, error) {
	c := hidden(ctx, exe, args...)
	b, e := c.CombinedOutput()
	return strings.TrimSpace(string(b)), e
}
func timeoutCapture(ctx context.Context, exe string, args ...string) (string, error) {
	ctx, cancel := context.WithTimeout(ctx, 45*time.Second)
	defer cancel()
	return capture(ctx, exe, args...)
}

type setup struct {
	ctx     context.Context
	program string
	log     *os.File
	report  func(int, string, string)
	detail  func(string)
}

func (s *setup) logf(f string, a ...any) {
	fmt.Fprintf(s.log, "[%s] %s\n", time.Now().Format(time.RFC3339), fmt.Sprintf(f, a...))
}
func (s *setup) stage(p int, title, desc string) {
	s.logf("%s: %s", title, desc)
	s.report(p, title, desc)
}
func (s *setup) run(exe string, args ...string) error {
	if e := s.ctx.Err(); e != nil {
		return e
	}
	s.logf("Run: %s %q", exe, args)
	c := hidden(s.ctx, exe, args...)
	c.Dir = s.program
	r, w := io.Pipe()
	c.Stdout = w
	c.Stderr = w
	if e := c.Start(); e != nil {
		r.Close()
		w.Close()
		return e
	}
	done := make(chan struct{})
	go func() {
		defer close(done)
		defer r.Close()
		scan := bufio.NewScanner(r)
		scan.Buffer(make([]byte, 4096), 1024*1024)
		last := time.Time{}
		for scan.Scan() {
			line := scan.Text()
			fmt.Fprintln(s.log, line)
			if time.Since(last) > 350*time.Millisecond {
				if len(line) > 180 {
					line = line[:180]
				}
				s.detail(line)
				last = time.Now()
			}
		}
	}()
	e := c.Wait()
	w.Close()
	<-done
	if s.ctx.Err() != nil {
		return s.ctx.Err()
	}
	if e != nil {
		return fmt.Errorf("%s failed: %w", filepath.Base(exe), e)
	}
	return nil
}

const checkPython = `import sys,struct,platform,venv,tkinter; from pathlib import Path; assert sys.version_info[:2] in ((3,10),(3,11)); assert struct.calcsize('P')==8 and platform.machine().lower() in ('amd64','x86_64'); assert sys.prefix==sys.base_prefix and not (Path(sys.prefix)/'conda-meta').is_dir(); t=tkinter.Tk(); t.withdraw(); t.destroy(); print(sys.executable)`

func (s *setup) pythonCandidate(exe string, args ...string) string {
	if exe == "" || !filepath.IsAbs(exe) || !exists(exe) {
		return ""
	}
	if strings.Contains(strings.ToLower(exe), `\windowsapps\`) {
		s.logf("Skipping Microsoft Store execution alias: %s", exe)
		return ""
	}
	out, e := timeoutCapture(s.ctx, exe, append(args, "-I", "-X", "utf8", "-c", checkPython)...)
	s.logf("Python probe %s: %s (%v)", exe, out, e)
	if e == nil {
		p := strings.TrimSpace(out)
		if filepath.IsAbs(p) && exists(p) {
			return p
		}
	}
	return ""
}
func (s *setup) findPython() string {
	for _, dir := range []string{filepath.Join(s.program, "python"), filepath.Join(os.Getenv("LOCALAPPDATA"), "Programs", "Python", "Python311"), filepath.Join(os.Getenv("LOCALAPPDATA"), "Programs", "Python", "Python310"), filepath.Join(os.Getenv("ProgramFiles"), "Python311"), filepath.Join(os.Getenv("ProgramFiles"), "Python310")} {
		if p := s.pythonCandidate(filepath.Join(dir, "python.exe")); p != "" {
			return p
		}
	}
	// Registered installations may not be on PATH. The default InstallPath
	// value is a directory on some Python installations, not ExecutablePath.
	for _, root := range []string{`HKCU\Software\Python\PythonCore`, `HKLM\Software\Python\PythonCore`} {
		for _, v := range []string{"3.11", "3.10"} {
			for _, value := range [][]string{{"/v", "ExecutablePath"}, {"/ve"}} {
				args := append([]string{"query", root + `\` + v + `\InstallPath`}, value...)
				args = append(args, "/reg:64")
				out, e := timeoutCapture(s.ctx, systemExe("reg.exe"), args...)
				if e != nil {
					continue
				}
				for _, line := range strings.Split(out, "\n") {
					var path string
					for _, marker := range []string{"REG_EXPAND_SZ", "REG_SZ"} {
						if i := strings.Index(line, marker); i >= 0 {
							path = strings.Trim(strings.TrimSpace(line[i+len(marker):]), `"`)
							break
						}
					}
					if path == "" {
						continue
					}
					if len(value) == 1 {
						path = filepath.Join(path, "python.exe")
					}
					if p := s.pythonCandidate(path); p != "" {
						return p
					}
				}
			}
		}
	}
	// Enumerate ALL PATH directories, not just the first match. A Store alias
	// or an incompatible virtual environment may precede the real interpreter.
	paths := filepath.SplitList(os.Getenv("PATH"))
	launchers := append([]string{os.Getenv("SystemRoot"), filepath.Join(os.Getenv("LOCALAPPDATA"), "Programs", "Python", "Launcher")}, paths...)
	for _, dir := range launchers {
		if !filepath.IsAbs(dir) {
			continue
		}
		for _, v := range []string{"-3.11", "-3.10"} {
			if p := s.pythonCandidate(filepath.Join(dir, "py.exe"), v); p != "" {
				return p
			}
		}
	}
	for _, dir := range paths {
		if !filepath.IsAbs(dir) {
			continue
		}
		for _, name := range []string{"python.exe", "python3.exe"} {
			if p := s.pythonCandidate(filepath.Join(dir, name)); p != "" {
				return p
			}
		}
	}
	s.logf("No compatible non-venv Python 3.10/3.11 x64 found in install locations, registry or PATH")
	return ""
}
func (s *setup) downloadPython() (string, error) {
	s.stage(18, "Installing Python", "No compatible Python was found. Downloading a private Python 3.11 runtime (about 47 MB).")
	// Unique runtime directory: never overwrite a registered or external Python.
	rt, err := os.MkdirTemp(s.program, "python-runtime-")
	if err != nil {
		return "", err
	}
	ok := false
	defer func() {
		if !ok {
			os.RemoveAll(rt)
		}
	}()
	archive := filepath.Join(rt, "runtime.tar.gz")
	req, err := http.NewRequestWithContext(s.ctx, "GET", runtimeURL, nil)
	if err != nil {
		return "", err
	}
	req.Header.Set("User-Agent", "DeepfakeDAD-Setup/"+version)
	client := &http.Client{Timeout: 20 * time.Minute}
	resp, err := client.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return "", fmt.Errorf("Python download returned %s", resp.Status)
	}
	f, err := os.Create(archive)
	if err != nil {
		return "", err
	}
	n, err := io.Copy(f, io.LimitReader(resp.Body, 120*1024*1024))
	closeErr := f.Close()
	if err != nil {
		return "", err
	}
	if closeErr != nil {
		return "", closeErr
	}
	s.logf("Downloaded %d bytes", n)
	digest, err := hashFile(archive)
	if err != nil {
		return "", err
	}
	if digest != runtimeSHA {
		return "", fmt.Errorf("Python archive failed its SHA-256 integrity check")
	}
	s.detail("Verified Python archive. Extracting runtime...")
	if err = untarRuntime(archive, rt); err != nil {
		return "", err
	}
	os.Remove(archive)
	exe := s.pythonCandidate(filepath.Join(rt, "python", "python.exe"))
	if exe == "" {
		return "", fmt.Errorf("Downloaded Python did not pass the runtime checks")
	}
	ok = true
	return exe, nil
}

// NVIDIA discovery does not depend on nvidia-smi being on PATH.
func (s *setup) gpuCandidate() (string, bool) {
	dll := syscall.NewLazyDLL(filepath.Join(os.Getenv("SystemRoot"), "System32", "nvcuda.dll"))
	if e := dll.Load(); e != nil {
		s.logf("No NVIDIA driver: %v", e)
		return "", false
	}
	init := dll.NewProc("cuInit")
	count := dll.NewProc("cuDeviceGetCount")
	driver := dll.NewProc("cuDriverGetVersion")
	getDevice := dll.NewProc("cuDeviceGet")
	name := dll.NewProc("cuDeviceGetName")
	capability := dll.NewProc("cuDeviceComputeCapability")
	for _, p := range []*syscall.LazyProc{init, count, driver, getDevice, name, capability} {
		if e := p.Find(); e != nil {
			s.logf("CUDA probe: %v", e)
			return "", false
		}
	}
	if code, _, _ := init.Call(0); code != 0 {
		s.logf("cuInit returned %d", code)
		return "", false
	}
	var n, ver, major, minor int32
	if code, _, _ := count.Call(uintptr(unsafe.Pointer(&n))); code != 0 || n < 1 {
		return "", false
	}
	if code, _, _ := driver.Call(uintptr(unsafe.Pointer(&ver))); code != 0 || ver < 12000 {
		s.logf("CUDA driver API %d is too old for CUDA 12 wheels", ver)
		return "", false
	}
	var device int32
	if code, _, _ := getDevice.Call(uintptr(unsafe.Pointer(&device)), 0); code != 0 {
		return "", false
	}
	if code, _, _ := capability.Call(uintptr(unsafe.Pointer(&major)), uintptr(unsafe.Pointer(&minor)), uintptr(device)); code != 0 || major < 5 {
		return "", false
	}
	var buf [256]byte
	if code, _, _ := name.Call(uintptr(unsafe.Pointer(&buf[0])), 256, uintptr(device)); code != 0 {
		return "NVIDIA GPU", true
	}
	gpu := strings.TrimRight(string(buf[:]), "\x00")
	s.logf("GPU %s, compute %d.%d, driver API %d", gpu, major, minor, ver)
	return gpu, true
}

const smokeCommon = `import sys,struct; from pathlib import Path; assert sys.prefix!=sys.base_prefix and struct.calcsize('P')==8; assert Path(sys.prefix).resolve()==Path(sys.argv[1]).resolve(); import tkinter,cv2,numpy,PIL,albumentations; r=tkinter.Tk(); r.withdraw(); r.destroy(); print('Common libraries ready')`
const smokePrefix = `import torch,torchvision; assert torch.__version__.split('+')[0]=='2.7.1' and torchvision.__version__.split('+')[0]=='0.22.1'; `
const smokeModel = `import timm; from retinaface.pre_trained_models import get_model; print('Model dependencies ready')`

func (s *setup) verifyEnv(env, backend string) (string, error) {
	py := filepath.Join(env, "Scripts", "python.exe")
	if !exists(py) || !exists(filepath.Join(env, "Scripts", "pythonw.exe")) {
		return "", fmt.Errorf("incomplete environment")
	}
	ctx, cancel := context.WithTimeout(s.ctx, 4*time.Minute)
	defer cancel()
	out, e := capture(ctx, py, "-I", "-c", smokeCommon, env)
	s.logf("Common library verification: %s (%v)", out, e)
	if e != nil {
		return out, fmt.Errorf("common library self-test failed: %w", e)
	}
	code := smokePrefix + `assert torch.version.cuda is None; x=torch.ones((4,4)); assert (x@x).sum().item()==64; print('CPU ready')`
	if backend == "cuda" {
		code = smokePrefix + `assert torch.version.cuda and torch.cuda.is_available(); x=torch.ones((4,4),device='cuda'); assert (x@x).sum().item()==64; b=torch.tensor([[0.,0.,1.,1.]],device='cuda'); assert torchvision.ops.nms(b,torch.ones(1,device='cuda'),0.5).numel()==1; torch.cuda.synchronize(); print(torch.cuda.get_device_name(0))`
	}
	out, e = capture(ctx, py, "-I", "-c", code, env)
	s.logf("AI backend verification (%s): %s (%v)", backend, out, e)
	if e != nil {
		return out, &backendError{fmt.Errorf("%s runtime self-test failed: %w", backend, e)}
	}
	modelOut, e := capture(ctx, py, "-I", "-c", smokeModel, env)
	s.logf("Model dependency verification: %s (%v)", modelOut, e)
	if e != nil {
		return modelOut, fmt.Errorf("model dependency self-test failed: %w", e)
	}
	return out, nil
}

type venvError struct{ err error }

func (e *venvError) Error() string { return e.err.Error() }
func (e *venvError) Unwrap() error { return e.err }

// Standalone Python distributions need not provide ensurepip. Bootstrap pip from a
// pinned, hash-verified wheel in the new environment, never the base interpreter.
func (s *setup) bootstrapPip(py, dir string) error {
	const wheelName = "pip-25.1.1-py3-none-any.whl"
	const wheelURL = "https://files.pythonhosted.org/packages/29/a2/d40fb2460e883eca5199c62cfc2463fd261f760556ae6290f88488c362c0/" + wheelName
	const wheelSHA = "2913a38a2abf4ea6b64ab507bd9e967f3b53dc1ede74b01b0931e1ce548751af"
	wheel := filepath.Join(dir, wheelName)
	defer os.Remove(wheel)
	req, e := http.NewRequestWithContext(s.ctx, "GET", wheelURL, nil)
	if e != nil {
		return e
	}
	req.Header.Set("User-Agent", "DeepfakeDAD-Setup/"+version)
	client := http.Client{Timeout: 3 * time.Minute}
	resp, e := client.Do(req)
	if e != nil {
		return e
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return fmt.Errorf("pip bootstrap download: %s", resp.Status)
	}
	if e = writeFileFrom(wheel, io.LimitReader(resp.Body, 8*1024*1024), 0644); e != nil {
		return e
	}
	digest, e := hashFile(wheel)
	if e != nil {
		return e
	}
	if digest != wheelSHA {
		return fmt.Errorf("pip bootstrap wheel failed SHA-256 verification")
	}
	if e = s.run(py, "-I", "-c", pipBootstrapCode, wheel); e != nil {
		return fmt.Errorf("pip bootstrap failed: %w", e)
	}
	return s.run(py, "-I", "-c", pipBootstrapVerify, dir)
}
func (s *setup) installEnv(base, app, backend string) (string, error) {
	// Build in its final location: virtual environments are not relocatable.
	dir, e := os.MkdirTemp(filepath.Join(s.program, "environments"), "venv-")
	if e != nil {
		return "", e
	}
	ok := false
	defer func() {
		if !ok {
			os.RemoveAll(dir)
		}
	}()
	s.stage(30, "Creating an isolated environment", "Preparing a dedicated Python environment for DeepfakeDAD.")
	if e = s.run(base, "-I", "-m", "venv", "--without-pip", dir); e != nil {
		return "", &venvError{e}
	}
	py := filepath.Join(dir, "Scripts", "python.exe")
	// Never run pip before proving that the interpreter is the newly created venv.
	if _, e = timeoutCapture(s.ctx, py, "-I", "-c", `import sys;from pathlib import Path;assert sys.prefix!=sys.base_prefix and Path(sys.prefix).resolve()==Path(sys.argv[1]).resolve()`, dir); e != nil {
		return "", &venvError{fmt.Errorf("isolated environment verification failed: %w", e)}
	}
	s.stage(42, "Installing application libraries", "Downloading the desktop, video and AI support libraries.")
	if e = s.bootstrapPip(py, dir); e != nil {
		return "", e
	}
	// Torch wheels come only from the selected official PyTorch index. Install their
	// dependencies explicitly from PyPI, preserving the previously tested package versions.
	s.stage(55, "Installing AI runtime", map[string]string{"cpu": "Installing PyTorch for CPU processing.", "cuda": "Downloading the NVIDIA CUDA runtime. This is a large download; keep setup open."}[backend])
	if e = s.run(py, torchInstallArgs(backend)...); e != nil {
		return "", torchInstallError(backend, e)
	}
	s.stage(75, "Installing model dependencies", "Preparing HCSI-Net and RetinaFace dependencies.")
	if e = s.run(py, commonInstallArgs(app)...); e != nil {
		return "", e
	}
	if e = s.run(py, retinafaceInstallArgs()...); e != nil {
		return "", e
	}
	s.stage(88, "Checking installation", "Testing video libraries, the graphical interface and actual AI operations.")
	if _, e = s.verifyEnv(dir, backend); e != nil {
		return "", fmt.Errorf("AI runtime self-test failed: %w", e)
	}
	ok = true
	return dir, nil
}
func (s *setup) freeSpace() uint64 {
	var avail uint64
	v, _, _ := getDisk.Call(uintptr(unsafe.Pointer(wide(s.program))), uintptr(unsafe.Pointer(&avail)), 0, 0)
	if v == 0 {
		return 0
	}
	return avail
}
func (s *setup) install() (installation, error) {
	var state installation
	if e := os.MkdirAll(filepath.Join(s.program, "apps"), 0755); e != nil {
		return state, e
	}
	if e := os.MkdirAll(filepath.Join(s.program, "environments"), 0755); e != nil {
		return state, e
	}
	s.stage(6, "Checking this computer", "Looking for a compatible AI device and existing DeepfakeDAD installation.")
	gpu, useGPU := s.gpuCandidate()
	backend := "cpu"
	if useGPU {
		backend = "cuda"
	}
	s.logf("Selected %s %s", backend, gpu)
	previous, prevErr := readState(s.program)
	// Reuse only an app-owned, verified environment with the same dependency profile.
	var env string
	if prevErr == nil && previous.Profile == dependencyProfile && previous.Device == backend {
		if _, e := s.verifyEnv(previous.EnvDir, backend); e == nil {
			env = previous.EnvDir
			s.logf("Reusing verified private environment %s", env)
		}
	}
	if env == "" {
		free := s.freeSpace()
		need := uint64(5) * 1024 * 1024 * 1024
		if backend == "cuda" {
			need = uint64(12) * 1024 * 1024 * 1024
		}
		if free != 0 && free < need {
			if backend == "cuda" && free >= 5*1024*1024*1024 {
				backend = "cpu"
				gpu = ""
				s.stage(10, "Using CPU processing", "Not enough free disk space for the larger GPU runtime.")
			} else {
				return state, fmt.Errorf("Not enough free space. At least %d GB is recommended for setup.", need/(1024*1024*1024))
			}
		}
	}
	app, e := os.MkdirTemp(filepath.Join(s.program, "apps"), "app-"+version+"-")
	if e != nil {
		return state, e
	}
	ok := false
	defer func() {
		if !ok {
			os.RemoveAll(app)
		}
	}()
	if e = unzipPayload(payload, app); e != nil {
		return state, e
	}
	if env == "" {
		s.stage(13, "Finding Python", "Checking installed 64-bit Python 3.10 and 3.11. Existing Python packages will not be changed.")
		base := s.findPython()
		if base == "" {
			// Reuse any previously downloaded and checked runtime (including after a failed setup).
			dirs, _ := filepath.Glob(filepath.Join(s.program, "python-runtime-*", "python", "python.exe"))
			for _, p := range dirs {
				if base = s.pythonCandidate(p); base != "" {
					s.logf("Reusing previously downloaded private Python: %s", base)
					break
				}
			}
		}
		if base == "" {
			base, e = s.downloadPython()
			if e != nil {
				return state, e
			}
		}
		s.logf("Using base interpreter %s", base)
		env, e = s.installEnv(base, app, backend)
		var ve *venvError
		if e != nil && errors.As(e, &ve) && s.ctx.Err() == nil && !inside(s.program, base) {
			s.logf("Installed Python could not create an isolated environment: %v", e)
			base, e = s.downloadPython()
			if e != nil {
				return state, e
			}
			env, e = s.installEnv(base, app, backend)
		}
		if shouldFallbackToCPU(backend, e) && s.ctx.Err() == nil {
			s.logf("CUDA setup failed; falling back to CPU: %v", e)
			s.stage(25, "Switching to CPU processing", "GPU installation or its self-test failed. Setup will continue automatically with CPU.")
			backend = "cpu"
			gpu = ""
			if prevErr == nil && previous.Profile == dependencyProfile && previous.Device == "cpu" {
				if _, err := s.verifyEnv(previous.EnvDir, "cpu"); err == nil {
					env = previous.EnvDir
					e = nil
				}
			}
			if e != nil {
				env, e = s.installEnv(base, app, "cpu")
			}
		}
		if e != nil {
			return state, e
		}
	}
	if e = s.ctx.Err(); e != nil {
		return state, e
	}
	s.stage(95, "Creating shortcuts", "Adding DeepfakeDAD to your Start menu and desktop.")
	state = installation{Version: version, Profile: dependencyProfile, AppDir: app, EnvDir: env, Device: backend, GPU: gpu}
	// Copy this self-contained GUI executable to a stable location for shortcuts.
	launcher := filepath.Join(s.program, "DeepfakeDAD.exe")
	self, e := os.Executable()
	if e != nil {
		return state, e
	}
	if !strings.EqualFold(self, launcher) {
		data, e := os.ReadFile(self)
		if e != nil {
			return state, e
		}
		tmp, e := os.CreateTemp(s.program, "launcher-*.exe")
		if e != nil {
			return state, e
		}
		_, e = tmp.Write(data)
		tmp.Close()
		if e != nil {
			os.Remove(tmp.Name())
			return state, e
		}
		e = os.Rename(tmp.Name(), launcher)
		if e != nil {
			os.Remove(tmp.Name())
			return state, e
		}
	}
	// State is changed only after successful installation; existing environments and data are untouched.
	if e = writeState(s.program, state); e != nil {
		return state, e
	}
	ok = true
	if e = s.shortcuts(launcher); e != nil {
		s.logf("Shortcut warning: %v", e)
		state.ShortcutWarning = true
		s.detail("Shortcuts could not be created; use Launch DeepfakeDAD.")
	}
	return state, nil
}
func (s *setup) shortcuts(launcher string) error {
	ps := filepath.Join(os.Getenv("SystemRoot"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
	script := `$ErrorActionPreference='Stop'; $w=New-Object -ComObject WScript.Shell; foreach($folder in @([Environment]::GetFolderPath('DesktopDirectory'),[Environment]::GetFolderPath('Programs'))){if($folder -and (Test-Path -LiteralPath $folder)){$l=$w.CreateShortcut((Join-Path $folder 'DeepfakeDAD.lnk'));$l.TargetPath=$env:DFD_LAUNCHER;$l.Arguments='--launch';$l.WorkingDirectory=(Split-Path -Parent $env:DFD_LAUNCHER);$l.Description='DeepfakeDAD Detection Demonstrator';$l.Save()}}`
	c := hidden(s.ctx, ps, "-NoProfile", "-NonInteractive", "-Command", script)
	c.Env = append(c.Env, "DFD_LAUNCHER="+launcher)
	out, e := c.CombinedOutput()
	s.logf("Shortcuts: %s (%v)", out, e)
	return e
}
func launchInstalled(program string) error {
	state, e := readState(program)
	if e != nil {
		return fmt.Errorf("Run DeepfakeDAD Setup first: %w", e)
	}
	py := filepath.Join(state.EnvDir, "Scripts", "pythonw.exe")
	main := filepath.Join(state.AppDir, "main.py")
	if !exists(py) || !exists(main) {
		return fmt.Errorf("Application files are missing. Run Setup to repair the installation.")
	}
	c := hidden(context.Background(), py, "-s", main)
	c.Dir = state.AppDir
	c.Env = append(c.Env, "DEEPFAKEDAD_INSTALLED_DEVICE="+state.Device)
	f, e := os.OpenFile(filepath.Join(program, "launch.log"), os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0644)
	if e == nil {
		defer f.Close()
		c.Stdout = f
		c.Stderr = f
	}
	if e = c.Start(); e != nil {
		return e
	}
	return c.Process.Release()
}
