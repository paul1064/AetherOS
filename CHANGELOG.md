# Changelog

All notable changes to AetherOS will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
This release uses the five-part version `0.13.0.0.1`, which is not Semantic Versioning (`MAJOR.MINOR.PATCH`).

## [Unreleased]

## [0.13.0.0.1] - 2026-12-24

### Added
- Web desk panel to enter, replace, and remove a Gemini API key, with Google AI Studio address and states for no key, key set, key rejected, and no internet
- Live-mode Gemini HTML builds when a key and internet are present; without a key the previous offline fallback remains
- Graphical live ISO ships Chromium and opens the web desk at `http://127.0.0.1:8011/`
- `aether-web-desk` waits for the local API, keeps the Chromium sandbox, and reopens with `Super+P`
- Aether Desk as the primary local UX (`aether desk`, web UI at `/`, desktop autostart)
- Command palette (`Ctrl+Shift+P`) with app launch, swarm jobs, artifact open, and offline fallback
- Loopback-only `/local/desk-session` for the desk to approve or reject proposals
- Initial public release preparation
- GitHub community files (CONTRIBUTING.md, SECURITY.md, CODE_OF_CONDUCT.md)
- Enhanced documentation structure

### Fixed
- Terminal Aether Desk prompt (`p`) accepts typed input again
- Live hub "Drop to Bash" opens a usable shell and returns to the menu on exit
- Windows `bash` stub no longer fails meta-agent jobs or shell syntax tests
- Operator console falls back to a plain status view when curses is unavailable
- CI now runs the pytest suite
- API helper scripts run through `sys.executable`, so `/verify` works on Windows

### Changed
- Project version is `0.13.0.0.1`; ISO images are named `aetheros-live-0.13.0.0.1-amd64.iso`
- Default Gemini model is `gemini-3.5-flash-lite`; `GEMINI_MODEL` still overrides it
- `v*` ISO releases and pull-request ISO CI build the `desktop` profile instead of `minimal`
- Graphical TTY1 starts `aether-session` and falls back to the text live hub if Sway cannot run
- Sway uses pixman in VMs or after a failed GLES start, and keeps hardware rendering on real GPUs
- Improved .gitignore with comprehensive patterns
- Updated README.md with professional formatting

### Fixed
- ISO GitHub Actions workflow now runs on `v*` tags and ISO-related pull requests, defaults the build profile outside `workflow_dispatch`, frees runner disk, repairs chroot DNS, restores write access to `dist/` after the root ISO build, and attaches SHA256SUMS, manifest, and QEMU report to the matching GitHub Release

## [0.13.0] - 2026-04-06

### Added
- **Core System**
  - Multi-agent orchestration framework
  - Self-healing supervisor daemon
  - Resource monitoring and management
  - Vector-based memory system with ChromaDB
  - Entity and episode memory curation
  
- **Meta-Agents**
  - Observer agent for system monitoring
  - Reflector agent for pattern analysis
  - Architect agent for system optimization
  - Guardian agent for safety enforcement
  
- **Desktop Integration**
  - Hyprland Wayland compositor support
  - Screenshot capture capabilities
  - Speech-to-text input (whisper.cpp)
  - Desktop session management
  
- **API & Interface**
  - FastAPI REST API server
  - Unified CLI (`bin/aether`)
  - TUI operator console
  - Status reporting tools
  
- **Governance**
  - Policy enforcement engine
  - Access control profiles
  - Audit logging
  - Compliance checking

- **Installation**
  - Automated bootstrap scripts
  - Btrfs snapshot management
  - Disk layout configuration
  - Live installer seeding

- **Documentation**
  - Comprehensive README.md
  - Architecture documentation
  - Deployment checklist
  - Operations runbook
  - Project index

### Changed
- Improved error handling across all agents
- Enhanced memory query performance
- Streamlined service startup sequence
- Better logging output formatting

### Fixed
- Python indentation errors in core module
- Undefined variable references in API app
- Import order violations (PEP8 E402)
- Missing blank lines between functions (PEP8 E302)
- Unused import cleanup

### Technical Details
- **Python**: 3.10+
- **Key Dependencies**:
  - FastAPI 0.116.1
  - Uvicorn 0.35.0
  - Pydantic 2.11.7
  - ChromaDB 1.0.20
  - PyYAML 6.0.2
  - Requests 2.32.4

## [0.12.0] - Previous Release

*Note: Earlier versions were part of internal development.*

---

## Version Numbering

AetherOS currently uses the five-part version `0.13.0.0.1`. That scheme is not Semantic Versioning (`MAJOR.MINOR.PATCH`). Historical releases such as `0.13.0` keep their original numbers.

- Earlier public builds used three-part numbers such as `0.13.0`
- ISO files are named `aetheros-live-<version>-amd64.iso`
- A later tag for this version would be `v0.13.0.0.1`

## Release Schedule

- **Patch releases**: As needed for critical fixes
- **Minor releases**: Monthly feature updates
- **Major releases**: Quarterly architectural updates

## Getting Previous Versions

Previous versions can be accessed via Git tags:
```bash
git tag -l  # List all version tags
git checkout v0.13.0  # Checkout a historical three-part version
```

---

**Note**: This changelog is maintained manually. For detailed commit history, see the Git repository.
