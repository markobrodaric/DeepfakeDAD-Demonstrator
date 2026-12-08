//go:build windows

package main

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"syscall"
	"unsafe"
)

var user = syscall.NewLazyDLL("user32.dll")
var gdi = syscall.NewLazyDLL("gdi32.dll")
var common = syscall.NewLazyDLL("comctl32.dll")
var register = user.NewProc("RegisterClassExW")
var create = user.NewProc("CreateWindowExW")
var defWindow = user.NewProc("DefWindowProcW")
var show = user.NewProc("ShowWindow")
var update = user.NewProc("UpdateWindow")
var getMessage = user.NewProc("GetMessageW")
var translate = user.NewProc("TranslateMessage")
var dispatch = user.NewProc("DispatchMessageW")
var setText = user.NewProc("SetWindowTextW")
var send = user.NewProc("SendMessageW")
var enable = user.NewProc("EnableWindow")
var post = user.NewProc("PostMessageW")
var destroy = user.NewProc("DestroyWindow")
var quit = user.NewProc("PostQuitMessage")
var message = user.NewProc("MessageBoxW")
var metrics = user.NewProc("GetSystemMetrics")
var cursor = user.NewProc("LoadCursorW")
var getModule = kernel.NewProc("GetModuleHandleW")
var stock = gdi.NewProc("GetStockObject")

const (
	wmCommand  = 0x111
	wmClose    = 0x10
	wmDestroy  = 2
	wmApp      = 0x8001
	wmFont     = 0x30
	btnInstall = 101
	btnLog     = 102
	btnClose   = 103
	wsChild    = 0x40000000
	wsVisible  = 0x10000000
	wsTabstop  = 0x00010000
)

type wndClass struct {
	Size, Style                        uint32
	Proc                               uintptr
	ClsExtra, WndExtra                 int32
	Instance, Icon, Cursor, Background uintptr
	Menu, Class                        *uint16
	SmallIcon                          uintptr
}
type winMsg struct {
	Hwnd           uintptr
	Message        uint32
	WParam, LParam uintptr
	Time           uint32
	X, Y           int32
	Private        uint32
}
type change struct {
	kind                       string
	percent                    int
	title, description, detail string
	err                        error
	state                      installation
}
type screen struct {
	hwnd, heading, desc, progress, detail, install, log, close uintptr
	program, logPath                                           string
	mu                                                         sync.Mutex
	pending                                                    []change
	running, finished                                          bool
	cancel                                                     context.CancelFunc
}

var gui *screen

func dialog(hwnd uintptr, text, title string, flags uintptr) uintptr {
	r, _, _ := message.Call(hwnd, uintptr(unsafe.Pointer(wide(text))), uintptr(unsafe.Pointer(wide(title))), flags)
	return r
}
func text(hwnd uintptr, s string) {
	s = strings.ReplaceAll(s, "\x00", "")
	setText.Call(hwnd, uintptr(unsafe.Pointer(wide(s))))
}
func control(parent uintptr, class, label string, style uintptr, x, y, w, h int, id uintptr) uintptr {
	r, _, _ := create.Call(0, uintptr(unsafe.Pointer(wide(class))), uintptr(unsafe.Pointer(wide(label))), style, uintptr(x), uintptr(y), uintptr(w), uintptr(h), parent, id, 0, 0)
	if r != 0 {
		font, _, _ := stock.Call(17)
		send.Call(r, wmFont, font, 1)
	}
	return r
}
func (s *screen) queue(c change) {
	s.mu.Lock()
	s.pending = append(s.pending, c)
	s.mu.Unlock()
	post.Call(s.hwnd, wmApp, 0, 0)
}
func (s *screen) flush() {
	s.mu.Lock()
	changes := s.pending
	s.pending = nil
	s.mu.Unlock()
	for _, c := range changes {
		switch c.kind {
		case "stage":
			text(s.heading, c.title)
			text(s.desc, c.description)
			text(s.detail, "")
			send.Call(s.progress, 0x402, uintptr(c.percent), 0)
		case "detail":
			text(s.detail, c.detail)
		case "done":
			s.running = false
			s.cancel = nil
			enable.Call(s.close, 1)
			enable.Call(s.install, 1)
			if c.err != nil {
				text(s.heading, "Installation not completed")
				text(s.desc, "You can try again. Your existing Python environments and model data have not been changed.")
				text(s.detail, c.err.Error())
				text(s.install, "Retry setup")
				text(s.close, "Close")
				if c.err != context.Canceled {
					dialog(s.hwnd, "Setup could not finish. Please check the setup log.\n\n"+c.err.Error(), "DeepfakeDAD Setup", 0x10)
				}
			} else {
				s.finished = true
				text(s.heading, "DeepfakeDAD is ready!")
				device := "CPU processing"
				if c.state.Device == "cuda" {
					device = "GPU acceleration: " + c.state.GPU
				}
				text(s.desc, "Installation completed. "+device+". Open DeepfakeDAD and click Download model to get started.")
				if c.state.ShortcutWarning {
					text(s.detail, "Shortcut creation failed. Launch here, or double-click DeepfakeDAD.exe in the program folder.")
				} else {
					text(s.detail, "Your existing model downloads and video settings are preserved.")
				}
				send.Call(s.progress, 0x402, 100, 0)
				text(s.install, "Launch DeepfakeDAD")
				text(s.close, "Finish")
			}
		}
	}
}
func (s *screen) start() {
	if s.running {
		return
	}
	if s.finished {
		if e := launchInstalled(s.program); e != nil {
			dialog(s.hwnd, e.Error(), "DeepfakeDAD", 0x10)
			return
		}
		destroy.Call(s.hwnd)
		return
	}
	s.running = true
	enable.Call(s.install, 0)
	text(s.close, "Cancel")
	ctx, cancel := context.WithCancel(context.Background())
	s.cancel = cancel
	go func() {
		var state installation
		err := os.MkdirAll(s.program, 0755)
		if err == nil {
			var f *os.File
			f, err = os.OpenFile(s.logPath, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0644)
			if err == nil {
				defer f.Close()
				st := &setup{ctx: ctx, program: s.program, log: f, report: func(p int, t, d string) { s.queue(change{kind: "stage", percent: p, title: t, description: d}) }, detail: func(d string) { s.queue(change{kind: "detail", detail: d}) }}
				state, err = st.install()
				if err != nil {
					st.logf("SETUP FAILED: %v", err)
				} else {
					st.logf("SETUP SUCCESS: %+v", state)
				}
			}
		}
		s.queue(change{kind: "done", err: err, state: state})
	}()
}
func (s *screen) requestClose() {
	if !s.running {
		destroy.Call(s.hwnd)
		return
	}
	if dialog(s.hwnd, "Cancel installation? You can run Setup again later.", "DeepfakeDAD Setup", 0x24) == 6 {
		if s.cancel != nil {
			s.cancel()
			text(s.heading, "Cancelling setup...")
			text(s.desc, "Finishing the current operation safely.")
			enable.Call(s.close, 0)
		}
	}
}
func wndProc(hwnd uintptr, msg uint32, w, l uintptr) uintptr {
	if gui != nil {
		switch msg {
		case wmCommand:
			switch w & 0xffff {
			case btnInstall:
				gui.start()
				return 0
			case btnLog:
				if exists(gui.logPath) {
					if e := shellOpen(gui.logPath); e != nil {
						dialog(hwnd, e.Error(), "Setup log", 0x10)
					}
				} else {
					dialog(hwnd, "The setup log will be available after installation starts.", "Setup log", 0x40)
				}
				return 0
			case btnClose:
				gui.requestClose()
				return 0
			}
		case wmApp:
			gui.flush()
			return 0
		case wmClose:
			gui.requestClose()
			return 0
		case wmDestroy:
			quit.Call(0)
			return 0
		}
	}
	r, _, _ := defWindow.Call(hwnd, uintptr(msg), w, l)
	return r
}
func runUI(program string) error {
	common.NewProc("InitCommonControls").Call()
	inst, _, _ := getModule.Call(0)
	cur, _, _ := cursor.Call(0, 32512)
	class := wide("DeepfakeDADSetupWindow015")
	wc := wndClass{Size: uint32(unsafe.Sizeof(wndClass{})), Proc: syscall.NewCallback(wndProc), Instance: inst, Cursor: cur, Background: 16, Class: class}
	if r, _, e := register.Call(uintptr(unsafe.Pointer(&wc))); r == 0 {
		return fmt.Errorf("could not register setup window: %v", e)
	}
	sw, _, _ := metrics.Call(0)
	sh, _, _ := metrics.Call(1)
	const width = 640
	const height = 340
	x, y := int(sw)/2-width/2, int(sh)/2-height/2
	if x < 0 {
		x = 0
	}
	if y < 0 {
		y = 0
	}
	hwnd, _, e := create.Call(0, uintptr(unsafe.Pointer(class)), uintptr(unsafe.Pointer(wide("DeepfakeDAD Setup | v"+version))), 0x00CA0000, uintptr(x), uintptr(y), width, height, 0, 0, inst, 0)
	if hwnd == 0 {
		return fmt.Errorf("could not create setup window: %v", e)
	}
	gui = &screen{hwnd: hwnd, program: program, logPath: filepath.Join(program, "setup.log")}
	base := uintptr(wsChild | wsVisible)
	gui.heading = control(hwnd, "STATIC", "Welcome to DeepfakeDAD", base, 24, 20, 580, 27, 0)
	gui.desc = control(hwnd, "STATIC", "Install the DeepfakeDAD Detection Demonstrator. Setup automatically finds Python and chooses GPU or CPU processing. Internet access and up to 12 GB of free disk space are recommended.", base, 24, 53, 580, 80, 0)
	gui.progress = control(hwnd, "msctls_progress32", "", base, 24, 144, 580, 20, 0)
	send.Call(gui.progress, 0x406, 0, 100)
	gui.detail = control(hwnd, "STATIC", "Your existing Python installations and environments will not be modified.", base, 24, 177, 580, 55, 0)
	gui.log = control(hwnd, "BUTTON", "Open setup log", base|wsTabstop, 24, 246, 132, 34, btnLog)
	gui.close = control(hwnd, "BUTTON", "Close", base|wsTabstop, 338, 246, 110, 34, btnClose)
	gui.install = control(hwnd, "BUTTON", "Install", base|wsTabstop|1, 458, 246, 146, 34, btnInstall)
	show.Call(hwnd, 5)
	update.Call(hwnd)
	var m winMsg
	for {
		r, _, _ := getMessage.Call(uintptr(unsafe.Pointer(&m)), 0, 0, 0)
		if int32(r) <= 0 {
			break
		}
		translate.Call(uintptr(unsafe.Pointer(&m)))
		dispatch.Call(uintptr(unsafe.Pointer(&m)))
	}
	return nil
}
func main() {
	runtime.LockOSThread()
	program, e := programDir()
	if e != nil {
		dialog(0, e.Error(), "DeepfakeDAD Setup", 0x10)
		return
	}
	self, _ := os.Executable()
	if (len(os.Args) > 1 && os.Args[1] == "--launch") || strings.EqualFold(filepath.Base(self), "DeepfakeDAD.exe") {
		if e = launchInstalled(program); e != nil {
			dialog(0, e.Error(), "DeepfakeDAD", 0x10)
		}
		return
	}
	mutex, _, err := createMutex.Call(0, 0, uintptr(unsafe.Pointer(wide(`Local\DeepfakeDADSetup014`))))
	if mutex == 0 || err == syscall.Errno(183) {
		dialog(0, "Another DeepfakeDAD setup is already running.", "DeepfakeDAD Setup", 0x40)
		return
	}
	defer kernel.NewProc("CloseHandle").Call(mutex)
	if e = runUI(program); e != nil {
		dialog(0, e.Error(), "DeepfakeDAD Setup", 0x10)
	}
}
